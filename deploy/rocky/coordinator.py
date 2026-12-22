"""Private PHP socket adapter and two-slot, systemd-contained scientific queue."""
import fcntl
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import shutil
import socket
import sqlite3
import stat
import struct
import subprocess
import sys
import threading
import time
import urllib.request
sys.path.insert(0,str(Path(__file__).resolve().parent))
import administration

ROOT = Path('/extra/dreamm')
WEB = ROOT/'web-data'
JOBS = ROOT/'jobs'
STATE = ROOT/'queue'
SOCKET = Path('/run/dreamm/coordinator.sock')
BASELINE = '8199ac3b9379b380150335ccfe6b0da30b8696c7'
MIN_FREE = 5*1024**3  # Protected by ext4 reserved blocks as well as root-copy checks.
MAX_JOBS = 2
UPLOAD_LIMIT = 100000000
START_MEMORY = 512*1024**2
START_STORAGE = 256*1024**2
TOTAL_SECONDS = 86400
POOL = Path('/sys/fs/cgroup/dreamm.slice/dreamm-science.slice')
SCHEMA = 'dreamm-web-queue/1'
ID = re.compile(r'[a-f0-9]{32}')
TOKEN = re.compile(r'[a-f0-9]{64}')
STOP = threading.Event()
FAILED = threading.Event()
PUBLICATION_LOCK = threading.Lock()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise ValueError('Unexpected PDB download redirect')


def checksum(path):
    alg = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024**2), b''):
            alg.update(data)
    return alg.hexdigest()


