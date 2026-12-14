"""Optional author atom/component identities; raw CIF fields remain untouched."""
import unittest
from unittest.mock import patch

try:
    import gemmi
except ImportError:
    gemmi = None

from dreamm_m1 import mmcif_input as reader
from dreamm_m1.identity import digest
from dreamm_m1.mmcif_evidence import _cif_key
from dreamm_ensemble.frames import project_mmcif


TAGS = ('group_PDB id type_symbol label_atom_id label_alt_id label_comp_id '
        'label_asym_id label_entity_id label_seq_id pdbx_PDB_ins_code Cartn_x Cartn_y '
        'Cartn_z occupancy B_iso_or_equiv auth_seq_id auth_asym_id pdbx_PDB_model_num').split()


def cif(optional=(), models=1, **overrides):
    tags = TAGS + list(optional)
    rows = []
    for model in range(1, models + 1):
        for i, name in enumerate(('N', 'CA', 'C', 'O'), 1):
            fields = dict(zip(TAGS, ('ATOM', str(i), name[0], name, '.', 'GLY', 'A', '1', '4', 'A',
                                    str(i), '0', '0', '1.00', '20.00', '4', 'A', str(model))))
            fields.update(auth_atom_id=name, auth_comp_id='GLY')
            fields.update(overrides)
            rows.append(' '.join(fields[tag] for tag in tags))
    return ('data_test\nloop_\n' + ''.join('_atom_site.' + t + '\n' for t in tags)
            + '\n'.join(rows) + '\n#\n').encode()


def read(raw):
    with patch.object(reader, 'verified_gemmi', return_value=(gemmi, {})):
        return reader.read_mmcif_source(raw, expected_sha256=digest(raw))


@unittest.skipIf(gemmi is None, 'Gemmi is supplied by the scientific runtime')
class OptionalAuthorIdentities(unittest.TestCase):
    def test_each_optional_combination_preserves_raw_source_and_projection(self):
        expected = project_mmcif(read(cif(('auth_atom_id', 'auth_comp_id'), models=2)))[0]
        for optional in ((), ('auth_atom_id',), ('auth_comp_id',), ('auth_atom_id', 'auth_comp_id')):
            with self.subTest(optional=optional):
                raw = cif(optional, models=2)
                source = read(raw)
                self.assertEqual(source.original, raw)
                self.assertEqual(source.model_ids, ('1', '2'))
                self.assertEqual(project_mmcif(source)[0], expected)
                atom = source.atoms[0]
                self.assertEqual(_cif_key(atom)[2:4], ('GLY', 'N'))
                for author, label in reader.IDENTITY_FALLBACKS.items():
                    self.assertEqual(author in atom.fields, author in optional)
                    self.assertEqual('_atom_site.' + author in source.tags, author in optional)
                    self.assertEqual(author in atom.receipt()['fields'], author in optional)
                    if author not in optional:
                        self.assertIs(atom.field(author), atom.fields[label])

    def test_present_author_identities_take_precedence(self):
        source = read(cif(('auth_atom_id', 'auth_comp_id'), auth_comp_id='ALA'))
        self.assertEqual(source.atoms[0].field('auth_comp_id').value, 'ALA')
        self.assertEqual(source.atoms[0].fields['label_comp_id'].value, 'GLY')
        self.assertEqual(source.atoms[0].residue.source_resname, 'ALA')
        # A supplied author name, including a different valid spelling, remains authoritative.
        source = read(cif(('auth_atom_id',)).replace(b'20.00 4 A 1 N\n', b'20.00 4 A 1 NX\n'))
        self.assertEqual(source.atoms[0].field('auth_atom_id').value, 'NX')

    def test_present_null_author_values_do_not_fall_back(self):
        for field in reader.IDENTITY_FALLBACKS:
            raw = cif((field,))
            raw = raw.replace(b' GLY\n', b' ?\n') if field == 'auth_comp_id' else raw.replace(b' 1 N\n', b' 1 ?\n')
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'missing required atom/residue identity'):
                read(raw)

    def test_duplicate_and_invalid_numeric_checks_remain(self):
        raw = cif()
        lines = raw.splitlines()
        duplicate = b'\n'.join(lines[:-1] + [lines[-2], lines[-1]]) + b'\n'
        for invalid in (duplicate, raw.replace(b'1 0 0 1.00', b'NaN 0 0 1.00'), raw.replace(b'1.00', b'1.10')):
            with self.subTest(invalid=invalid[-70:]), self.assertRaises(ValueError):
                read(invalid)


if __name__ == '__main__':
    unittest.main()
