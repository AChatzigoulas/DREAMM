"""Portable presentation exports, without executing scientific stages."""
import gzip,json,tempfile,unittest,zipfile
import os
from pathlib import Path
from dreamm.pymol_export import embedded_script,portable_archive,portable_existing_script
from dreamm_m1.identity import canonical,digest

PDB=b'ATOM      1  CA  ALA A   1       1.000   2.000   3.000  1.00 20.00           C  \nEND\n'


class PyMOLExportTests(unittest.TestCase):
    def test_embedded_data_has_no_filesystem_or_external_dependency(self):
        script=embedded_script([('dreamm_structure',PDB)],['show cartoon, dreamm_structure'])
        self.assertIn(b'_dreamm_cmd.read_pdbstr',script)
        self.assertNotIn(b'load structure.pdb',script);self.assertNotIn(b'open(',script)
        import ast,base64,zlib
        block=script.decode().split('python\n',1)[1].split('python end',1)[0]
        tree=ast.parse(block);value=next(n.value.value for n in tree.body if isinstance(n,ast.Assign))
        self.assertEqual(zlib.decompress(base64.b64decode(value)),PDB)
        self.assertFalse(any(b';' in line for line in script.splitlines() if line.startswith(b'#')))

    def test_gzipped_pocket_points_are_embedded_losslessly(self):
        self.assertEqual(embedded_script([('points',gzip.compress(PDB))],[]),embedded_script([('points',PDB)],[]))

    def test_legacy_m1_scopes_residues_and_hiding_to_its_object(self):
        raw=b'# predictions; not binding evidence\nload structure.pdb, dreamm_structure\nhide everything\nselect dreamm_membrane, (chain A and resi 1) or (chain B and resi 1)\n'
        script=portable_existing_script(raw,'view.pml',lambda name:PDB if name=='structure.pdb' else self.fail(name))
        self.assertIn(b'select dreamm_membrane, dreamm_structure and ((chain A and resi 1) or (chain B and resi 1))',script)
        self.assertIn(b'hide everything, dreamm_structure\n',script);self.assertNotIn(b'# predictions;',script)
        self.assertEqual(portable_existing_script(script,'view.pml',self.fail),script)

    def test_ensemble_frame_and_pocket_objects_are_distinct(self):
        raw=b'load data/frame-00.pdb, protein\nload data/frame-00.pdb_points.pdb.gz, points\nselect dreamm_membrane, protein and (chain A and resi 1)\nselect dreamm_pocket_2, points and resi 2\nshow spheres, dreamm_pocket_2\n'
        read=lambda name:gzip.compress(PDB) if name.endswith('.gz') else PDB
        a=portable_existing_script(raw,'default/visualizations/frame-00.pdb.pml',read)
        b=portable_existing_script(raw.replace(b'frame-00',b'frame-01'),'default/visualizations/frame-01.pdb.pml',read)
        self.assertIn(b'dreamm_frame_00_points and resi 2',a)
        self.assertIn(b'dreamm_frame_01_points and resi 2',b)
        self.assertNotIn(b', protein',a);self.assertNotIn(b', points',a)

    def test_exprose_pca_pseudoatom_drawing_is_already_self_contained(self):
        script=b'pseudoatom pt1, pos=[1, 2, 3]\npseudoatom pt2, pos=[4, 5, 6]\ndistance dist1, /pt1, /pt2\n'
        self.assertEqual(portable_existing_script(script,'generation/view_pc_1.pml',self.fail),script)

    def test_delimiters_and_archive_path_escape_are_rejected(self):
        with self.assertRaises(ValueError):embedded_script([('object',PDB+b'embed end\n')],[])
        with self.assertRaises(ValueError):portable_existing_script(b'load ../../outside.pdb, protein\n','view.pml',self.fail)

    @unittest.skipIf(os.name=='nt','ensemble module targets Linux; native PyMOL loading tested separately on Windows')
    def test_actual_ensemble_exporter_and_empty_points(self):
        from dreamm import ensemble_analysis as module
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);raw=root/'input/raw/default';raw.mkdir(parents=True)
            frame=root/'frame-00.pdb';frame.write_bytes(PDB);old=module.INPUT;module.INPUT=root/'input'
            try:
                for case,point_data,accepted in [('positive',PDB,[1]),('empty',b'',[])]:
                    (raw/'frame-00.pdb_points.pdb.gz').write_bytes(gzip.compress(point_data))
                    target=root/case
                    module.generate_visualization(target,{'name':frame.name},
                        {'file':frame,'selected':{'A_1':None}},[SimpleNamespace(rank=1)],'default',accepted)
                    script=(target/'visualizations/frame-00.pdb.pml').read_bytes()
                    self.assertIn(b'_dreamm_cmd.read_pdbstr',script)
                    self.assertIn(b'dreamm_frame_00 and ((chain A and resi 1))',script)
                    self.assertEqual(b'show spheres, dreamm_frame_00_pocket_1' in script,bool(accepted))
            finally:module.INPUT=old

    def test_archive_preserves_science_bytes_and_refreshes_only_pml_index(self):
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'old.zip';target=Path(temp)/'portable.zip'
            pml=b'load data/frame-00.pdb, protein\nshow cartoon, protein\n'
            members={'default/visualizations/frame-00.pdb.pml':pml,'default/visualizations/data/frame-00.pdb':PDB,
                     'default/binding-sites.csv':b'original scientific numbers\n'}
            index={k:{'bytes':len(v),'sha256':digest(v)} for k,v in members.items()}
            with zipfile.ZipFile(source,'w') as archive:
                for k,v in {**members,'zip-members.json':canonical(index)}.items():archive.writestr(k,v)
            before=source.read_bytes();result=portable_archive(source,target);self.assertEqual(source.read_bytes(),before)
            self.assertEqual(result['changed_members'],['default/visualizations/frame-00.pdb.pml','zip-members.json'])
            with zipfile.ZipFile(target) as archive:
                self.assertEqual(archive.read('default/visualizations/data/frame-00.pdb'),PDB)
                self.assertEqual(archive.read('default/binding-sites.csv'),members['default/binding-sites.csv'])
                index=json.loads(archive.read('zip-members.json'))
                for k,row in index.items():self.assertEqual(row,{'bytes':len(archive.read(k)),'sha256':digest(archive.read(k))})


if __name__=='__main__':unittest.main()