def atomic(path, value):
    pending = path.with_name(path.name+'.pending')
    with pending.open('x') as out:
        json.dump(value,out,separators=(',',':'))
        out.flush()
        os.fsync(out.fileno())
    os.replace(pending,path)
    fd=os.open(path.parent,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


@contextmanager
def connect():
    db=sqlite3.connect(STATE/'queue.sqlite',timeout=5)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA busy_timeout=5000')
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connect() as db:
        db.executescript("""
CREATE TABLE IF NOT EXISTS jobs (
 id TEXT PRIMARY KEY, capability TEXT NOT NULL, request TEXT NOT NULL,
 spec TEXT NOT NULL, state TEXT NOT NULL, created INTEGER NOT NULL,
 started INTEGER, finished INTEGER, attempt TEXT, publication TEXT, failure TEXT, stage TEXT,
 UNIQUE(capability,request));
""")
        if 'stage' not in {r['name'] for r in db.execute('PRAGMA table_info(jobs)')}:
            db.execute('ALTER TABLE jobs ADD COLUMN stage TEXT')
        administration.initialize(db,JOBS)
    # A coordinator restart stops bound job units. Never automatically duplicate
    # a previously claimed scientific attempt.
    with connect() as db:
        for row in db.execute("SELECT id FROM jobs WHERE state='running'").fetchall():
            stop_unit(row['id'])
            finished=int(time.time())
            # A restart timestamp cannot prove when an interrupted worker ended.
            # Keep its unfinished timing unknown rather than counting downtime.
            db.execute("UPDATE jobs SET state='failed',finished=?,failure=? WHERE id=?",
                       (finished,'Execution interrupted by supervisor restart; retained checkpoints require an explicit retry.',row['id']))


def token_hash(token):
    if not isinstance(token,str) or not TOKEN.fullmatch(token):
        raise ValueError('invalid capability')
    return hashlib.sha256(token.encode()).hexdigest()


def validate(spec):
    if not isinstance(spec,dict) or spec.get('mode') not in ('M1','M2','M3','M4','M5'):
        raise ValueError('invalid mode')
    upload=spec['mode'] in ('M2','M4')
    allowed={'mode','upload_id','source_sha256','source_model_count'} if upload else {'mode','structure_id','auth_chains'}
    if upload and 'source_format' in spec:allowed.add('source_format')
    if upload and 'original_filename' in spec:allowed.add('original_filename')
    if spec['mode']=='M5':
        allowed.add('n_additional')
    if set(spec)!=allowed:
        raise ValueError('invalid input fields')
    if upload:
        name=spec.get('original_filename')
        if name is not None and (not isinstance(name,str) or not 1<=len(name)<=100
                or any(c in name for c in ('/','\\')) or any(ord(c)<32 or ord(c)==127 for c in name)):
            raise ValueError('invalid display filename')
        if name is not None:name.encode('utf-8')
        if not isinstance(spec['upload_id'],str) or not ID.fullmatch(spec['upload_id']):
            raise ValueError('invalid upload')
        if not isinstance(spec['source_sha256'],str) or not TOKEN.fullmatch(spec['source_sha256']):
            raise ValueError('invalid upload checksum')
        fmt=spec.get('source_format','pdb')
        if fmt not in ('pdb','mmcif'):
            raise ValueError('invalid upload format')
        count=spec['source_model_count']
        if not (fmt=='mmcif' and count is None) and (type(count) is not int or not 1<=count<=20000):
            raise ValueError('invalid model inventory')
    else:
        if not isinstance(spec['structure_id'],str) or not re.fullmatch(r'[1-9][A-Z0-9]{3}',spec['structure_id']):
            raise ValueError('invalid accession')
        chains=spec['auth_chains']
        if not isinstance(chains,list) or len(chains)>128 or any(
                not isinstance(c,str) or not re.fullmatch(r'[A-Za-z0-9]{1,32}',c) for c in chains):
            raise ValueError('invalid chains')
    if spec['mode']=='M5' and (type(spec['n_additional']) is not int or not 1<=spec['n_additional']<=50):
        raise ValueError('invalid generated conformation count')
    return json.dumps(spec,sort_keys=True,separators=(',',':'))


def request(body):
    if not isinstance(body,dict) or body.get('schema')!=SCHEMA:
        raise ValueError('invalid protocol')
    operation=body.get('operation')
    # Fixed read-only reports for the Apache-authenticated administration routes.
    # The socket still accepts only root or the dedicated PHP pool UID.
    if operation in ('admin_jobs','admin_system'):
        if operation=='admin_system':
            if set(body)!={'schema','operation'}:raise ValueError('unexpected report fields')
            return {'system':administration.system()}
        if set(body)!={'schema','operation','options'} or not isinstance(body['options'],dict):
            raise ValueError('invalid report options')
        with connect() as db:
            return {'report':administration.jobs(db,body['options'],lambda job:upload_failure(JOBS/job) or preparation_failure(JOBS/job,diagnostic=True))}
    administrative=operation=='admin_status'
    access=None if administrative else token_hash(body.get('capability'))
    if operation=='submit':
        if set(body)!={'schema','operation','capability','request','spec'}:
            raise ValueError('unexpected submission fields')
        if not isinstance(body['request'],str) or not ID.fullmatch(body['request']):
            raise ValueError('invalid idempotency key')
        spec=validate(body['spec'])
        if body['spec']['mode'] in ('M2','M4'):
            upload=hmac.new(body['capability'].encode(),body['spec']['source_sha256'].encode(),hashlib.sha256).hexdigest()[:32]
            if not hmac.compare_digest(upload,body['spec']['upload_id']):
                raise ValueError('upload capability mismatch')
        key=hashlib.sha256(body['request'].encode()).hexdigest()
        with connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old=db.execute('SELECT id,spec FROM jobs WHERE capability=? AND request=?',(access,key)).fetchone()
            if old:
                previous,current=json.loads(old['spec']),json.loads(spec)
                previous.pop('original_filename',None);current.pop('original_filename',None)
                return {'error':'conflict'} if previous!=current else {'id':old['id']}
            if db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]>=100:
                return {'error':'queue_full'}
            job=secrets.token_hex(16)
            db.execute('INSERT INTO jobs(id,capability,request,spec,state,created) VALUES(?,?,?,?,?,?)',
                       (job,access,key,spec,'queued',int(time.time())))
            return {'id':job}
    expected={'schema','operation','id'} if administrative else {'schema','operation','id','capability'}
    if operation not in ('status','admin_status') or set(body)!=expected:
        raise ValueError('unsupported request')
    if not isinstance(body['id'],str) or not ID.fullmatch(body['id']):
        return {'error':'not_found'}
    with connect() as db:
        row=db.execute('SELECT * FROM jobs WHERE id=?',(body['id'],)).fetchone()
        if not row or not administrative and not hmac.compare_digest(row['capability'],access):
            return {'error':'not_found'}
        spec=json.loads(row['spec'])
        position=db.execute("SELECT count(*) FROM jobs WHERE state='queued' AND rowid<=(SELECT rowid FROM jobs WHERE id=?)",
                            (row['id'],)).fetchone()[0] if row['state']=='queued' else None
        running=db.execute("SELECT count(*) FROM jobs WHERE state='running'").fetchone()[0]
    admission=admission_details(row['id'],running=running) if row['state']=='queued' else None
    failure=row['failure']
    if row['state']=='failed' and failure=='Scientific worker failed; private stage logs and checkpoints retained':
        failure=upload_failure(JOBS/row['id']) or preparation_failure(JOBS/row['id']) or failure
    if admission and admission['code']=='ready' and position>1:
        admission={'code':'queue_wait','message':'Queued — waiting for earlier submissions.'}
    return {'job':{'id':row['id'],'mode':spec['mode'],'structure_id':spec.get('structure_id'),
                   'original_filename':spec.get('original_filename'),
                   'state':row['state'],'created_at':row['created'],'started_at':row['started'],
                   'finished_at':row['finished'],'stage':row['stage'] if row['state']=='running' else admission['message'] if admission else None,
                   'admission':admission,
                   'queue_position':position,'publication':row['publication'],'warnings':[],
                   'failure':failure}}


