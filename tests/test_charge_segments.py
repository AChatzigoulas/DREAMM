"""Full author-locator charge correspondence, without native scientific tools."""
from types import SimpleNamespace
import unittest

from dreamm.charge_stage import serializer_identities
from dreamm_m1.identity import Locator, digest, resolve_author_locator
from dreamm_m1.local_budget import local_budget, MIB
from dreamm_m1.pdb_input import read_pdb_source
from dreamm_m1.preparation import charge_correspondence, read_pqr


def atom(serial=1, name='CA', chain='A', number=1, insertion=' ', segment=''):
    return (f'ATOM  {serial:5d} {name:>4} ALA {chain}{number:4d}{insertion}   '
            f'{serial:8.3f}{0:8.3f}{0:8.3f}{1:6.2f}{20:6.2f}      {segment:<4}{name[0]:>2}  \n').encode()


def parsed(*atoms):
    raw=b''.join(atoms)+b'END\n'
    return read_pdb_source(raw,expected_sha256=digest(raw))


def pqr(serial=1, name='CA', chain=None, number=1, insertion='', charge='0.1234'):
    return (f'ATOM {serial} {name} ALA '+(chain+' ' if chain is not None else '')+
            f'{number}{insertion} {serial}.000 0.000 0.000 {charge} 1.7000\n').encode()


def bind(before, raw, metadata=None):
    bindings={a.locator:a.residue for a in before.atoms}
    with local_budget(16*MIB,16*MIB):
        rows=read_pqr(raw,serialization=metadata)
        return charge_correspondence(before,rows,bindings)


