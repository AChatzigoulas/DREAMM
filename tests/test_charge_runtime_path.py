"""The general charge adapter locates the supplied interpreter, not a namespace."""
from pathlib import Path
import sys,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dreamm import charge_stage

class StopBeforeScience(Exception):pass

class ChargeRuntimePath(unittest.TestCase):
    def test_namespace_and_ordinary_prefix_use_same_charge_stage(self):
        for root in ('/runtime','/home/researcher/DREAMM data/runtime/tree'):
            with self.subTest(root=root),patch.object(sys,'executable',root+'/charge/bin/python3.14'),\
                 patch.object(sys,'argv',['charge','/input.pdb','/output.pqr','/identity.json']),\
                 patch.object(charge_stage,'enable_imports') as enable,\
                 patch.object(charge_stage,'verify_python_versions',side_effect=StopBeforeScience):
                with self.assertRaises(StopBeforeScience):charge_stage.main()
                enable.assert_called_once_with(Path(root),stage='charge')

    def test_unrelated_python_is_rejected(self):
        with patch.object(sys,'executable','/usr/bin/python3.14'),\
             patch.object(sys,'argv',['charge','/input.pdb','/output.pqr','/identity.json']),\
             patch.object(charge_stage,'enable_imports') as enable:
            with self.assertRaises(ValueError):charge_stage.main()
            enable.assert_not_called()

if __name__=='__main__':unittest.main()