def systemctl(*args, check=True):
    return subprocess.run(['systemctl',*args],capture_output=True,text=True,timeout=30,check=check)


def stop_unit(job):
    unit='dreamm-job@'+job+'.service'
    systemctl('stop',unit,check=False)
    info=systemctl('show',unit,'-p','ActiveState','-p','SubState',check=False).stdout
    if 'ActiveState=active' in info or 'ActiveState=deactivating' in info:
        raise RuntimeError('Worker containment cleanup is incomplete')


def memory_available():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return int(line.split()[1])*1024
    raise RuntimeError('Host memory monitor unavailable')


def oom_events():
    for line in Path('/proc/vmstat').read_text().splitlines():
        if line.startswith('oom_kill '):
            return int(line.split()[1])
    raise RuntimeError('Host OOM counter unavailable')


def qualification_jobs():
    """Explicit administrator-only staging jobs; never a public request option."""
    path=STATE/'qualification.json'
    try:fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    except FileNotFoundError:return {}
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode&0o077 or info.st_size>1024**2:
            raise ValueError('Unsafe qualification admission')
        data=json.load(stream)
    if not isinstance(data,dict) or len(data)>100 or any(not ID.fullmatch(key) or not isinstance(row,dict)
            or set(row)-{'reference'} for key,row in data.items()):
        raise ValueError('Invalid qualification admission')
    return data


def queued_candidate(db,admitted=None):
    if admitted is None:
        return db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
    if not admitted:return None
    keys=list(admitted)
    return db.execute("SELECT * FROM jobs WHERE state='queued' AND id IN ("+','.join('?' for _ in keys)+") ORDER BY rowid LIMIT 1",keys).fetchone()


def runtime_installed():
    return Path('/extra/deployment/install-full.complete').is_file()


def pool_state():
    def number(name):return int((POOL/name).read_text().strip())
    memory_stat=dict(line.split() for line in (POOL/'memory.stat').read_text().splitlines())
    reclaimable=max(0,int(memory_stat.get('inactive_file',0))-int(memory_stat.get('file_dirty',0))-int(memory_stat.get('file_writeback',0)))
    swap_free=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('SwapFree:')))*1024
    v=os.statvfs(ROOT)
    return {'memory':number('memory.current'),'swap':number('memory.swap.current'),
            'memory_max':number('memory.max'),'swap_max':number('memory.swap.max'),'reclaimable':reclaimable,
            'host_available':memory_available(),'swap_free':swap_free,
            'disk_available':v.f_bavail*v.f_frsize,'disk_physical_free':v.f_bfree*v.f_frsize}


def admission_details(job,*,running=0):
    """The same gates drive scheduling and the authenticated status response."""
    def blocked(code,message):return {'code':code,'message':message}
    try:
        if not (STATE/'scientific-admission.enabled').is_file() and job not in qualification_jobs():
            return blocked('disabled','Scientific execution is disabled by the administrator; this job remains queued.')
        if not runtime_installed():
            return blocked('installation','Waiting for the scientific installation to complete.')
        if not os.path.ismount('/extra'):
            return blocked('storage_unmounted','Scientific storage is not mounted; execution is paused.')
        if running>=MAX_JOBS:
            return blocked('worker_busy','Queued — both scientific worker slots are occupied.')
        p=pool_state()
        headroom=max(0,p['memory_max']-p['memory'])+min(p['memory'],p.get('reclaimable',0))+min(p['swap_free'],max(0,p['swap_max']-p['swap']))
        if p['host_available']<START_MEMORY or headroom<START_MEMORY:
            return blocked('memory',f'Waiting for memory: pool headroom {headroom/1024**3:.2f} GiB; host RAM {p["host_available"]/1024**3:.2f} GiB. Startup needs 0.50 GiB.')
        if p['disk_available']<START_STORAGE or p['disk_physical_free']<MIN_FREE:
            return blocked('storage',f'Waiting for storage: {p["disk_available"]/1024**3:.2f} GiB writable above the 5 GiB reserve; startup needs 0.25 GiB.')
        return blocked('ready','Queued — ready for the next worker admission check.')
    except (OSError,ValueError,RuntimeError):
        return blocked('monitor_unavailable','Admission safety checks are unavailable; execution is paused for administrator review.')