class ChargeSegmentTests(unittest.TestCase):
    def test_native_replaced_heavy_atoms_use_full_chemical_identity(self):
        before=parsed(atom(chain='A',number=17,insertion='B',segment='X'),
                      atom(2,chain='B',number=17,insertion='B',segment='Y'))
        metadata=[dict(serial=str(i),chain=c,segment=s,name='CA',resnum='17',insertion='B',input_atom_uid=None)
                  for i,c,s in ((1,'A','X'),(2,'B','Y'))]
        result=bind(before,pqr(number=17,insertion='B')+pqr(2,number=17,insertion='B'),metadata)
        self.assertFalse(result['missing_input_atom_uids'])
        self.assertEqual([r['preparation_atom_uid'] for r in result['rows']],[a.uid for a in before.atoms])
        self.assertTrue(all(r['serializer_input_atom_uid'] is None for r in result['rows']))

    def test_missing_heavy_chemical_identity_is_still_missing(self):
        before=parsed(atom(segment='S'))
        metadata=[dict(serial='1',chain='A',segment='S',name='N',resnum='1',insertion='',input_atom_uid=None)]
        result=bind(before,pqr(name='N'),metadata)
        self.assertEqual(result['missing_input_atom_uids'],[before.atoms[0].uid])

    def test_rebuilt_same_name_hydrogen_is_not_claimed_as_surviving_input(self):
        before=parsed(atom(segment='S'),atom(2,name='HT1',segment='S'))
        metadata=[dict(serial=str(i),chain='A',segment='S',name=name,resnum='1',insertion='',
                       input_atom_uid=before.atoms[0].uid if i==1 else None) for i,name in ((1,'CA'),(2,'HT1'))]
        change={'input_atom_uid':before.atoms[1].uid,'input_atom_name':'HT1','locator':vars(before.atoms[1].locator),
                'declared_element':'H','operation':'pdb2pqr-propka-remove_hydrogens'}
        ledger={'schema':'dreamm-pqr-serializer/2','input_sha256':before.sha256,'atoms':metadata,'removed_input_hydrogens':[change]}
        result=bind(before,pqr()+pqr(2,name='HT1'),ledger)
        self.assertFalse(result['missing_input_atom_uids'])
        self.assertIsNone(result['rows'][1]['preparation_atom_uid'])

    def test_empty_and_nonempty_segments_and_absent_chain(self):
        for segment in ('','A','SEG2'):
            for chain in (None,'A'):
                with self.subTest(segment=segment,chain=chain):
                    result=bind(parsed(atom(segment=segment)),pqr(chain=chain))
                    self.assertEqual(result['rows'][0]['derived_locator'],vars(Locator('A','1',' ',segment)))
                    self.assertEqual(result['rows'][0]['charge_raw'],'0.1234')
                    self.assertEqual(result['rows'][0]['radius_raw'],'1.7000')
                    self.assertFalse(result['missing_input_atom_uids'])

    def test_empty_segment_does_not_win_over_nonempty_candidate(self):
        for segments in (('','S'),('S','')):
            before=parsed(*(atom(i,segment=s) for i,s in enumerate(segments,1)))
            with self.assertRaisesRegex(ValueError,'ambiguous full residue locator'):
                bind(before,pqr(chain='A'))

    def test_ambiguous_nonempty_segments_rejected(self):
        with self.assertRaisesRegex(ValueError,'ambiguous full residue locator'):
            bind(parsed(atom(segment='X'),atom(2,segment='Y')),pqr())

    def test_explicit_serializer_distinguishes_empty_and_nonempty(self):
        before=parsed(atom(segment=''),atom(2,segment='S'))
        metadata=[dict(serial=str(i),chain='A',segment=s,name='CA',resnum='1',insertion='')
                  for i,s in enumerate(('','S'),1)]
        result=bind(before,pqr()+pqr(2,charge='-0.9876'),metadata)
        self.assertEqual([r['derived_locator']['segment'] for r in result['rows']],['','S'])
        self.assertEqual([r['charge_raw'] for r in result['rows']],['0.1234','-0.9876'])
        self.assertFalse(result['missing_input_atom_uids'])

    def test_chain_only_serializer_is_not_segment_evidence(self):
        metadata=[dict(serial='1',chain='A',name='CA',resnum='1',insertion='')]
        with self.assertRaisesRegex(ValueError,'ambiguous full residue locator'):
            bind(parsed(atom(segment=''),atom(2,segment='S')),pqr(),metadata)

    def test_conflicting_segment_evidence_rejected(self):
        metadata=[dict(serial='1',chain='A',segment='BAD',name='CA',resnum='1',insertion='')]
        with self.assertRaisesRegex(ValueError,'missing full residue locator'):
            bind(parsed(atom(segment='S')),pqr(),metadata)

    def test_malformed_serializer_segment_rejected(self):
        for segment in (None,' BAD','12345','\n'):
            metadata=[dict(serial='1',chain='A',segment=segment,name='CA',resnum='1',insertion='')]
            with self.subTest(segment=segment),self.assertRaisesRegex(ValueError,'invalid serializer segment'):
                bind(parsed(atom(segment='S')),pqr(),metadata)

    def test_repeated_numbers_chains_and_insertions(self):
        before=parsed(atom(chain='A',number=4,insertion='A',segment='X'),
                      atom(2,chain='B',number=4,insertion='A',segment='Y'),
                      atom(3,chain='A',number=4,insertion=' ',segment='Z'))
        result=bind(before,pqr(chain='A',number=4,insertion='A')+
                    pqr(2,chain='B',number=4,insertion='A')+pqr(3,chain='A',number=4))
        self.assertEqual([r['derived_locator']['segment'] for r in result['rows']],['X','Y','Z'])
        self.assertFalse(result['missing_input_atom_uids'])

    def test_absent_chains_need_unique_explicit_serializer_evidence(self):
        before=parsed(atom(chain='A',segment='X'),atom(2,chain='B',segment='Y'))
        raw=pqr()+pqr(2)
        metadata=[dict(serial=str(i),chain=c,name='CA',resnum='1',insertion='')
                  for i,c in enumerate(('A','B'),1)]
        self.assertFalse(bind(before,raw,metadata)['missing_input_atom_uids'])
        with self.assertRaises(ValueError):bind(before,raw)

    def test_wrong_residue_chain_and_insertion_rejected(self):
        before=parsed(atom(segment='S'))
        for raw in (pqr(number=2),pqr(chain='B'),pqr(insertion='A'),pqr().replace(b'ALA',b'GLY')):
            with self.subTest(raw=raw),self.assertRaises(ValueError):bind(before,raw)

    def test_atom_coverage_duplicate_and_conflicting_evidence_remain_checked(self):
        before=parsed(atom(segment='S'),atom(2,name='N',segment='S'))
        result=bind(before,pqr())
        self.assertEqual(result['missing_input_atom_uids'],[before.atoms[1].uid])
        with self.assertRaises(ValueError):bind(before,pqr()+pqr(2))
        rows=read_pqr(pqr(chain='A'));rows[0]['serializer_chain']='B'
        with self.assertRaisesRegex(ValueError,'conflicting PQR'):
            charge_correspondence(before,rows,{a.locator:a.residue for a in before.atoms})
        with self.assertRaisesRegex(ValueError,'explicit pre-prepare binding'):
            charge_correspondence(before,read_pqr(pqr()),{})

    def test_other_segmentless_consumers_resolve_full_ca_locator(self):
        self.assertEqual(resolve_author_locator([Locator('A','4','A','X')],'A','4','A'),Locator('A','4','A','X'))
        with self.assertRaises(ValueError):
            resolve_author_locator([Locator('A','4'),Locator('A','4',' ','X')],'A','4')

    def test_explicit_atom_renames_do_not_use_a_colliding_old_name(self):
        before=parsed(atom(name='HB1',segment='S'),atom(2,name='HB2',segment='S'))
        metadata=[dict(serial=str(i),chain='A',segment='S',name=name,resnum='1',insertion='',
                       input_atom_uid=before.atoms[i-1].uid)
                  for i,name in enumerate(('HB2','HB3'),1)]
        result=bind(before,pqr(name='HB2')+pqr(2,name='HB3'),metadata)
        self.assertEqual([r['preparation_atom_uid'] for r in result['rows']],[a.uid for a in before.atoms])
        self.assertFalse(result['missing_input_atom_uids'])

    def test_replaced_heavy_object_preserves_unique_chemical_correspondence(self):
        before=parsed(atom(segment='S'))
        metadata=[dict(serial='1',chain='A',segment='S',name='CA',resnum='1',insertion='',input_atom_uid=None)]
        result=bind(before,pqr(),metadata)
        self.assertEqual(result['rows'][0]['preparation_atom_uid'],before.atoms[0].uid)
        self.assertFalse(result['missing_input_atom_uids'])

    def test_conflicting_input_ancestry_and_duplicate_use_rejected(self):
        before=parsed(atom(segment='S'),atom(2,number=2,segment='S'))
        metadata=[dict(serial='1',chain='A',segment='S',name='CA',resnum='1',insertion='',input_atom_uid=before.atoms[1].uid)]
        with self.assertRaisesRegex(ValueError,'matching input residue binding'):bind(before,pqr(),metadata)
        metadata[0]['input_atom_uid']=before.atoms[0].uid
        metadata.append(dict(metadata[0],serial='2',name='H'))
        with self.assertRaisesRegex(ValueError,'more than once'):bind(before,pqr()+pqr(2,name='H'),metadata)

    def test_native_hydrogen_rebuild_ledger_accounts_for_input_without_false_identity(self):
        before=parsed(atom(segment='S'),atom(2,name='HT1',segment='S'))
        atoms=[dict(serial=str(i),chain='A',segment='S',name=n,resnum='1',insertion='',
                    input_atom_uid=before.atoms[0].uid if i==1 else None) for i,n in ((1,'CA'),(2,'H1'))]
        change={'input_atom_uid':before.atoms[1].uid,'input_atom_name':'HT1','locator':vars(before.atoms[1].locator),
                'declared_element':'H','operation':'pdb2pqr-propka-remove_hydrogens'}
        ledger={'schema':'dreamm-pqr-serializer/2','input_sha256':before.sha256,'atoms':atoms,'removed_input_hydrogens':[change]}
        result=bind(before,pqr()+pqr(2,name='H1'),ledger)
        self.assertFalse(result['missing_input_atom_uids'])
        self.assertEqual(result['removed_input_hydrogens'],[change])
        self.assertIsNone(result['rows'][1]['preparation_atom_uid'])
        ledger['input_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'input hash differs'):bind(before,pqr()+pqr(2,name='H1'),ledger)

    def test_ledger_cannot_hide_missing_heavy_atom(self):
        before=parsed(atom(segment='S'),atom(2,name='N',segment='S'))
        ledger={'schema':'dreamm-pqr-serializer/2','input_sha256':before.sha256,
                'atoms':[dict(serial='1',chain='A',segment='S',name='CA',resnum='1',insertion='')],
                'removed_input_hydrogens':[{'input_atom_uid':before.atoms[1].uid,'input_atom_name':'N',
                 'locator':vars(before.atoms[1].locator),'declared_element':'N','operation':'pdb2pqr-propka-remove_hydrogens'}]}
        with self.assertRaisesRegex(ValueError,'unproven input hydrogen'):bind(before,pqr(),ledger)

    def test_serializer_uses_actual_residue_anchor_for_new_hydrogens(self):
        before=parsed(atom(segment='S'))
        residue=SimpleNamespace(atoms=[])
        ca=SimpleNamespace(serial=1,name='CA',chain_id='A',res_seq=1,ins_code='',seg_id='S',residue=residue)
        h=SimpleNamespace(serial=2,name='H',chain_id='A',res_seq=1,ins_code='',seg_id=None,residue=residue)
        residue.atoms=[ca,h]
        rows=serializer_identities([ca,h],before)
        self.assertEqual([r['segment'] for r in rows],['S','S'])
        ca.seg_id='BAD'
        with self.assertRaises(ValueError):serializer_identities([ca,h],before)
        ca.seg_id='S';residue.atoms.append(ca)
        with self.assertRaises(ValueError):serializer_identities([ca,h],before)


if __name__=='__main__':unittest.main()
