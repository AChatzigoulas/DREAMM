"""Receipt transport only: no numerical/scientific calculation."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from dreamm_m1.identity import O95425_SHA256
from dreamm_m1.local_budget import local_budget
from dreamm_m1.receipt_chunks import LIMIT,write_scientific_receipt,read_scientific_receipt,iter_scientific_receipt

class GeneralReceipts(unittest.TestCase):
    def test_ordinary_general_and_previous_fixture_round_trip(self):
        for source in ('a'*64,O95425_SHA256):
            for size in (1,LIMIT,LIMIT+17):
                with self.subTest(source=source,size=size),tempfile.TemporaryDirectory() as tmp:
                    path=Path(tmp)/'scaling.json';raw=b'x'*size
                    write_scientific_receipt(path,raw,fixture_sha256=source)
                    self.assertEqual(read_scientific_receipt(path,fixture_sha256=source),raw)
                    pieces=list(iter_scientific_receipt(path,fixture_sha256=source))
                    self.assertTrue(all(len(p)<=LIMIT for p in pieces))
                    self.assertEqual(hashlib.sha256(b''.join(pieces)).hexdigest(),hashlib.sha256(raw).hexdigest())

    def test_large_receipt_has_no_old_64_mib_ceiling(self):
        with tempfile.TemporaryDirectory() as tmp,local_budget(100,100,80*1024**2):
            path=Path(tmp)/'scaling.json';raw=b'z'*(64*1024**2+1)
            write_scientific_receipt(path,raw,fixture_sha256='b'*64)
            digest=hashlib.sha256()
            for part in iter_scientific_receipt(path,fixture_sha256='b'*64):digest.update(part)
            self.assertEqual(digest.hexdigest(),hashlib.sha256(raw).hexdigest())

    def test_existing_large_unchunked_checkpoint_is_read_without_rewriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'unscaled.json';raw=b'q'*(LIMIT+1);path.write_bytes(raw)
            self.assertEqual(read_scientific_receipt(path,fixture_sha256='a'*64),raw)
            self.assertFalse(path.with_name(path.name+'.chunks').exists())

    def test_foreign_source_corruption_extra_files_and_budget_fail(self):
        for failure in ('source','corrupt','extra','budget'):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'scaling.json';raw=b'a'*(LIMIT+1)
                write_scientific_receipt(path,raw,fixture_sha256='a'*64)
                folder=path.with_name(path.name+'.chunks')
                if failure=='corrupt':(folder/'part-01.bin').write_bytes(b'b')
                if failure=='extra':(folder/'extra').write_bytes(b'')
                source='b'*64 if failure=='source' else 'a'*64
                with local_budget(100,100,100 if failure=='budget' else 32*1024**2):
                    with self.assertRaises(ValueError):read_scientific_receipt(path,fixture_sha256=source)

if __name__=='__main__':unittest.main()
