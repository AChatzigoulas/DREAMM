"""Capture chain identities from the original PDB2PQR serializer.

The fixed --whitespace PQR omits chain fields and TER. Capture the identities
at serialization, preserving the invocation and returned PQR bytes.
"""
import logging
from pathlib import Path
import sys

from dreamm_m1.identity import Locator, canonical, digest, require
from dreamm_m1.pdb_input import read_pdb_source
from dreamm_m1.preparation import PDB2PQR_OPTIONS
from .modern_runtime import enable_imports, verify_python_versions


def serializer_identities(atomlist, before, ancestry=None):
    """Bind serialized atoms via their native residue's retained C-alpha identity.

    New hydrogens need not carry seg_id themselves. Their PDB2PQR residue
    object supplies its original CA anchor, never an inferred bond or position.
    """
    anchors = {(a.locator, a.atom_name_raw.strip()) for a in before.atoms}
    rows = []
    for atom in atomlist:
        ca = [a for a in atom.residue.atoms if a.name == 'CA']
        require(len(ca) == 1 and isinstance(ca[0].seg_id, str),
                'CHARGE_MAPPING_UNPROVEN', 'serializer residue lacks one explicit CA segment')
        segment = ca[0].seg_id.strip()
        locator = Locator(str(atom.chain_id), str(atom.res_seq), str(atom.ins_code) or ' ', segment)
        require((locator, 'CA') in anchors and
                (str(ca[0].chain_id),str(ca[0].res_seq),str(ca[0].ins_code) or ' ')
                == (locator.chain,locator.resnum,locator.insertion),
                'CHARGE_MAPPING_UNPROVEN', 'serializer CA has no explicit input binding')
        row={'serial':str(atom.serial),'chain':locator.chain,'segment':segment,
             'name':str(atom.name),'resnum':locator.resnum,'insertion':str(atom.ins_code)}
        if ancestry is not None:
            row['input_atom_uid']=ancestry.get(atom)
        rows.append(row)
    return rows


def main():
    require(len(sys.argv)==4,'CHARGE_MAPPING_UNPROVEN','fixed charge stage paths required')
    source, pqr, receipt = map(Path,sys.argv[1:])
    interpreter=Path(sys.executable).absolute()
    require(interpreter.parent.name=='bin' and interpreter.parent.parent.name=='charge',
            'SCIENTIFIC_RUNTIME_MISMATCH','verified charge interpreter layout required')
    enable_imports(interpreter.parents[2],stage='charge')
    verify_python_versions('charge')
    from pdb2pqr import io,pdb,structures,biomolecule,aa,na
    from pdb2pqr.main import main as charge
    serializer=io.print_biomolecule_atoms
    captured=[]
    raw=source.read_bytes()
    before=read_pdb_source(raw,expected_sha256=digest(raw))
    by_serial={int(a.serial_raw):a for a in before.atoms}
    require(len(by_serial)==len(before.atoms),'CHARGE_MAPPING_UNPROVEN','input atom serials collide')
    ancestry={}
    removed=[]
    constructors={cls:cls.__init__ for cls in (pdb.ATOM,pdb.HETATM,structures.Atom)}
    remove_hydrogens=biomolecule.Biomolecule.remove_hydrogens

    def observe_record(original):
        def capture_record(record,line):
            original(record,line)
            atom=by_serial.get(record.serial)
            require(atom is not None and
                    (record.chain_id,str(record.res_seq),record.ins_code or ' ',record.seg_id,
                     record.res_name,record.name)==
                    (atom.locator.chain,atom.locator.resnum,atom.locator.insertion,atom.locator.segment,
                     atom.residue.source_resname,atom.atom_name_raw.strip()),
                    'CHARGE_MAPPING_UNPROVEN','PDB2PQR input atom differs from explicit source identity')
            ancestry[record]=atom.uid
        return capture_record

    def observe_atom(atom,source_atom=None,type_='ATOM',residue=None):
        constructors[structures.Atom](atom,source_atom,type_,residue)
        # A rebuilt atom can be constructed by cloning a CA object. That is
        # not ancestry: only original parsed PDB records identify input atoms.
        if isinstance(source_atom,(pdb.ATOM,pdb.HETATM)) and source_atom in ancestry:
            ancestry[atom]=ancestry[source_atom]

    def observe_removal(molecule):
        observed=[atom for residue in molecule.residues if isinstance(residue,(aa.Amino,na.Nucleic))
                  for atom in residue.atoms if atom.is_hydrogen and atom in ancestry]
        value=remove_hydrogens(molecule)
        for atom in observed:
            require(all(other is not atom for other in atom.residue.atoms),
                    'CHARGE_MAPPING_UNPROVEN','observed hydrogen removal did not occur')
            uid=ancestry[atom]
            original=next(a for a in before.atoms if a.uid==uid)
            removed.append({'input_atom_uid':uid,'input_atom_name':original.atom_name_raw.strip(),
                            'locator':vars(original.locator),'declared_element':original.element_raw.strip(),
                            'operation':'pdb2pqr-propka-remove_hydrogens'})
        return value

    def capture(atomlist, chainflag=False, pdbfile=False):
        value=serializer(atomlist,chainflag=chainflag,pdbfile=pdbfile)
        if not pdbfile:
            require(not captured and not chainflag,'CHARGE_MAPPING_UNPROVEN','unexpected PQR serialization')
            captured.extend(serializer_identities(atomlist,before,ancestry))
        return value

    logging.captureWarnings(True)
    io.print_biomolecule_atoms=capture
    pdb.ATOM.__init__=observe_record(constructors[pdb.ATOM])
    pdb.HETATM.__init__=observe_record(constructors[pdb.HETATM])
    structures.Atom.__init__=observe_atom
    biomolecule.Biomolecule.remove_hydrogens=observe_removal
    try:
        sys.argv=['pdb2pqr',*PDB2PQR_OPTIONS,str(source),str(pqr)]
        charge()
    finally:
        io.print_biomolecule_atoms=serializer
        for cls,constructor in constructors.items():cls.__init__=constructor
        biomolecule.Biomolecule.remove_hydrogens=remove_hydrogens
    require(captured and pqr.is_file(),'CHARGE_MAPPING_UNPROVEN','missing actual PQR serializer capture')
    with receipt.open('xb') as stream:
        stream.write(canonical({'schema':'dreamm-pqr-serializer/2','input_sha256':digest(raw),
                                'atoms':captured,'removed_input_hydrogens':removed}))
