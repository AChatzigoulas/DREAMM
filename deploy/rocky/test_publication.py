"""Privileged publication accepts only complete bounded regular-file candidates."""
import hashlib,json,os,zipfile
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import publish as p

class Publication(unittest.TestCase):
    def test_complete_archives_include_downloads_without_duplicate_science(self):
        for indexed in (False,True):
            with self.subTest(ensemble=indexed),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);native=root/'native.zip';target=root/'complete.zip'
                with zipfile.ZipFile(native,'w') as z:
                    z.writestr('structures/frame-00.pdb',b'unchanged coordinates')
                    z.writestr('raw-predictions.csv',b'unchanged predictions')
                    if indexed:z.writestr('zip-members.json','{}')
                extra={'structure.pdb':b'unchanged coordinates','viewer-map.json':b'{"frames":[]}',
                       'DREAMM-analysis.txt':p.analysis_documentation('M3',{'frames':20}),
                       'default/essa/frame-00.scores.json':b'[0.1,0.2]'}
                p.complete_archive(native,target,extra)
                with zipfile.ZipFile(target) as z:
                    self.assertIsNone(z.testzip())
                    self.assertNotIn('structure.pdb',z.namelist())
                    self.assertEqual(z.read('structures/frame-00.pdb'),b'unchanged coordinates')
                    self.assertEqual(z.read('raw-predictions.csv'),b'unchanged predictions')
                    for name,raw in extra.items():
                        if name!='structure.pdb':self.assertEqual(z.read(name),raw)
                    if indexed:
                        inventory=json.loads(z.read('zip-members.json'))
                        self.assertEqual(set(inventory),set(z.namelist())-{'zip-members.json'})
                        for name,row in inventory.items():
                            self.assertEqual(row,{'bytes':len(z.read(name)),'sha256':hashlib.sha256(z.read(name)).hexdigest()})

    def test_complete_archive_rejects_unsafe_or_conflicting_entries(self):
        for bad in ('../outside','viewer-map.json'):
            with self.subTest(entry=bad),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);native=root/'native.zip'
                with zipfile.ZipFile(native,'w') as z:z.writestr(bad,b'old')
                with self.assertRaises(AssertionError):p.complete_archive(native,root/'complete.zip',{'viewer-map.json':b'new'})

    def test_explicit_mmcif_null_marker_and_pdb_literal_are_distinct(self):
        loc={'chain':'A','resnum':'34','insertion':' '}
        source={'auth_chain':'A','auth_seq':'34','insertion_raw':'?','label_chain':'A'}
        adapter={'residues':[{'python_locator':loc,'source':source}]}
        raw=b'chain,resnum,Amino acid,broken_chain\nA,34,A,0\n'
        self.assertIn(b'A,34,,A,0',p.viewer_membrane(raw,adapter))
        source['label_chain']=None;loc['insertion']='?'
        self.assertIn(b'A,34,?,A,0',p.viewer_membrane(raw.replace(b'A,34,A',b'A,34?,A'),adapter))
        source['label_chain']='A';loc['insertion']='B'
        with self.assertRaises(AssertionError):p.viewer_membrane(raw,adapter)

    def candidate(self,root):
        job=root/'job';candidate=job/'candidates'/('a'*32)/('b'*32)
        candidate.mkdir(parents=True)
        raw=b'unchanged scientific export\n'
        (candidate/'results.zip').write_bytes(raw)
        manifest={'schema':'dreamm-web-result/1','summary':{'description':'test'},'artifacts':{
            'archive':{'name':'results.zip','role':'archive','label':'Results','bytes':len(raw),
                       'sha256':hashlib.sha256(raw).hexdigest()}}}
        (candidate/'manifest.json').write_text(json.dumps(manifest))
        public=root/'public';public.mkdir()
        return job,candidate,public,raw

    def test_promotes_verified_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            job,candidate,public,raw=self.candidate(Path(tmp))
            with patch('os.chown'),patch('grp.getgrnam',return_value=SimpleNamespace(gr_gid=os.getgid())):
                nonce=p.publish(job,public,'a'*32,'c'*32)
            self.assertEqual((public/('a'*32)/nonce/'results.zip').read_bytes(),raw)

    def test_rejects_symlink_and_corruption(self):
        for kind in ('link','corrupt'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as tmp:
                job,candidate,public,raw=self.candidate(Path(tmp));path=candidate/'results.zip'
                if kind=='link':
                    outside=Path(tmp)/'outside';outside.write_bytes(raw);path.unlink();path.symlink_to(outside)
                else:path.write_bytes(b'changed')
                with patch('os.chown'),patch('grp.getgrnam',return_value=SimpleNamespace(gr_gid=os.getgid())):
                    with self.assertRaises((OSError,ValueError,AssertionError)):
                        p.publish(job,public,'a'*32,'c'*32)
                self.assertFalse(any(f.name.startswith('b') for f in public.glob('*/*')))

    def test_root_cannot_parse_scientific_exports(self):
        with patch('os.geteuid',return_value=0):
            with self.assertRaises(AssertionError):p.build(Path('/unused'),Path('/unused'),'a'*32,'b'*32)

if __name__=='__main__':unittest.main()
