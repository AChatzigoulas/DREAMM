"""Private PHP socket adapter and serial, systemd-contained scientific queue."""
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

ROOT = Path('/extra/dreamm')
WEB = ROOT/'web-data'
JOBS = ROOT/'jobs'
STATE = ROOT/'queue'
SOCKET = Path('/run/dreamm/coordinator.sock')
BASELINE = '8199ac3b9379b380150335ccfe6b0da30b8696c7'
MIN_FREE = 12*1024**3
JOB_BYTES = 8*1024**3
SCHEMA = 'dreamm-web-queue/1'
ID = re.compile(r'[a-f0-9]{32}')
TOKEN = re.compile(r'[a-f0-9]{64}')
STOP = threading.Event()
FAILED = threading.Event()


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
    # A coordinator restart stops bound job units. Never automatically duplicate
    # a previously claimed scientific attempt.
    with connect() as db:
        for row in db.execute("SELECT id FROM jobs WHERE state='running'").fetchall():
            stop_unit(row['id'])
            db.execute("UPDATE jobs SET state='failed',finished=?,failure=? WHERE id=?",
                       (int(time.time()),'Execution interrupted by supervisor restart; retained checkpoints require an explicit retry.',row['id']))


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
    if spec['mode']=='M5':
        allowed.add('n_additional')
    if set(spec)!=allowed:
        raise ValueError('invalid input fields')
    if upload:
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
    access=token_hash(body.get('capability'))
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
                return {'error':'conflict'} if old['spec']!=spec else {'id':old['id']}
            if db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]>=100:
                return {'error':'queue_full'}
            job=secrets.token_hex(16)
            db.execute('INSERT INTO jobs(id,capability,request,spec,state,created) VALUES(?,?,?,?,?,?)',
                       (job,access,key,spec,'queued',int(time.time())))
            return {'id':job}
    if operation!='status' or set(body)!={'schema','operation','id','capability'}:
        raise ValueError('unsupported request')
    if not isinstance(body['id'],str) or not ID.fullmatch(body['id']):
        return {'error':'not_found'}
    with connect() as db:
        row=db.execute('SELECT * FROM jobs WHERE id=?',(body['id'],)).fetchone()
        if not row or not hmac.compare_digest(row['capability'],access):
            return {'error':'not_found'}
        spec=json.loads(row['spec'])
        position=db.execute("SELECT count(*) FROM jobs WHERE state='queued' AND rowid<=(SELECT rowid FROM jobs WHERE id=?)",
                            (row['id'],)).fetchone()[0] if row['state']=='queued' else None
        running=db.execute("SELECT 1 FROM jobs WHERE state='running' LIMIT 1").fetchone() is not None
    admission=admission_details(row['id'],running=running) if row['state']=='queued' else None
    if admission and admission['code']=='ready' and position>1:
        admission={'code':'queue_wait','message':'Queued — waiting for earlier submissions.'}
    return {'job':{'id':row['id'],'mode':spec['mode'],'structure_id':spec.get('structure_id'),
                   'state':row['state'],'created_at':row['created'],'started_at':row['started'],
                   'finished_at':row['finished'],'stage':row['stage'] if row['state']=='running' else admission['message'] if admission else None,
                   'admission':admission,
                   'queue_position':position,'publication':row['publication'],'warnings':[],
                   'failure':row['failure']}}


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