def expire():
    cutoff=int(time.time())-7*86400
    with connect() as db:
        rows=db.execute("SELECT id FROM jobs WHERE state IN ('succeeded','failed','cancelled') AND finished<?",
                        (cutoff,)).fetchall()
    for row in rows:
        stop_unit(row['id'])
        for parent in (JOBS,WEB/'published'):
            path=parent/row['id']
            if path.exists():
                if path.is_symlink() or not path.is_dir():
                    raise RuntimeError('Unexpected retained job path')
                shutil.rmtree(path)
        with connect() as db:
            db.execute('BEGIN IMMEDIATE')
            expired=db.execute("SELECT * FROM jobs WHERE id=? AND state IN ('succeeded','failed','cancelled')",(row['id'],)).fetchone()
            if expired:administration.archive(db,expired)
            db.execute('DELETE FROM job_attempts WHERE job=?',(row['id'],))
            db.execute("DELETE FROM jobs WHERE id=? AND state IN ('succeeded','failed','cancelled')",(row['id'],))
    with connect() as db:
        used={json.loads(r['spec']).get('upload_id') for r in db.execute('SELECT spec FROM jobs')}
    for path in (WEB/'uploads').iterdir():
        if re.fullmatch(r'[a-f0-9]{32}\.(?:pdb|cif)',path.name) and path.stem not in used:
            info=path.lstat()
            if stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_mtime<time.time()-2*86400:
                path.unlink()
    for path in (WEB/'sessions').iterdir():
        if re.fullmatch(r'sess_[A-Za-z0-9,-]{20,128}',path.name):
            info=path.lstat()
            if stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_mtime<cutoff:
                path.unlink()


