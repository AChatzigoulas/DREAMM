"""Portable presentation-only PyMOL exports; no scientific calculations."""
import gzip
from copy import copy
import base64
import io
import posixpath
import re
import zipfile
import zlib
from pathlib import PurePosixPath

from dreamm_m1.identity import canonical, digest, require
from dreamm_m1.local_budget import artifact_bytes


def pdb_data(data):
    if data[:2]==b'\x1f\x8b':
        chunks=[];size=0
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            while True:
                block=stream.read(min(1024**2,artifact_bytes()-size+1))
                if not block:break
                size+=len(block);require(size<=artifact_bytes(),'EXPORT_INVALID','embedded structure bound')
                chunks.append(block)
        data=b''.join(chunks)
    require(len(data)<=artifact_bytes() and b'\x00' not in data, 'EXPORT_INVALID', 'embedded structure bound')
    text=data.decode('ascii')
    require(not any(line.strip().lower()=='embed end' for line in text.splitlines()),
            'EXPORT_INVALID','embedded structure contains a command delimiter')
    return data


def embedded_script(loads, commands):
    """Ordinary PML with read_pdbstr and bundled-Python codecs; no file paths.

    Native embed/load_embedded is restricted to special .p1m files in some
    PyMOL releases. A Python block keeps the standard .pml opening workflow.
    """
    result=[b'# DREAMM portable PyMOL/1. Computational predictions, not experimental binding evidence.\n',
            b'python\nfrom pymol import cmd as _dreamm_cmd\nimport base64 as _dreamm_b64\nimport zlib as _dreamm_zlib\n']
    for name,data in loads:
        require(re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',name), 'EXPORT_INVALID', 'PyMOL object identifier')
        data=pdb_data(data);require(data,'EXPORT_INVALID','empty embedded molecular object')
        encoded=base64.b64encode(zlib.compress(data,9)).decode('ascii')
        result.append(b'_dreamm_pdb = (\n')
        result.extend(('    '+repr(encoded[i:i+100])+'\n').encode('ascii') for i in range(0,len(encoded),100))
        result.append((')\n_dreamm_cmd.delete('+repr(name)+')\n_dreamm_cmd.read_pdbstr('
                       '_dreamm_zlib.decompress(_dreamm_b64.b64decode(_dreamm_pdb)).decode("ascii"), '+repr(name)+')\n').encode('ascii'))
    result.append(b'del _dreamm_pdb\npython end\n')
    result.append(('\n'.join(commands)+'\n').encode('ascii'))
    return b''.join(result)


def portable_existing_script(raw, filename, read):
    """Upgrade earlier first-party PMLs without changing their molecular data."""
    text=raw.decode('ascii')
    if text.startswith('# DREAMM portable PyMOL/1.'):return raw
    lines=text.splitlines();loads=[];commands=[];objects={};selections={}
    stem=re.sub(r'[^A-Za-z0-9_]','_',PurePosixPath(PurePosixPath(filename).stem).stem)
    ensemble=False
    for line in lines:
        if line.startswith('load '):
            parts=line[5:].split(',');require(len(parts)==2,'EXPORT_INVALID','unsupported legacy PyMOL load')
            path,obj=(p.strip() for p in parts)
            require(not PurePosixPath(path).is_absolute() and '\\' not in path,
                    'EXPORT_INVALID','nonportable legacy molecular path')
            target=posixpath.normpath(posixpath.join(str(PurePosixPath(filename).parent),path))
            require(target!='..' and not target.startswith('../'),'EXPORT_INVALID','molecular path escapes archive')
            ensemble=ensemble or obj in ('protein','points')
            name=('dreamm_'+stem+('_points' if obj=='points' else '')) if obj in ('protein','points') else obj
            data=pdb_data(read(target))
            if obj=='points' and not any(l.startswith((b'ATOM  ',b'HETATM')) for l in data.splitlines()):
                objects[obj]='none'
            else:objects[obj]=name;loads.append((name,data))
        else:commands.append(line)
    if not loads:return raw  # ExProSE PCA pseudoatom drawings already contain their data.
    require(objects.get('points')!='none' or not any(line.startswith('select dreamm_pocket_') for line in commands),
            'EXPORT_INVALID','selected pocket has no visualization points')
    if ensemble:
        for line in commands:
            if line.startswith('select '):
                name=line[7:].split(',',1)[0].strip()
                if name.startswith('dreamm_'):selections[name]='dreamm_'+stem+'_'+name[7:]
    mapping={**objects,**selections};converted=[]
    if ensemble:
        protein=objects['protein']
        converted.extend(['hide everything, '+protein,'color slate, '+protein])
        if objects.get('points')=='none':converted.append('delete '+protein+'_points')
    for line in commands:
        if line.startswith('#'):
            converted.append(line.replace(';','.'));continue
        for old,new in mapping.items():line=re.sub(r'(?<![A-Za-z0-9_])'+re.escape(old)+r'(?![A-Za-z0-9_])',new,line)
        if line=='hide everything' and len(loads)==1:line+=', '+loads[0][0]
        if line.startswith('select dreamm_membrane,') and len(loads)==1:
            name,selection=line.split(',',1);line=name+', '+loads[0][0]+' and ('+selection.strip()+')'
        if line.startswith('zoom ') and ',' not in line:line+=', 4'
        converted.append(line)
        if ensemble and line.startswith('select ') and line.split(',',1)[0].endswith('_membrane'):
            converted.append('color orange, '+line[7:].split(',',1)[0])
    return embedded_script(loads,converted)


def portable_archive(source, destination):
    """Derive a new download archive; keep the original scientific archive intact."""
    changes={}
    with zipfile.ZipFile(source) as original:
        names=original.namelist();require(len(names)==len(set(names)), 'EXPORT_INVALID','duplicate archive members')
        for name in names:
            if name.endswith('.pml'):
                before=original.read(name);after=portable_existing_script(before,name,original.read)
                if after!=before:changes[name]=after
            elif name=='README.txt':
                before=original.read(name)
                after=before.replace(b'Open view.pml in PyMOL from this directory.',
                    b'Open view.pml directly in PyMOL. The structure is embedded, independent of the working directory.')
                if after!=before:changes[name]=after
        if 'zip-members.json' in names and changes:
            import json
            index=json.loads(original.read('zip-members.json'))
            for name,data in changes.items():
                require(name in index,'EXPORT_INVALID','unindexed PyMOL export')
                index[name]={'bytes':len(data),'sha256':digest(data)}
            changes['zip-members.json']=canonical(index)
        with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED) as target:
            for info in original.infolist():
                data=changes[info.filename] if info.filename in changes else original.read(info.filename)
                target.writestr(copy(info),data)
        with zipfile.ZipFile(destination) as target:
            require(target.namelist()==names and target.testzip() is None,'EXPORT_INVALID','portable ZIP integrity')
            for name in names:
                expected=changes[name] if name in changes else original.read(name)
                require(target.read(name)==expected,'EXPORT_INVALID','archive content changed unexpectedly')
    return {'changed_members':sorted(changes),'scientific_calculation_performed':False}
