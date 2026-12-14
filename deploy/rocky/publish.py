"""Publish verified original exports and the existing scientific viewer adapter."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys
import zipfile

PYTHON='/extra/deployment/runtime-v1.1/runtime/tree/science/bin/python3.14'


def analysis_documentation(mode, summary):
    text='DREAMM analysis documentation\n\nWorkflow: '+mode+'\n'
    for field,label in [('method','Scientific method/profile'),('frames','Analysis frames'),
                        ('reference_outcome','Reference calculation'),('ensemble_outcome','Ensemble calculation')]:
        if field in summary:text+=label+': '+str(summary[field])+'\n'
    text+='\nThe membrane classifier is applied once to the reference/first conformation.\n'
    text+='Raw labels and final membrane-penetrating residue calls are distinct.\n'
    text+='Terminal/gap flags identify residues requiring particular caution.\n'
    text+='Ensemble occurrence is a conformation count, not thermodynamic occupancy.\n'
    text+='P2Rank scores/probabilities do not establish ligand affinity or experimental binding.\n'
    text+='Conservation and ESSA retain the definitions recorded in the complete scientific archive.\n'
    text+='The archive includes the scientific tables, structures, visualization scripts and viewer mapping.\n'
    return text.encode()


def complete_archive(archive, destination, extra):
    """Preserve native scientific files; add absent user outputs without duplicates."""
    index={};signatures=set()
    with zipfile.ZipFile(archive) as source,zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED) as out:
        names=source.namelist();assert len(names)==len(set(names))
        for item in source.infolist():
            parts=item.filename.split('/')
            assert not item.filename.startswith('/') and '\\' not in item.filename and '..' not in parts
            assert stat.S_IFMT(item.external_attr>>16)!=stat.S_IFLNK
            if item.filename=='zip-members.json':continue
            checksum=hashlib.sha256();count=0
            with source.open(item) as src,out.open(item,'w') as dst:
                for block in iter(lambda:src.read(1024**2),b''):
                    count+=len(block);checksum.update(block);dst.write(block)
            assert count==item.file_size
            index[item.filename]={'bytes':count,'sha256':checksum.hexdigest()}
            signatures.add(checksum.hexdigest())
        for name,raw in extra.items():
            assert not name.startswith('/') and '\\' not in name and '..' not in name.split('/')
            pin=hashlib.sha256(raw).hexdigest()
            if name in index:
                assert index[name]=={'bytes':len(raw),'sha256':pin};continue
            if pin in signatures:continue
            out.writestr(name,raw);index[name]={'bytes':len(raw),'sha256':pin};signatures.add(pin)
        if 'zip-members.json' in names:out.writestr('zip-members.json',json.dumps(index,sort_keys=True,separators=(',',':')))


def viewer_membrane(raw, adapter):
    """Translate exported author labels using the explicit prepared mapping."""
    bound={}
    for row in adapter['residues']:
        loc=row['python_locator']
        source=row.get('source')
        chain=source['auth_chain'] if source else loc['chain']
        number=source['auth_seq'] if source else loc['resnum']
        insertion=source['insertion_raw'] if source else loc['insertion']
        if insertion is None or (source and source.get('label_chain') is not None and insertion in ('.','?')):
            assert not loc['insertion'].strip(), 'Unknown author insertion marker has a nonblank prepared code'
            insertion=''
        key=(chain.strip(),str(number)+insertion.strip())
        assert key not in bound, 'Ambiguous author residue label'
        bound[key]=loc
    out=io.StringIO(newline='')
    fields=['chain','resnum','insertion_code','Amino acid','broken_chain']
    writer=csv.DictWriter(out,fieldnames=fields,lineterminator='\n')
    writer.writeheader()
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        key=(row['chain'],row['resnum']+row.get('insertion_code',''))
        assert key in bound, 'Exported membrane call lacks an explicit author mapping'
        loc=bound[key]
        writer.writerow({'chain':loc['chain'].strip(),'resnum':loc['resnum'],
                         'insertion_code':loc['insertion'].strip(),'Amino acid':row['Amino acid'],
                         'broken_chain':row['broken_chain']})
    return out.getvalue().encode()


def publish(directory, published, job, attempt):
    """Promote bounded regular files after the unprivileged unit has stopped.

    Scientific ZIP/CSV/viewer parsing happens in build(), inside that unit.
    The privileged broker only validates the small manifest and copies bytes.
    """
    assert re.fullmatch(r'[a-f0-9]{32}',job) and re.fullmatch(r'[a-f0-9]{32}',attempt)
    opened=[]
    try:
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);opened.append(fd)
        for name in ('candidates',job):
            fd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);opened.append(fd)
        candidates=os.listdir(fd)
        assert len(candidates)==1 and re.fullmatch(r'[a-f0-9]{32}',candidates[0])
        fd=os.open(candidates[0],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);opened.append(fd)
        def source(name,limit):
            raw=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
            info=os.fstat(raw)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>limit:
                os.close(raw);raise ValueError('Unsafe publication file')
            return os.fdopen(raw,'rb'),info
        stream,_=source('manifest.json',1024**2)
        with stream:manifest=json.load(stream)
        assert set(manifest)=={'schema','summary','artifacts'} and manifest['schema']=='dreamm-web-result/1'
        artifacts=manifest['artifacts'];assert isinstance(artifacts,dict) and 1<=len(artifacts)<=256
        names=[]
        capacity=shutil.disk_usage(published).total
        for key,row in artifacts.items():
            assert re.fullmatch(r'[a-z0-9-]{1,64}',key)
            assert set(row)=={'name','role','label','bytes','sha256'}
            assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,110}',row['name'])
            assert type(row['bytes']) is int and 0<=row['bytes']<=capacity
            assert re.fullmatch(r'[a-f0-9]{64}',row['sha256'])
            assert isinstance(row['label'],str) and len(row['label'])<=200
            assert row['role'] in {'archive','structure','membrane','visualization','raw','spreadsheet','sites','pockets','summary','evidence','viewer-map'}
            names.append(row['name'])
        assert len(names)==len(set(names)) and set(os.listdir(fd))==set(names)|{'manifest.json'}
        v=os.statvfs(published)
        if sum(row['bytes'] for row in artifacts.values())+1024**2>v.f_bfree*v.f_frsize-5*1024**3:
            raise ValueError('Insufficient publication capacity above the protected 5 GiB reserve; completed science retained')
        parent=published/job;parent.mkdir(mode=0o750,exist_ok=True)
        nonce=secrets.token_hex(16);pending=parent/('.'+nonce+'.pending');pending.mkdir(mode=0o750)
        import grp
        group=grp.getgrnam('apache').gr_gid
        for row in artifacts.values():
            stream,before=source(row['name'],capacity);checksum=hashlib.sha256();count=0
            target=pending/row['name']
            with stream,(target).open('xb') as out:
                for block in iter(lambda:stream.read(1024**2),b''):
                    v=os.statvfs(published)
                    if v.f_bfree*v.f_frsize-len(block)<5*1024**3:raise ValueError('Publication stopped at filesystem safety reserve')
                    count+=len(block);assert count<=row['bytes'];checksum.update(block);out.write(block)
                after=os.fstat(stream.fileno());out.flush();os.fsync(out.fileno())
            assert count==row['bytes'] and checksum.hexdigest()==row['sha256']
            assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
            os.chown(target,0,group);target.chmod(0o640)
        path=pending/'manifest.json'
        with path.open('x') as out:
            json.dump(manifest,out,separators=(',',':'));out.flush();os.fsync(out.fileno())
        os.chown(path,0,group);path.chmod(0o640)
        for path in (parent,pending):os.chown(path,0,group);path.chmod(0o750)
        sync=os.open(pending,os.O_DIRECTORY)
        try:os.fsync(sync)
        finally:os.close(sync)
        os.rename(pending,parent/nonce)
        sync=os.open(parent,os.O_DIRECTORY)
        try:os.fsync(sync)
        finally:os.close(sync)
        return nonce
    finally:
        for item in reversed(opened):os.close(item)


def build(directory, published, job, attempt):
    assert os.geteuid()!=0, 'Scientific publication parsing must run inside the unprivileged worker'
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'web/v1/tests'))
    from viewer_evidence import reference_scene, ensemble_scene, pdb_atoms
    request=json.loads((directory/'job.json').read_bytes())
    assert request['id']==job and request['attempt']==attempt
    output=directory/'output'
    assert json.loads((output/'complete.json').read_bytes())['completed'] is True
    parent=published/job
    parent.mkdir(mode=0o750)
    nonce=secrets.token_hex(16)
    pending=parent/('.'+nonce+'.pending')
    pending.mkdir(mode=0o750)
    artifacts={}

    def add(key,name,role,label,raw):
        assert re.fullmatch(r'[a-z0-9-]{1,64}',key) and key not in artifacts
        assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,110}',name)
        assert len(raw)<=512*1024**2
        path=pending/name
        with path.open('xb') as f:f.write(raw)
        artifacts[key]={'name':name,'role':role,'label':label,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

    def add_archive(archive,name):
        assert archive.stat().st_size<=512*1024**2
        extra={row['name']:(pending/row['name']).read_bytes() for row in artifacts.values()}
        if mode not in ('M1','M2'):
            for path in sorted(archive.parent.glob('essa-frame-*.pdb.scores.json')):
                assert path.is_file() and not path.is_symlink() and path.stat().st_size<=512*1024**2
                extra['default/essa/'+path.name]=path.read_bytes()
        destination=pending/name
        complete_archive(archive,destination,extra)
        checksum=hashlib.sha256()
        with destination.open('rb') as source:
            for block in iter(lambda:source.read(1024**2),b''):
                checksum.update(block)
        artifacts['archive']={'name':name,'role':'archive','label':'Complete scientific results',
                              'bytes':destination.stat().st_size,'sha256':checksum.hexdigest()}

    mode=request['spec']['mode']
    if mode in ('M1','M2'):
        exports=output/'exports'
        archive=exports/'DREAMM-results.zip'
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
        frame=(exports/'structure.pdb').read_bytes()
        membrane=(exports/'membrane.csv').read_bytes()
        adapter=json.loads((output/'attempt/results/scientific/extraction/adapter_map.json').read_bytes())
        scene=reference_scene(frame,adapter,viewer_membrane(membrane,adapter))
        count=len(list(csv.DictReader(io.StringIO(membrane.decode()))))
        summary={'description':'Completed DREAMM membrane-residue prediction.',
                 'frames':1,'reference_outcome':'Positive · '+str(count)+' retained calls' if count else 'No retained membrane calls',
                 'ensemble_outcome':'Not requested','method':'Original DREAMM classifier'}
        add('frame-00','structure.pdb','structure','Reference structure',frame)
        add('membrane','membrane.csv','membrane','Membrane residue predictions',membrane)
        add('visualization','view.pml','visualization','PyMOL visualization',(exports/'view.pml').read_bytes())
    else:
        archive=output/'attempt/results/DREAMM-ensemble.zip'
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            names=z.namelist()
            assert len(names)==len(set(names))
            profile=json.loads(z.read('default/profile-result.json'))
            reference=json.loads(z.read('reference-membrane-and-conservation.json'))
            membrane=z.read('reference-membrane.csv')
            frame_data=[]
            for frame in profile['frames']:
                name=frame['name']
                assert name=='frame-'+str(frame['frame']).zfill(2)+'.pdb'
                raw=z.read('default/visualizations/data/'+name)
                predictions=z.read('default/'+name+'_predictions.csv')
                frame_data.append((name,raw,predictions))
                add('frame-'+str(frame['frame']).zfill(2),name,'structure','Conformation '+str(frame['frame']),raw)
                add('predictions-'+str(frame['frame']).zfill(2),name+'_predictions.csv','raw','P2Rank frame '+str(frame['frame']),predictions)
            assert len(frame_data)==(request['spec'].get('n_additional',0)+1 if mode=='M5' else len(frame_data))
            atoms,groups,_=pdb_atoms(frame_data[0][1])
            rows=[]
            for row in reference['predictions']:
                chain,number,aa=row['identity']
                match=re.fullmatch(r'(-?\d+)([^\d]?)',str(number))
                assert match, 'Unrepresentable residue label'
                key=(chain,match[1],match[2])
                assert key in groups
                residue_names={atoms[s][1] for s in groups[key]}
                assert len(residue_names)==1
                rows.append({'python_locator':{'chain':chain,'resnum':key[1],'insertion':key[2]},
                             'residue_uid':row['uid'],'processed_resname':next(iter(residue_names))})
            adapter={'residues':rows}
            mapping=[]
            for index,(name,raw,predictions) in enumerate(frame_data):
                atomic,groups,_=pdb_atoms(raw)
                mapping.append({'name':name,'index':index,'sha256':hashlib.sha256(raw).hexdigest(),
                                'atoms':len(atomic),'ca_residues':len(groups),'predictor_label_projection':[]})
            scene=ensemble_scene(frame_data,profile,adapter,viewer_membrane(membrane,adapter),mapping,direct_projection=True)
            for key,filename,role,label in [('sites','binding-sites.csv','sites','Ranked interface sites'),
                    ('sites-xlsx','binding-sites.xlsx','spreadsheet','Ranked sites spreadsheet'),
                    ('pockets','interface-pockets.csv','pockets','Membrane-interface pockets'),
                    ('pockets-xlsx','interface-pockets.xlsx','spreadsheet','Interface pockets spreadsheet'),
                    ('summary','results.txt','summary','Scientific summary'),
                    ('profile','profile-result.json','evidence','Clustering, Conservation and ESSA evidence')]:
                add(key,filename,role,label,z.read('default/'+filename))
            add('membrane','reference-membrane.csv','membrane','Reference membrane predictions',membrane)
            add('conservation','reference-membrane-and-conservation.json','evidence','M1 reference and Conservation',z.read('reference-membrane-and-conservation.json'))
        summary={'description':'Completed DREAMM ensemble analysis with P2Rank 2.5.1 default.',
                 'frames':len(frame_data),'reference_outcome':str(reference['membrane_calls'])+' retained membrane calls',
                 'ensemble_outcome':'Positive · '+str(len(profile['sites']))+' ranked sites' if profile['sites'] else 'No eligible interface sites',
                 'method':'P2Rank 2.5.1 default; original DREAMM ensemble analysis'}
    add('viewer-map','viewer-map.json','viewer-map','Verified structure and selection map',json.dumps(scene,separators=(',',':')).encode())
    add('analysis','DREAMM-analysis.txt','summary','Analysis documentation',analysis_documentation(mode,summary))
    add_archive(archive,'DREAMM-results.zip' if mode in ('M1','M2') else 'DREAMM-ensemble.zip')
    with (pending/'manifest.json').open('x') as out:
        json.dump({'schema':'dreamm-web-result/1','summary':summary,'artifacts':artifacts},out,separators=(',',':'))
        out.flush();os.fsync(out.fileno())
    for path in [parent,pending,*pending.iterdir()]:
        os.chmod(path,0o700 if path.is_dir() else 0o600)
    os.rename(pending,parent/nonce)
    fd=os.open(parent,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(nonce)


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4])
