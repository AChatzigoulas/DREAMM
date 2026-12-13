"""Bounded read-only administration and anonymous rollups in the queue SQLite DB."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

STATES = ('queued', 'running', 'succeeded', 'failed', 'cancelled')
SYSTEM = {}
SYSTEM_LOCK = threading.Lock()
PACKAGE_STATUS = Path('/extra/dreamm/queue/maintenance.json')


def initialize(db, jobs_root=None):
    db.executescript('''
CREATE TABLE IF NOT EXISTS usage_rollup (
 day TEXT NOT NULL, mode TEXT NOT NULL, format TEXT NOT NULL, submission TEXT NOT NULL,
 state TEXT NOT NULL, category TEXT NOT NULL, execution INTEGER NOT NULL, waiting INTEGER NOT NULL,
 n INTEGER NOT NULL, PRIMARY KEY(day,mode,format,submission,state,category,execution,waiting));
CREATE TABLE IF NOT EXISTS usage_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS job_attempts (
 job TEXT NOT NULL, attempt TEXT NOT NULL, started INTEGER, finished INTEGER,
 is_initial INTEGER NOT NULL, PRIMARY KEY(job,attempt));
''')
    earliest = db.execute('SELECT min(created) FROM jobs').fetchone()[0]
    db.execute("INSERT OR IGNORE INTO usage_metadata VALUES ('reporting_started',?)", (str(int(time.time())),))
    db.execute("INSERT OR IGNORE INTO usage_metadata VALUES ('oldest_retained_submission',?)", (str(earliest or int(time.time())),))
    for row in db.execute('SELECT id,attempt,started,finished FROM jobs WHERE started IS NOT NULL').fetchall():
        if db.execute('SELECT 1 FROM job_attempts WHERE job=? LIMIT 1',(row['id'],)).fetchone():continue
        recovered=jobs_root is not None and (jobs_root/row['id']/'recovery-history').is_dir()
        if recovered:
            db.execute('INSERT INTO job_attempts VALUES (?,?,NULL,NULL,1)',(row['id'],'unrecorded-prior'))
        db.execute('INSERT INTO job_attempts VALUES (?,?,?,?,?)',
                   (row['id'],row['attempt'] or 'retained',row['started'],row['finished'],int(not recovered)))


def start_attempt(db, job, attempt, started):
    first=not db.execute('SELECT 1 FROM job_attempts WHERE job=? LIMIT 1',(job,)).fetchone()
    db.execute('INSERT INTO job_attempts VALUES (?,?,?,NULL,?)',(job,attempt,started,int(first)))


def finish_attempt(db, job, attempt, finished):
    db.execute('UPDATE job_attempts SET finished=? WHERE job=? AND attempt=?',(finished,job,attempt))


def timing(db, row, live=False):
    attempts=db.execute('SELECT * FROM job_attempts WHERE job=?',(row['id'],)).fetchall()
    if not attempts:
        # Unstarted jobs and retained test/import rows without an attempt record.
        attempts=[{'attempt':row['attempt'],'started':row['started'],'finished':row['finished'],'is_initial':1}]
    initial=next((a['started'] for a in attempts if a['is_initial']),None)
    known=0;complete=True
    for attempt in attempts:
        start,end=attempt['started'],attempt['finished']
        if live and end is None and row['state']=='running' and attempt['attempt']==row['attempt']:end=int(time.time())
        if start is None or end is None or end<start:complete=False
        else:known+=end-start
    return {'queue_seconds':initial-row['created'] if initial is not None and initial>=row['created'] else None,
            'execution_seconds':known if complete else None,'known_execution_seconds':known,
            'attempts':sum(a['started'] is not None and a['attempt']!='unrecorded-prior' for a in attempts),
            'attempts_complete':all(a['attempt']!='unrecorded-prior' for a in attempts)}


def safe_failure(value):
    if not value:
        return None
    text = str(value)[:300]
    if '\n' in text or '\r' in text or 'Traceback' in text or re.search(r'(?:^|[\s\x22\x27(])/(?:\S+)|[A-Za-z]:[\\/]', text):
        return 'Scientific execution failed; diagnostic details are retained in the private job logs.'
    return text


def category(value):
    text = (value or '').lower()
    for label, terms in (
        ('mapping', ('mapping', 'matched reliably', 'matched to')),
        ('timeout', ('time limit', 'timeout', 'deadline')),
        ('resources', ('memory', 'storage', 'ram', 'swap', 'oom')),
        ('interrupted', ('restart', 'interrupted', 'supervisor stopped')),
        ('input/preparation', ('structure', 'input', 'bond', 'conformation', 'atom', 'residue')),
    ):
        if any(term in text for term in terms):
            return label
    return 'scientific/other'


def fact(row, timings=None):
    spec = json.loads(row['spec'])
    uploaded = spec['mode'] in ('M2', 'M4')
    start, finish = row['started'], row['finished']
    execution=timings['execution_seconds'] if timings is not None else max(0,finish-start) if start is not None and finish is not None else None
    if row['state'] in ('queued','running'):execution=None
    waiting=timings['queue_seconds'] if timings is not None else max(0,start-row['created']) if start is not None else None
    return (datetime.fromtimestamp(row['created'], timezone.utc).date().isoformat(), spec['mode'],
            spec.get('source_format', 'pdb') if uploaded else 'mmcif (PDB acquisition)',
            'upload' if uploaded else 'PDB accession', row['state'],
            category(row['failure']) if row['state'] == 'failed' else '',
            execution if execution is not None else -1, waiting if waiting is not None else -1)


def archive(db, row):
    """Called in the same transaction as expiry DELETE: never retain job identity."""
    assert row['state'] in ('succeeded', 'failed', 'cancelled')
    db.execute('''INSERT INTO usage_rollup VALUES (?,?,?,?,?,?,?,?,1)
 ON CONFLICT(day,mode,format,submission,state,category,execution,waiting)
 DO UPDATE SET n=n+1''', fact(row,timing(db,row)))


def period(options, today=None):
    today = today or datetime.now(timezone.utc).date()
    selected = options.get('period', 'month')
    starts = {'day': today, 'week': today-timedelta(days=today.weekday()),
              'month': today.replace(day=1), 'year': today.replace(month=1, day=1), 'all': date(1970, 1, 1)}
    if selected == 'custom':
        start, end = date.fromisoformat(options.get('start', '')), date.fromisoformat(options.get('end', ''))
    elif selected in starts:
        start, end = starts[selected], today
    else:
        raise ValueError('invalid reporting period')
    if start > end or start < date(1970, 1, 1) or end > today:
        raise ValueError('invalid date range')
    return start.isoformat(), end.isoformat()


def weighted(hist):
    count = sum(hist.values())
    if not count:
        return {'count': 0, 'mean': None, 'median': None}
    positions = ((count-1)//2, count//2)
    found = []; seen = 0
    for seconds, n in sorted(hist.items()):
        found.extend(seconds for pos in positions if seen <= pos < seen+n)
        seen += n
    return {'count': count, 'mean': sum(s*n for s,n in hist.items())/count, 'median': sum(found)/2}


def jobs(db, options, diagnostic=None):
    if set(options)-{'period','start','end','state','order','page'}:
        raise ValueError('invalid report fields')
    start, end = period(options)
    state, order, page = options.get('state', ''), options.get('order', 'desc'), options.get('page', 1)
    if state not in ('', *STATES) or order not in ('asc','desc') or type(page) is not int or not 1<=page<=100000:
        raise ValueError('invalid history filter')
    counts = Counter({s:0 for s in STATES}); modes=Counter(); formats=Counter(); submissions=Counter(); errors=Counter()
    execution=Counter(); waiting=Counter(); daily=Counter(); monthly=Counter()
    def add(values, n):
        day, mode, fmt, kind, status, error, duration, queue = values
        if not start<=day<=end:return
        counts[status]+=n; modes[mode]+=n; formats[fmt]+=n; submissions[kind]+=n; daily[day]+=n; monthly[day[:7]]+=n
        if status=='failed':errors[error]+=n
        if duration>=0:execution[duration]+=n
        if queue>=0:waiting[queue]+=n
    for row in db.execute('SELECT * FROM usage_rollup WHERE day>=? AND day<=?', (start,end)):
        add(tuple(row[k] for k in ('day','mode','format','submission','state','category','execution','waiting')), row['n'])
    begin=int(datetime.fromisoformat(start).replace(tzinfo=timezone.utc).timestamp())
    until=int((datetime.fromisoformat(end)+timedelta(days=1)).replace(tzinfo=timezone.utc).timestamp())
    for row in db.execute('SELECT id,attempt,spec,state,created,started,finished,failure FROM jobs WHERE created>=? AND created<?',(begin,until)):
        add(fact(row,timing(db,row)),1)
    where='created>=? AND created<?'; args=[begin,until]
    if state:where+=' AND state=?';args.append(state)
    total=db.execute('SELECT count(*) FROM jobs WHERE '+where,args).fetchone()[0]
    history=[]
    for row in db.execute('SELECT * FROM jobs WHERE '+where+' ORDER BY created '+order+',id '+order+' LIMIT 50 OFFSET ?',[*args,(page-1)*50]):
        spec=json.loads(row['spec']);failure=row['failure']
        if row['state']=='failed' and diagnostic:failure=diagnostic(row['id']) or failure
        history.append({'id':row['id'],'mode':spec['mode'],'label':spec.get('structure_id') or spec.get('original_filename') or 'Uploaded structure',
                        'state':row['state'],'created':row['created'],'started':row['started'],'finished':row['finished'],
                        **timing(db,row,live=True),
                        'failure':safe_failure(failure) if row['state']=='failed' else None})
    decided=counts['succeeded']+counts['failed']
    return {'start':start,'end':end,'counts':dict(counts),'total':sum(counts.values()),
            'success_rate':counts['succeeded']/decided if decided else None,
            'modes':dict(sorted(modes.items())),'formats':dict(formats),'submission_types':dict(submissions),'failures':dict(errors),
            'execution':weighted(execution),'waiting':weighted(waiting),
            'daily':dict(sorted(daily.items())[-90:]),'monthly':dict(sorted(monthly.items())[-60:]),
            'history':history,'history_total':total,'page':page,
            'coverage':dict(db.execute('SELECT key,value FROM usage_metadata')),
            'unique_submitters':None,'ip_analytics_enabled':False}


def command(args, accepted=(0,), timeout=20):
    try:
        result=subprocess.run(args,capture_output=True,text=True,timeout=timeout,env={**os.environ,'LC_ALL':'C'})
        return result.stdout.strip() if result.returncode in accepted and len(result.stdout)<=2*1024**2 else None
    except (OSError,subprocess.TimeoutExpired):return None


def collect_packages():
    """Run after the existing automatic download service; never install or refresh."""
    packages=command(['dnf','-C','-q','check-update'],accepted=(0,100),timeout=30)
    pending=sorted(set(re.findall(r'^([\w+.:~-]+\.(?:x86_64|noarch|i686))\s+\S+\s+\S+\s*$',packages or '',re.M))) if packages is not None else None
    security=command(['dnf','-C','-q','updateinfo','list','--updates','--security'],timeout=30)
    advisories={}
    for ident,severity in re.findall(r'^(\S+)\s+(Critical|Important|Moderate|Low|Unknown)/Sec\.',security or '',re.M):advisories[ident]=severity
    security_counts=dict(Counter(advisories.values())) if security is not None else None
    history=command(['dnf','-C','-q','history','info','last'])
    last_update=None
    if history and re.search(r'Return-Code\s*:\s*Success',history):
        match=re.search(r'^End time\s*:\s*(.+?)(?:\s*\(.*)?$',history,re.M)
        if match:last_update=match[1].strip()
    reboot=command(['dnf','-C','-q','needs-restarting','-r'],accepted=(0,1))
    reboot_required=None if reboot is None else True if 'Reboot is required' in reboot else False if 'Reboot should not be necessary' in reboot else None
    cache=Path('/var/cache/dnf/last_makecache')
    cache_time=int(cache.stat().st_mtime) if cache.exists() else None
    checked=int(time.time())
    return {'package_snapshot_at':checked,'last_update_check':checked if pending is not None and security is not None else None,
            'pending_packages':len(pending) if pending is not None else None,'security_advisories':security_counts,
            'last_metadata_check':cache_time,'last_package_update':last_update,'reboot_required':reboot_required,
            'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip()}


def package_snapshot():
    try:
        with PACKAGE_STATUS.open() as stream:packages=json.loads(stream.read(32768))
        if not isinstance(packages,dict):return {}
        # A previous boot's reboot recommendation is not a current observation.
        if packages.get('boot_id')!=Path('/proc/sys/kernel/random/boot_id').read_text().strip():packages['reboot_required']=None
        return packages
    except (OSError,ValueError):return {}


def collect_system():
    """Fixed read-only system commands plus the existing update service's package snapshot."""
    versions={}
    release=dict(line.split('=',1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    versions['Rocky Linux']=release.get('PRETTY_NAME','Unknown').strip('"')
    versions['Kernel']=os.uname().release
    for name,args in [('PHP',['php','-r','echo PHP_VERSION;']),('Apache',['httpd','-v']),('OpenSSL',['openssl','version'])]:
        value=command(args);versions[name]=value.splitlines()[0] if value else 'Unavailable'
    units=('httpd.service','php-fpm.service','dreamm-coordinator.service','sshd.service','firewalld.service',
           'dnf-automatic-download.timer','dnf-automatic-download.service','dreamm-cert-renew.timer')
    raw=command(['systemctl','show',*units,'-p','Id','-p','ActiveState','-p','UnitFileState','-p','LastTriggerUSec','-p','NextElapseUSecRealtime','-p','Result','-p','ExecMainExitTimestamp'])
    services={}
    for block in (raw or '').split('\n\n'):
        fields=dict(line.split('=',1) for line in block.splitlines() if '=' in line)
        if fields.get('Id') in units:services[fields.pop('Id')]=fields
    packages=package_snapshot()
    certificates={}
    for name,folder in [('dreamm.ni4os.eu','dreamm.ni4os.eu'),('83.212.81.125','dreamm-staging-ip')]:
        result=command(['openssl','x509','-in','/etc/letsencrypt/live/'+folder+'/cert.pem','-noout','-enddate'])
        certificates[name]=result.removeprefix('notAfter=') if result else 'Unavailable'
    return {**packages,'checked_at':int(time.time()),'versions':versions,'services':services,
            'SELinux':command(['getenforce']) or 'Unavailable','certificates':certificates}


def refresh_system(stop):
    while not stop.is_set():
        try:
            result=collect_system()
            with SYSTEM_LOCK:SYSTEM.clear();SYSTEM.update(result)
        except Exception:
            # An optional dashboard cannot stop or reschedule scientific work.
            pass
        stop.wait(900)


def system():
    with SYSTEM_LOCK:result=dict(SYSTEM)
    result.update(package_snapshot())  # New transaction snapshots are visible immediately, without DNF execution.
    mem={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key,value=line.split(':',1)
        if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'):mem[key]=int(value.split()[0])*1024
    result['memory']=mem
    result['disks']={}
    for path in ('/','/extra'):
        try:result['disks'][path]={**dict(zip(('total','used','free'),shutil.disk_usage(path))),'mounted':os.path.ismount(path)}
        except OSError:result['disks'][path]={'total':None,'used':None,'free':None,'mounted':False}
    return result


if __name__=='__main__':
    import sys
    import tempfile
    if sys.argv[1:]!=['--refresh-packages'] or os.geteuid()!=0:
        raise SystemExit('Administrative shell only: --refresh-packages')
    result=collect_packages()
    with tempfile.NamedTemporaryFile(mode='w',prefix='maintenance-',suffix='.pending',dir=PACKAGE_STATUS.parent,delete=False) as stream:
        pending=Path(stream.name)
        json.dump(result,stream);stream.flush();os.fsync(stream.fileno())
    try:os.replace(pending,PACKAGE_STATUS)
    finally:pending.unlink(missing_ok=True)
