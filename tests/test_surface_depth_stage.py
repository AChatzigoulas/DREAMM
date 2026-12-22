"""Explicit depth-stage reporting only; all scientific operations are stubbed."""
import os
from pathlib import Path
import sys
import tempfile
from threading import current_thread,get_native_id
from types import ModuleType,SimpleNamespace
import unittest
from unittest.mock import patch

from dreamm_m1 import native_m1 as native


class SurfaceDepthStageTests(unittest.TestCase):
    def exercise(self,fail=False):
        thread=current_thread();before=thread.name;events=[]
        residue=SimpleNamespace(parent=SimpleNamespace(id='A'),id=(' ',42,' '),resname='ALA')
        class Surface:
            ndim=2
            shape=(1,3)
            def __len__(self):return 1
        def surface(path):
            self.assertEqual(thread.name,before);events.append('surface');return Surface()
        def depth(residue,surface):
            self.assertEqual(thread.name,'dreamm-depth');events.append('depth')
            if sys.platform=='linux' and sys.version_info>=(3,14):
                self.assertEqual(Path(f'/proc/self/task/{get_native_id()}/comm').read_text().strip(),'dreamm-depth')
            if fail:raise ValueError('calculation error')
            return 1.
        def ca_depth(residue,surface):
            self.assertEqual(thread.name,'dreamm-depth');events.append('ca-depth');return 2.
        bio=ModuleType('Bio');pdb=ModuleType('Bio.PDB');rd=ModuleType('Bio.PDB.ResidueDepth')
        pdb.Selection=SimpleNamespace(unfold_entities=lambda model,kind:[] if kind=='A' else [residue])
        pdb.is_aa=lambda r:True
        rd._get_atom_radius=lambda *a,**kw:1.
        rd._read_vertex_array=surface;rd.residue_depth=depth;rd.ca_depth=ca_depth
        def tool(argv,work,stage,seconds):
            self.assertEqual(thread.name,before);events.append('tool');(work/'msms-surface.vert').write_bytes(b'vertices')
        with tempfile.TemporaryDirectory() as folder, \
             patch.dict(sys.modules,{'Bio':bio,'Bio.PDB':pdb,'Bio.PDB.ResidueDepth':rd}), \
             patch.object(native,'_tool',side_effect=tool), \
             patch.object(native,'bound_records',side_effect=lambda records,*a:list(records)):
            try:result=native._depth(object(),Path(folder),{},5)
            finally:
                self.assertEqual(thread.name,before)
                if sys.platform=='linux' and sys.version_info>=(3,14):
                    self.assertNotEqual(Path(f'/proc/self/task/{get_native_id()}/comm').read_text().strip(),'dreamm-depth')
        return result,events

    def test_label_only_during_python_depth_and_values_unchanged(self):
        result,events=self.exercise()
        self.assertEqual(events,['tool','surface','depth','ca-depth'])
        self.assertEqual(result,[('A',42,' ','ALA',{'res_depth':1.,'ca_depth':2.})])

    def test_calculation_failure_clears_label_and_preserves_exception(self):
        with self.assertRaisesRegex(ValueError,'calculation error'):self.exercise(fail=True)
