"""Pocket identity/export and single-pass tests; no scientific subprocesses."""
import math
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from dreamm_ensemble.pockets import Pocket, batched_filter, scalar_filter
from dreamm_ensemble.cluster_replay import Association, fit_legacy


def distances(left, right):
    return [[math.dist(a, b) for b in right] for a in left]


class FilterComparisonTests(unittest.TestCase):
    def test_existing_scalar_and_batched_comparison_and_strict_boundary(self):
        xyz = {1:(0.,0.,0.), 2:(math.nextafter(5.,-math.inf),0.,0.), 3:(5.,0.,0.)}
        pockets = (Pocket(3,3.,(1.,0.,0.),(3,)), Pocket(1,1.,(1.,0.,0.),(2,)))
        expected = [('B_17A',1,1.,xyz[2][0],1.)]
        for fn in (scalar_filter, batched_filter):
            self.assertEqual(fn(xyz, {'B_17A':(1,)}, pockets, distances), expected)

    def test_existing_legacy_clustering_sequence_and_parameters(self):
        calls=[]
        class Model:
            def __init__(self, **kw):calls.append(('make',kw))
            def fit(self, data):
                calls.append(('fit',len(data)));self.labels_=[0]*len(data);return self
            def fit_predict(self, data):calls.append(('fit_predict',len(data)));return [0]*len(data)
        rows=[Association(i//2,i%2+1,'A_1',(float(i),0.,0.)) for i in range(6)]
        rows.append(Association(0,1,'A_2',rows[0].center))
        scores=iter((-1.,.5,.5,.2))
        result=fit_legacy(rows,kmeans=Model,meanshift=Model,silhouette=lambda *a,**kw:next(scores))
        self.assertEqual([v['n_clusters'] for tag,v in calls if tag=='make'],[2,3,4,5,3])
        self.assertTrue(all(set(v)=={'n_clusters','n_init','max_iter'} and v['n_init']==100 and v['max_iter']==5000
                            for tag,v in calls if tag=='make'))
        self.assertEqual(result['fits'][-2:],[('unique_fit',3,6),('full_fit',3,7)])
        calls.clear()
        fit_legacy(rows[:1]+[Association(0,1,'A_2',rows[0].center)],kmeans=Model,meanshift=Model,silhouette=None)
        self.assertEqual(calls,[('make',{'bandwidth':4,'max_iter':1000,'n_jobs':-1}),('fit_predict',1),('fit_predict',2)])


@unittest.skipUnless(os.name=='posix','ensemble adapter uses POSIX resource information')
class EnsembleAnalysisTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        import pandas as pd
        from dreamm import ensemble_analysis as analysis
        self.np,self.pd,self.analysis=np,pd,analysis

    def data(self):
        rows=[]
        for frame,rank,score,essa in [('frame-01.pdb',1,11.,2.),('frame-01.pdb',3,7.,2.),('frame-02.pdb',1,12.,4.)]:
            rows.append(dict(conformation=frame,site_rank=rank,score=score,ESSA=essa,
                residue='A_1',dist_surf=1.,dist_center=2.,center_x=float(rank),center_y=0.,center_z=0.,
                conservation=.5,**{'class':9}))
        return self.pd.DataFrame(rows)

    def test_memberships_are_actual_pairs_and_frame_counts_are_distinct(self):
        ranked,membership=self.analysis.rankings(self.data(),self.pd)
        row=ranked.iloc[0]
        self.assertEqual(row['conformation_#_pocket_#'],
                         ['frame-01.pdb_pocket_1','frame-01.pdb_pocket_3','frame-02.pdb_pocket_1'])
        self.assertEqual(membership[0]['pockets'],[['frame-01.pdb',1],['frame-01.pdb',3],['frame-02.pdb',1]])
        self.assertEqual(row['total_conformations'],2)
        self.assertEqual(row['highest_score'],12.)
        self.assertEqual(row['highest_score_conf'],'frame-02.pdb')
        self.assertEqual(row['site_rank_mean'],1.5)
        self.assertEqual(row['ESSA_mean'],3.)
        self.assertEqual(row['conservation_mean'],.5)
        self.assertAlmostEqual(row['ESSA_std'],math.sqrt(2.))

    def test_csv_and_xlsx_preserve_all_memberships_and_empty_schema(self):
        from openpyxl import load_workbook
        ranked,_=self.analysis.rankings(self.data(),self.pd)
        with tempfile.TemporaryDirectory() as folder:
            csv=Path(folder)/'binding-sites.csv';xlsx=Path(folder)/'binding-sites.xlsx'
            ranked.to_csv(csv);self.analysis.write_excel(xlsx,ranked)
            text=str(ranked.iloc[0]['conformation_#_pocket_#'])
            self.assertEqual(self.pd.read_csv(csv,index_col=0).iloc[0,0],text)
            book=load_workbook(xlsx,read_only=True,data_only=True)
            try:self.assertEqual(list(book.active.values)[1][1],text)
            finally:book.close()
        empty,members=self.analysis.rankings(self.data().iloc[:0],self.pd)
        self.assertEqual(tuple(empty.columns),self.analysis.RANK_COLUMNS);self.assertEqual(members,[])

    def test_long_membership_lists_are_not_truncated_by_numpy_display_settings(self):
        from openpyxl import load_workbook
        data=self.pd.concat([self.data().iloc[[0]]]*1001,ignore_index=True)
        data['conformation']=[f'frame-{i:04}.pdb' for i in range(len(data))]
        ranked,members=self.analysis.rankings(data,self.pd)
        values=ranked.iloc[0]['conformation_#_pocket_#']
        self.assertEqual(len(values),1001);self.assertNotIn('...',str(values))
        self.assertEqual(ranked.iloc[0]['total_conformations'],1001)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'binding-sites.xlsx';self.analysis.write_excel(path,ranked)
            book=load_workbook(path,read_only=True,data_only=True)
            try:self.assertEqual(list(book.active.values)[1][1],str(values))
            finally:book.close()

    def test_normal_execution_filters_and_clusters_only_once(self):
        import json
        import dreamm_ensemble.pockets as kernels
        import dreamm_ensemble.cluster_replay as cluster
        frames=[{'name':'frame-01.pdb'},{'name':'frame-02.pdb'}]
        pockets=[SimpleNamespace(rank=r,center=(float(r),0.,0.),residue_tokens=('A_1',),
                                 surface_serials=(r+1,),probability=.5) for r in (1,3)]
        xyz={1:(0.,0.,0.),2:(1.,0.,0.),4:(3.,0.,0.)}
        args=(xyz,{'A_1':(1,)},tuple(Pocket(p.rank,float(p.rank),p.center,p.surface_serials) for p in pockets),distances)
        ref={'A_1':{'conservation':.5,'uid':'reference-1'}}
        def first_fit(rows,**kw):
            return {'algorithm':'KMeans','fits':[],'labels':[0]*len(rows),
                    'partitions':[[r.key for r in rows]]}
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'input';source.mkdir();target=root/'results';target.mkdir()
            raw=source/'raw/default';raw.mkdir(parents=True)
            for frame in frames:
                for role in ('predictions','residues'):(raw/(frame['name']+'_'+role+'.csv')).write_bytes(b'fixture\n')
            with patch.object(self.analysis,'INPUT',source),patch.object(self.analysis,'EXPECTED_POCKETS',{'default':4}), \
                 patch.object(self.analysis,'filter_frame',return_value=(pockets,args)), \
                 patch.object(self.analysis,'generate_visualization'), \
                 patch.object(kernels,'scalar_filter',side_effect=AssertionError('scalar replay in normal execution')), \
                 patch.object(kernels,'batched_filter',wraps=batched_filter) as batch, \
                 patch.object(cluster,'fit_legacy',side_effect=first_fit) as fitting:
                report=self.analysis.evaluate('default',frames,[{},{}],ref,{0:{'A_1':2.},1:{'A_1':4.}},[],target)
            self.assertEqual(batch.call_count,2);self.assertEqual(fitting.call_count,1)
            self.assertEqual(len(report['fit_attempts']),1)
            self.assertIsNone(report['fit_partitions_equal_up_to_label_permutation'])
            self.assertEqual(report['sites'][0]['total_conformations'],2)
            self.assertEqual(len(report['sites'][0]['pockets']),4)
            published=json.loads((target/'default/profile-result.json').read_bytes())
            self.assertEqual(published['sites'][0]['pockets'],report['sites'][0]['pockets'])
            self.assertEqual(self.pd.read_csv(target/'default/binding-sites.csv',index_col=0).iloc[0,0],
                             str(report['sites'][0]['conformation_#_pocket_#']))
