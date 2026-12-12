"""Selected prepared conformations: no atom rewriting or protein-name exceptions."""
import unittest
from dreamm_m1.wclq import protein_ca, WclqError


def atom(serial, name, number, *, alt=' ', chain='A', insertion=' ', xyz=(1.,2.,3.)):
    return (f'ATOM  {serial:5d} {name:>4s}{alt}PHE {chain}{number:4d}{insertion}   '
            f'{xyz[0]:8.3f}{xyz[1]:8.3f}{xyz[2]:8.3f}  0.60 12.00           C  \n').encode()


class SelectedAltlocTests(unittest.TestCase):
    def test_selected_labels_are_general_and_preserve_ca_coordinates(self):
        for alt in ('A','B'):
            raw=atom(1,'CA',240)+atom(2,'CB',240,alt=alt)
            before=raw
            chains=protein_ca(raw,'arbitrary_Prot.pdb')
            self.assertEqual(chains['A'][0]['ca'],(1.,2.,3.))
            self.assertEqual(chains['A'][0]['resnum'],240)
            self.assertEqual(raw,before)

    def test_selected_ca_and_blank_backbone_have_one_identity(self):
        raw=atom(1,'N',1)+atom(2,'CA',1,alt='A')+atom(3,'CB',1,alt='A')
        self.assertEqual(len(protein_ca(raw,'reference.pdb')['A']),1)

    def test_repeated_atom_is_rejected_even_with_different_altloc(self):
        for second in (' ','A','B'):
            with self.assertRaisesRegex(WclqError,'duplicate atom identity'):
                protein_ca(atom(1,'CA',1)+atom(2,'CA',1,alt=second),'reference.pdb')

    def test_unselected_multiple_conformers_are_rejected(self):
        with self.assertRaisesRegex(WclqError,'ambiguous alternate conformations'):
            protein_ca(atom(1,'CA',1)+atom(2,'CB',1,alt='A')+atom(3,'CG',1,alt='B'),'reference.pdb')

    def test_missing_ca_and_conflicting_residues_remain_invalid(self):
        with self.assertRaisesRegex(WclqError,'missing Ca'):
            protein_ca(atom(1,'CB',1,alt='A'),'reference.pdb')
        with self.assertRaisesRegex(WclqError,'conflicting residue'):
            protein_ca(atom(1,'CA',1)+atom(2,'CB',1).replace(b'PHE',b'ALA'),'reference.pdb')
