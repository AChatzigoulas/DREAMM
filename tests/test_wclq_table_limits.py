"""Descriptor tables have their own limit; other file roles retain 8 MiB."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from dreamm_m1 import wclq


class DescriptorTableLimitTests(unittest.TestCase):
    def run_main(self, folder, *, table_size=1, oversized=None, link=False):
        root=Path(folder)
        paths=[root/name for name in ('input.pdb','reduced.txt','weights.json','schema.json')]
        for path in paths:path.write_bytes(b'x')
        with paths[1].open('r+b') as out:out.truncate(table_size)
        if oversized is not None:
            with paths[oversized].open('r+b') as out:out.truncate(wclq.LIMIT+1)
        if link:
            target=root/'actual.txt';paths[1].rename(target);paths[1].symlink_to(target)
        output,receipt=root/'unrounded.tsv',root/'receipt.json'
        argv=['wclq.py',*map(str,paths),str(output),str(receipt)]
        with patch.object(wclq.sys,'argv',argv), \
             patch.object(wclq,'prepare_compiled_columns',return_value=(b'unchanged output',{})) as calculate:
            wclq.main()
            return calculate.call_args.args,output.read_bytes()

    def test_table_over_8_mib_is_read_without_changing_other_limits(self):
        self.assertEqual(wclq.LIMIT,8*1024**2)
        self.assertEqual(wclq.DESCRIPTOR_TABLE_LIMIT,64*1024**2)
        with tempfile.TemporaryDirectory() as folder:
            args,output=self.run_main(folder,table_size=wclq.LIMIT+1)
            self.assertEqual(len(args[2]),wclq.LIMIT+1)
            self.assertEqual(output,b'unchanged output')

    def test_table_over_64_mib_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(wclq.WclqError,'input file type/bound'):
                self.run_main(folder,table_size=wclq.DESCRIPTOR_TABLE_LIMIT+1)

    def test_structure_weights_and_schema_keep_8_mib_limit(self):
        for role in (0,2,3):
            with self.subTest(role=role),tempfile.TemporaryDirectory() as folder:
                with self.assertRaisesRegex(wclq.WclqError,'input file type/bound'):
                    self.run_main(folder,oversized=role)

    @unittest.skipUnless(os.name=='posix','symlink validation on the Linux runtime')
    def test_descriptor_symlinks_remain_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(wclq.WclqError,'input file type/bound'):
                self.run_main(folder,link=True)