def prepare(row, attempt):
    spec=json.loads(row['spec'])
    directory=JOBS/row['id']
    recovery=STATE/'recoveries'/(row['id']+'.json')
    plan=None
    if directory.exists():
        fd=os.open(recovery,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as stream:
            info=os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode&0o077 or info.st_size>4096:
                raise ValueError('Unsafe recovery authorization')
            plan=json.load(stream)
        inference_fields={'prior_job_attempt','checkpoint_sha256','prior_run_sha256'}
        ensemble_fields={'kind','prior_job_attempt','reference_sha256','generation_result_sha256','prior_run_sha256'}
        ensemble_plan=set(plan)==ensemble_fields and plan.get('kind')=='ensemble'
        hashes=('reference_sha256','generation_result_sha256','prior_run_sha256') if ensemble_plan else ('checkpoint_sha256','prior_run_sha256')
        if (not ensemble_plan and set(plan)!=inference_fields) or not ID.fullmatch(plan['prior_job_attempt']) or any(not TOKEN.fullmatch(plan[k]) for k in hashes):
            raise ValueError('Invalid recovery authorization')
        old=json.loads((directory/'job.json').read_bytes())
        if old['spec']!=spec or old['attempt']!=plan['prior_job_attempt'] or spec['mode'] not in (('M5',) if ensemble_plan else ('M1','M2')):
            raise ValueError('Recovery input/attempt differs')
        if checksum(directory/'output/attempt/run.json')!=plan['prior_run_sha256']:
            raise ValueError('Recovery checkpoint identity differs')
        if ensemble_plan:
            if checksum(directory/'output/reference/checkpoint.json')!=plan['reference_sha256'] or checksum(directory/'output/attempt/failed-artifacts/generation/generation-checkpoint.json')!=plan['generation_result_sha256']:
                raise ValueError('Ensemble recovery checkpoint identity differs')
        elif checksum(directory/'output/attempt/failed-artifacts/scientific/extraction/checkpoint.json')!=plan['checkpoint_sha256']:
            raise ValueError('Recovery checkpoint identity differs')
        history=directory/'recovery-history'/plan['prior_job_attempt'];history.mkdir(parents=True,mode=0o700)
        for name in ('job.json','config.json','stdout.log','stderr.log','upload-validation.log','upload-inspection.json','monitor.jsonl','reference-export.log','publication.log'):
            if (directory/name).exists():os.rename(directory/name,history/name)
        if ensemble_plan:
            for name in ('output','generation-checkpoint','generation-export.log'):
                if (directory/name).exists():os.rename(directory/name,history/name)
        name=old['source'];raw=(directory/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=old['sha256']:raise ValueError('Recovery source changed')
    else:directory.mkdir(mode=0o700)
    if plan:pass
    elif spec['mode'] in ('M2','M4'):
        name='source.cif' if spec.get('source_format','pdb')=='mmcif' else 'source.pdb'
        path=WEB/'uploads'/(spec['upload_id']+Path(name).suffix)
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as upload:
            info=os.fstat(upload.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or not 0<info.st_size<=UPLOAD_LIMIT:
                raise ValueError('Upload admission failed')
            raw=upload.read(UPLOAD_LIMIT+1)
            after=os.fstat(upload.fileno())
            if len(raw)!=info.st_size or (info.st_ino,info.st_size,info.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
                raise ValueError('Upload changed during handoff')
        if hashlib.sha256(raw).hexdigest()!=spec['source_sha256']:
            raise ValueError('Upload checksum failed')
        # A supplied upload must belong to this capability and source hash.
        # PHP uses HMAC(capability, source_sha256) as the upload identifier.
        # The capability itself is never persisted in the queue.
    else:
        url='https://files.rcsb.org/download/'+spec['structure_id']+'.cif'
        opener=urllib.request.build_opener(NoRedirect())
        with opener.open(urllib.request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'DREAMM/1.1'}),timeout=60) as response:
            if response.url!=url or response.status!=200:
                raise ValueError('Unexpected PDB download response')
            raw=response.read(64*1024**2+1)
        if not 0<len(raw)<=64*1024**2 or not re.match(b'data_'+spec['structure_id'].encode()+rb'(?:\s|$)',raw.lstrip(),re.I):
            raise ValueError('Invalid deposited structure')
        name='source.cif'
    source=directory/name
    if not plan:
        with source.open('xb') as out:out.write(raw)
    os.chmod(source,0o400)
    payload={'schema':'dreamm-staging-job/1','id':row['id'],'attempt':attempt,'spec':spec,
             'source':name,'sha256':hashlib.sha256(raw).hexdigest()}
    if plan:payload['resume_ensemble' if plan.get('kind')=='ensemble' else 'resume_inference']=plan
    approved=qualification_jobs().get(row['id'],{})
    if approved.get('reference'):
        if spec['mode'] not in ('M3','M4','M5'):raise ValueError('Unexpected qualification reference')
        reference=Path(approved['reference']).resolve()
        if Path('/extra/deployment/qualification') not in reference.parents:
            raise ValueError('Qualification reference outside retained evidence')
        meta=(reference/'checkpoint.json').read_bytes()
        inventory=json.loads(meta)['files'];total=0
        destination=directory/'reference';destination.mkdir(mode=0o700)
        for filename,pin in inventory.items():
            if not isinstance(filename,str) or not re.fullmatch(r'[A-Za-z0-9_./-]+',filename) or any(p in ('','..','.') for p in filename.split('/')):
                raise ValueError('Invalid reference filename')
            path=reference/filename
            if path.is_symlink() or reference not in path.resolve().parents:raise ValueError('Unsafe reference file')
            raw_file=path.read_bytes();total+=len(raw_file)
            if total>32*1024**2 or pin!={'bytes':len(raw_file),'sha256':hashlib.sha256(raw_file).hexdigest()}:
                raise ValueError('Qualification reference integrity failed')
            target=destination/filename;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            target.write_bytes(raw_file);target.chmod(0o600)
        (destination/'checkpoint.json').write_bytes(meta);(destination/'checkpoint.json').chmod(0o600)
        payload['qualification_reference_sha256']=hashlib.sha256(meta).hexdigest()
    atomic(directory/'job.json',payload)
    os.chmod(directory/'job.json',0o400)
    receipts=directory/'runtime-receipts'
    receipts.mkdir(mode=0o700,exist_ok=bool(plan))
    for name in ('runtime.json','installation.json','database-verification.json'):
        destination=receipts/name
        shutil.copyfile(Path('/extra/deployment/runtime-v1.1/runtime')/name,destination)
        destination.chmod(0o600)
    (directory/'tmp').mkdir(mode=0o700,exist_ok=True)
    return directory


def ownership(directory,uid,gid):
    """Change only this stopped/pre-start job tree; never follow its links."""
    for parent,dirs,files in os.walk(directory,followlinks=False):
        for name in dirs+files:os.chown(Path(parent)/name,uid,gid,follow_symlinks=False)
        if Path(parent)!=directory:os.chown(parent,uid,gid,follow_symlinks=False)
    os.chown(directory,uid,gid,follow_symlinks=False)  # Unlock visibility last.


def assign_identity(job,directory):
    runtime=Path('/run')/('dreamm-job-'+job)
    deadline=time.monotonic()+30
    while time.monotonic()<deadline and not STOP.is_set():
        try:
            info=runtime.lstat()
            if stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode) and info.st_uid>=61184:
                ownership(directory,info.st_uid,info.st_gid);return
        except FileNotFoundError:pass
        STOP.wait(.1)
    raise RuntimeError('Isolated dynamic worker identity did not become available')


def configure_identity(job):
    # systemd's implicit DynamicUser name for a template is shared by instances.
    # Give each random job a valid short, distinct name; UID/GID allocation and
    # lifetime remain managed by systemd, with no passwd entries or new service.
    name='dw-'+job[:24]
    with connect() as db:
        others=[r['id'] for r in db.execute("SELECT id FROM jobs WHERE state='running' AND id!=?",(job,))]
    if any(other[:24]==job[:24] for other in others):raise RuntimeError('Dynamic identity name collision')
    directory=Path('/run/systemd/system')/('dreamm-job@'+job+'.service.d')
    directory.mkdir(mode=0o755,exist_ok=True)
    path=directory/'identity.conf'
    pending=path.with_suffix('.pending')
    pending.write_text('[Service]\nUser='+name+'\nGroup='+name+'\n');pending.chmod(0o644);os.replace(pending,path)
    systemctl('daemon-reload')


def claim(row):
    attempt=secrets.token_hex(16)
    started=int(time.time())
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT count(*) FROM jobs WHERE state='running'").fetchone()[0]>=MAX_JOBS:return None
        changed=db.execute("UPDATE jobs SET state='running',started=?,attempt=?,stage=?,finished=NULL,failure=NULL,publication=NULL WHERE id=? AND state='queued'",
                           (started,attempt,'Starting isolated scientific worker',row['id'])).rowcount
        if changed:administration.start_attempt(db,row['id'],attempt,started)
    return attempt if changed==1 else None


def size(directory):
    total=0
    for root,dirs,files in os.walk(directory,followlinks=False):
        for name in files:
            item=Path(root)/name
            info=item.lstat()
            if not stat.S_ISLNK(info.st_mode):total+=info.st_size
    return total


def stage_for_commands(commands,process_names=()):
    stages=[];descriptors=False
    if 'dreamm-depth' in process_names:
        stages.append('Feature extraction — Surface depth calculation')
    for words in commands:
        if not words:continue
        executable=Path(words[0]).name
        for name,label in [('hhblits','Conservation — HHblits search'),('julia','ExProSE conformation generation'),
                           ('mkdssp','DSSP secondary structure'),('msms','MSMS solvent-excluded surface'),
                           ('freesasa','Accessible surface calculation')]:
            if executable==name:stages.append(label)
        if executable=='java':
            if any('ProtDCal' in word or 'WclqFinish' in word for word in words[1:]):descriptors=True
            elif any('prank' in word.lower() for word in words[1:]):stages.append('P2Rank pocket prediction')
        if executable.startswith('python') and words[1:4]==['-I','-S','-B'] and len(words)>4 and Path(words[4]).name=='wclq.py':
            descriptors=True
    if descriptors:stages.append('ProtDCal — Descriptor calculation')
    return '\n'.join(dict.fromkeys(stages)) or 'Scientific workflow'


def upload_failure(directory):
    try:fd=os.open(directory/'upload-inspection.json',os.O_RDONLY|os.O_NOFOLLOW)
    except FileNotFoundError:return None
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>4096:return None
        data=stream.read(4097)
    if len(data)>4096:return None
    result=json.loads(data)
    if isinstance(result,dict) and result.get('ok') is False:
        if result.get('code') in ('SOURCE_INVALID','FRAME_SET_INVALID','IDENTITY_AMBIGUOUS','IDENTITY_UNREPRESENTABLE'):
            return 'The uploaded structure could not be read. Check the PDB/mmCIF atom records and complete model boundaries, then upload a corrected file.'
        return 'Structure validation could not complete. Please retry or contact the server administrator with the job ID.'
    return None


def preparation_failure(directory, diagnostic=False):
    """Translate known diagnostics to fixed public messages; never publish logs."""
    for attempt in ('attempt','reference-attempt'):
        suffixes=('worker.stderr','failed-artifacts/scientific/preparation.stderr') if diagnostic else ('failed-artifacts/scientific/preparation.stderr','worker.stderr')
        for suffix in suffixes:
            path=directory/'output'/attempt/suffix
            try:
                if not path.resolve(strict=True).is_relative_to(directory.resolve()):continue
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            except FileNotFoundError:continue
            with os.fdopen(fd,'rb') as stream:
                info=os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>1024**2:continue
                raw=stream.read(1024**2+1)
            if diagnostic:
                for line in reversed(raw.decode('utf-8',errors='replace').splitlines()):
                    if re.match(r'^(?:\w+\.)*\w*(?:Error|Exception): ',line):
                        detail=administration.safe_failure(line)
                        if detail==line[:300]:return detail
            messages={
                b'RuntimeError: Found an unrecognized bond between ': 'Structure preparation could not resolve the bonding. Check element annotations, connectivity and geometry, or contact support.',
                b'CHARGE_MAPPING_UNPROVEN:': 'Charge calculation could not be matched reliably to the structure residues. Please contact support with the Job ID.',
                b'PREPARATION_MAPPING_UNPROVEN:': 'Prepared residues could not be matched reliably to the input structure. Check chain and residue identifiers, or contact support.',
                b'WclqError: ambiguous alternate conformations': 'The structure contains unresolved alternate conformations. Select one conformation before uploading, or contact support.',
                b'WclqError: duplicate atom identity': 'The structure contains duplicate atom identities. Check alternate conformations and atom records, or contact support.',
                b'subprocess.TimeoutExpired:': 'A scientific stage reached its execution time limit. Please contact support with the Job ID.',
            }
            for signature,message in messages.items():
                if signature in raw:return message
    return None


def execute(row,attempt):
    failure=None
    publication=None
    try:
        directory=prepare(row,attempt)
        configure_identity(row['id'])
        unit='dreamm-job@'+row['id']+'.service'
        systemctl('start','--no-block',unit)
        assign_identity(row['id'],directory)
        deadline=time.monotonic()+TOTAL_SECONDS+60
        while not STOP.wait(5):
            available=memory_available()
            if time.monotonic()>deadline:
                raise RuntimeError('Worker execution deadline exceeded')
            status=systemctl('show',unit,'-p','ActiveState','-p','Result','-p','ExecMainStatus').stdout
            if 'ActiveState=failed' in status:
                if 'Result=oom-kill' in status:raise RuntimeError('Scientific job exceeded available shared RAM/swap; its process tree was stopped')
                raise RuntimeError(upload_failure(directory) or preparation_failure(directory) or 'Scientific worker failed; private stage logs and checkpoints retained')
            if 'ActiveState=inactive' in status:
                if 'ExecMainStatus=0' not in status or 'Result=success' not in status:
                    raise RuntimeError('Worker exited unsuccessfully')
                from publish import publish
                with PUBLICATION_LOCK:publication=publish(directory,WEB/'published',row['id'],attempt)
                break
            group=systemctl('show',unit,'-p','ControlGroup','--value').stdout.strip()
            if group:
                cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
                if POOL not in cgroup.parents:
                    raise RuntimeError('Unexpected worker cgroup')
                commands=[];process_names=[]
                try:
                    for pid in (cgroup/'cgroup.procs').read_text().split():
                        try:
                            commands.append([v.decode(errors='replace') for v in Path('/proc',pid,'cmdline').read_bytes().split(b'\0') if v])
                            process_names.append(Path('/proc',pid,'comm').read_text().strip())
                        except FileNotFoundError:pass
                except FileNotFoundError:
                    continue
                stage=stage_for_commands(commands,process_names)
                with connect() as db:
                    db.execute("UPDATE jobs SET stage=? WHERE id=? AND attempt=? AND state='running'",(stage,row['id'],attempt))
                counters={}
                for name in ('memory.current','memory.peak','memory.swap.current','memory.events','memory.pressure','cpu.stat','io.stat','pids.current'):
                    try:counters[name]=(cgroup/name).read_text().strip()
                    except FileNotFoundError:pass
                with (directory/'monitor.jsonl').open('a') as log:
                    log.write(json.dumps({'time':int(time.time()),'stage':stage,'host_available_bytes':available,
                                          'data_available_bytes':shutil.disk_usage(ROOT).free,'cgroup':counters})+'\n')
        if STOP.is_set():raise RuntimeError('Supervisor stopped during execution')
    except Exception as error:
        failure=str(error)[:300]
    finally:
        stop_unit(row['id'])
        if (JOBS/row['id']).is_dir():ownership(JOBS/row['id'],0,0)
        identity=Path('/run/systemd/system')/('dreamm-job@'+row['id']+'.service.d/identity.conf')
        if identity.exists():identity.unlink()
        try:identity.parent.rmdir()
        except OSError:pass  # A separate administrator-owned acceptance override may remain.
    with connect() as db:
        prior=db.execute('SELECT failure FROM jobs WHERE id=? AND attempt=?',(row['id'],attempt)).fetchone()
        if prior and prior['failure']:failure=prior['failure']
        finished=int(time.time())
        changed=db.execute("UPDATE jobs SET state=?,finished=?,publication=?,failure=? WHERE id=? AND attempt=? AND state='running'",
                   ('failed' if failure else 'succeeded',finished,publication,failure,row['id'],attempt)).rowcount
        if changed:administration.finish_attempt(db,row['id'],attempt,finished)


def scheduler():
    next_expiry=0
    active={}
    low=0
    storage_victim=None
    while not STOP.wait(5):
        try:
            active={job:t for job,t in active.items() if t.is_alive()}
            if time.monotonic()>=next_expiry:
                expire()
                next_expiry=time.monotonic()+3600
            admitted=None if (STATE/'scientific-admission.enabled').is_file() else qualification_jobs()
            p=pool_state()
            if p['disk_available']>=128*1024**2:storage_victim=None
            low=low+1 if p['host_available']<1024**3 else 0
            storage_critical=p['disk_available']<64*1024**2 and storage_victim is None
            if active and (p['host_available']<512*1024**2 or low>=2 or storage_critical):
                # Abort one selected offender; never make both jobs react to the
                # same host OOM counter. A victim's cgroup OOM is job-local.
                victim=max(active,key=lambda job:size(JOBS/job)) if storage_critical else max(active,key=job_memory)
                if storage_critical:storage_victim=victim
                with connect() as db:db.execute("UPDATE jobs SET failure=? WHERE id=? AND state='running'",('Stopped to protect host memory/storage reserve',victim))
                stop_unit(victim);low=0
            while admitted!={} and len(active)<MAX_JOBS:
                with connect() as db:row=queued_candidate(db,admitted)
                if not row or admission_details(row['id'],running=len(active))['code']!='ready':break
                attempt=claim(row)
                if not attempt:break
                thread=threading.Thread(target=execute,args=(row,attempt),name='job-'+row['id'])
                active[row['id']]=thread;thread.start()
        except Exception as error:
            print('Scheduler stopped safely:',type(error).__name__,flush=True)
            FAILED.set()
            STOP.set()
    for thread in active.values():thread.join(timeout=45)
    if any(t.is_alive() for t in active.values()):FAILED.set()


def job_memory(job):
    path=POOL/('dreamm-job@'+job+'.service')
    try:return int((path/'memory.current').read_text())+int((path/'memory.swap.current').read_text())
    except FileNotFoundError:return 0


def serve_connection(connection):
    try:
        raw=bytearray()
        while len(raw)<=262144 and not raw.endswith(b'\n'):
            chunk=connection.recv(min(4096,262145-len(raw)))
            if not chunk:
                return
            raw.extend(chunk)
        if not raw.endswith(b'\n') or len(raw)>262144:
            raise ValueError('request bound')
        reply=request(json.loads(raw))
    except (ValueError,OSError,KeyError,TypeError,RecursionError):
        reply={'error':'invalid_request'}
    try:
        connection.sendall(json.dumps({'schema':SCHEMA,**reply}).encode()+b'\n')
    except (BrokenPipeError,ConnectionResetError,socket.timeout):
        pass


def main():
    import signal
    os.umask(0o077)
    assert os.geteuid()==0 and os.path.ismount('/extra')
    lock=(STATE/'supervisor.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    initialize()
    if SOCKET.exists():SOCKET.unlink()
    server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    server.bind(str(SOCKET))
    os.chown(SOCKET,0,pwd.getpwnam('apache').pw_gid)
    os.chmod(SOCKET,0o660)
    server.listen(16)
    server.settimeout(1)
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,lambda *_:STOP.set())
    worker=threading.Thread(target=scheduler)
    worker.start()
    threading.Thread(target=administration.refresh_system,args=(STOP,),name='administration-cache',daemon=True).start()
    try:
        while not STOP.is_set():
            try:connection,_=server.accept()
            except socket.timeout:continue
            with connection:
                connection.settimeout(2)
                peer=struct.unpack('3i',connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]
                if peer not in (0,pwd.getpwnam('apache').pw_uid):continue
                serve_connection(connection)
    finally:
        STOP.set()
        server.close()
        worker.join(timeout=45)
        SOCKET.unlink(missing_ok=True)
    if worker.is_alive():raise RuntimeError('Worker cleanup incomplete')
    if FAILED.is_set():raise RuntimeError('Scheduler failure; supervised restart required')


if __name__=='__main__':
    main()