def admission_details(job,*,running=False):
    """The same gates drive scheduling and the authenticated status response."""
    def blocked(code,message):return {'code':code,'message':message}
    try:
        if not (STATE/'scientific-admission.enabled').is_file() and job not in qualification_jobs():
            return blocked('disabled','Scientific execution is disabled by the administrator; this job remains queued.')
        if not runtime_installed():
            return blocked('installation','Waiting for the scientific installation to complete.')
        if not os.path.ismount('/extra'):
            return blocked('storage_unmounted','Scientific storage is not mounted; execution is paused.')
        if running:
            return blocked('worker_busy','Queued — waiting for the active scientific job to finish.')
        available=memory_available();required=14*1024**3
        if available<required:
            return blocked('memory',f'Waiting for RAM: {available/1024**3:.2f} GiB available; {required/1024**3:.2f} GiB required for safe admission.')
        available=shutil.disk_usage(ROOT).free;required=MIN_FREE+JOB_BYTES
        if available<required:
            return blocked('storage',f'Waiting for storage: {available/1024**3:.2f} GiB free; {required/1024**3:.2f} GiB required for safe admission.')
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
    directory.mkdir(mode=0o700)
    user=pwd.getpwnam('dreamm-worker')
    if spec['mode'] in ('M2','M4'):
        name='source.cif' if spec.get('source_format','pdb')=='mmcif' else 'source.pdb'
        path=WEB/'uploads'/(spec['upload_id']+Path(name).suffix)
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as upload:
            info=os.fstat(upload.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or not 0<info.st_size<=10000000:
                raise ValueError('Upload admission failed')
            raw=upload.read(10000001)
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
    with source.open('xb') as out:out.write(raw)
    os.chmod(source,0o400)
    os.chown(source,user.pw_uid,user.pw_gid)
    payload={'schema':'dreamm-staging-job/1','id':row['id'],'attempt':attempt,'spec':spec,
             'source':name,'sha256':hashlib.sha256(raw).hexdigest()}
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
            target.write_bytes(raw_file);target.chmod(0o600);os.chown(target,user.pw_uid,user.pw_gid)
        (destination/'checkpoint.json').write_bytes(meta);(destination/'checkpoint.json').chmod(0o600)
        os.chown(destination/'checkpoint.json',user.pw_uid,user.pw_gid)
        for parent,folders,_ in os.walk(destination):os.chown(parent,user.pw_uid,user.pw_gid)
        payload['qualification_reference_sha256']=hashlib.sha256(meta).hexdigest()
    atomic(directory/'job.json',payload)
    os.chmod(directory/'job.json',0o400)
    os.chown(directory/'job.json',user.pw_uid,user.pw_gid)
    receipts=directory/'runtime-receipts'
    receipts.mkdir(mode=0o700)
    for name in ('runtime.json','installation.json','database-verification.json'):
        destination=receipts/name
        shutil.copyfile(Path('/extra/deployment/runtime-v1.1/runtime')/name,destination)
        destination.chmod(0o600)
        os.chown(destination,user.pw_uid,user.pw_gid)
    os.chown(receipts,user.pw_uid,user.pw_gid)
    os.chown(directory,user.pw_uid,user.pw_gid)
    return directory


def size(directory):
    total=0
    for root,dirs,files in os.walk(directory,followlinks=False):
        for name in files:
            item=Path(root)/name
            info=item.lstat()
            if not stat.S_ISLNK(info.st_mode):total+=info.st_size
    return total


def stage_for_commands(commands):
    for words in commands:
        if not words:continue
        executable=Path(words[0]).name
        for name,label in [('hhblits','Conservation — HHblits search'),('julia','ExProSE conformation generation'),
                           ('mkdssp','DSSP secondary structure'),('msms','MSMS solvent-excluded surface'),
                           ('freesasa','Accessible surface calculation')]:
            if executable==name:return label
        if executable=='java':
            if any('ProtDCal' in word or 'WclqFinish' in word for word in words[1:]):return 'ProtDCal descriptors'
            if any('prank' in word.lower() for word in words[1:]):return 'P2Rank pocket prediction'
    return 'Scientific workflow'


def upload_failure(directory):
    try:fd=os.open(directory/'upload-inspection.json',os.O_RDONLY|os.O_NOFOLLOW)
    except FileNotFoundError:return None
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>4096:return None
        data=stream.read(4097)
    if len(data)>4096:return None
    result=json.loads(data)
    if isinstance(result,dict) and result.get('ok') is False and isinstance(result.get('detail'),str):
        return 'Uploaded structure rejected: '+''.join(c for c in result['detail'] if c.isprintable())[:200]
    return None


def execute(row):
    attempt=secrets.token_hex(16)
    with connect() as db:
        changed=db.execute("UPDATE jobs SET state='running',started=?,attempt=? WHERE id=? AND state='queued'",
                           (int(time.time()),attempt,row['id'])).rowcount
    if changed!=1:return
    failure=None
    publication=None
    try:
        directory=prepare(row,attempt)
        unit='dreamm-job@'+row['id']+'.service'
        systemctl('start','--no-block',unit)
        low=0
        initial_oom=oom_events()
        deadline=time.monotonic()+28860
        while not STOP.wait(5):
            available=memory_available()
            low=low+1 if available<2*1024**3 else 0
            if available<1024**3 or low>=2 or oom_events()>initial_oom or shutil.disk_usage(ROOT).free<MIN_FREE or size(directory)>JOB_BYTES:
                raise RuntimeError('Worker stopped by host resource protection')
            if time.monotonic()>deadline:
                raise RuntimeError('Worker execution deadline exceeded')
            status=systemctl('show',unit,'-p','ActiveState','-p','Result','-p','ExecMainStatus').stdout
            if 'ActiveState=failed' in status:
                raise RuntimeError(upload_failure(directory) or 'Scientific worker failed; private stage logs and checkpoints retained')
            if 'ActiveState=inactive' in status:
                if 'ExecMainStatus=0' not in status or 'Result=success' not in status:
                    raise RuntimeError('Worker exited unsuccessfully')
                from publish import publish
                publication=publish(directory,WEB/'published',row['id'],attempt)
                break
            group=systemctl('show',unit,'-p','ControlGroup','--value').stdout.strip()
            if group:
                cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
                if Path('/sys/fs/cgroup/system.slice') not in cgroup.parents:
                    raise RuntimeError('Unexpected worker cgroup')
                commands=[]
                try:
                    for pid in (cgroup/'cgroup.procs').read_text().split():
                        try:commands.append([v.decode(errors='replace') for v in Path('/proc',pid,'cmdline').read_bytes().split(b'\0') if v])
                        except FileNotFoundError:pass
                except FileNotFoundError:
                    continue
                stage=stage_for_commands(commands)
                with connect() as db:
                    db.execute("UPDATE jobs SET stage=? WHERE id=? AND attempt=? AND state='running'",(stage,row['id'],attempt))
                counters={}
                for name in ('memory.current','memory.peak','memory.events','memory.pressure','cpu.stat','io.stat','pids.current'):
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
    with connect() as db:
        db.execute("UPDATE jobs SET state=?,finished=?,publication=?,failure=? WHERE id=? AND attempt=? AND state='running'",
                   ('failed' if failure else 'succeeded',int(time.time()),publication,failure,row['id'],attempt))


def scheduler():
    next_expiry=0
    while not STOP.wait(5):
        try:
            if time.monotonic()>=next_expiry:
                expire()
                next_expiry=time.monotonic()+3600
            admitted=None if (STATE/'scientific-admission.enabled').is_file() else qualification_jobs()
            if admitted=={}:
                continue
            with connect() as db:
                row=queued_candidate(db,admitted)
            if row and admission_details(row['id'])['code']=='ready':execute(row)
        except Exception as error:
            print('Scheduler stopped safely:',type(error).__name__,flush=True)
            FAILED.set()
            STOP.set()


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
