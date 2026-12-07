"""Bounded acceptance probes, invoked only by temporary administrator test units."""
import json,os,socket,sys,time
from pathlib import Path

job,kind=sys.argv[1:3];root=Path('/extra/dreamm/jobs')/job
deadline=time.monotonic()+120
while True:
    try:
        if root.stat().st_uid==os.geteuid():break
    except PermissionError:pass
    assert time.monotonic()<deadline;time.sleep(.1)
assert os.geteuid()!=0
if kind=='hold':
    denied={}
    for label,path in [('root_write',Path('/etc/dreamm-test-write')),('queue',Path('/extra/dreamm/queue/queue.sqlite'))]:
        try:path.write_bytes(b'fail') if label=='root_write' else path.read_bytes()
        except OSError:denied[label]=True
        else:raise AssertionError(label+' isolation failed')
    try:socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    except OSError:denied['network']=True
    else:raise AssertionError('Network family available')
    (root/'probe-ready.json').write_text(json.dumps({'uid':os.geteuid(),'pid':os.getpid(),'denied':denied}))
    while not (root/'probe-release').exists():
        peer=root/'probe-peer.json'
        if peer.exists() and not (root/'probe-isolation.json').exists():
            data=json.loads(peer.read_bytes());blocked={}
            for label,path in [('peer_job',Path('/extra/dreamm/jobs')/data['job']/'job.json'),
                               ('peer_proc',Path('/proc')/str(data['pid'])/'root/etc/passwd')]:
                try:path.read_bytes()
                except OSError:blocked[label]=True
                else:raise AssertionError('Cross-job '+label+' accessible')
            try:os.kill(data['pid'],0)
            except (PermissionError,ProcessLookupError):blocked['peer_signal']=True
            else:raise AssertionError('Peer process signal permission available')
            (root/'probe-isolation.json').write_text(json.dumps(blocked))
        assert time.monotonic()<deadline;time.sleep(.1)
elif kind in ('swap','oom'):
    size=(96 if kind=='swap' else 192)*1024**2
    data=bytearray(size)
    for i in range(0,size,4096):data[i]=1
    (root/'probe-allocated.json').write_text(json.dumps({'uid':os.geteuid(),'bytes':size}))
    while not (root/'probe-release').exists():
        assert time.monotonic()<deadline;time.sleep(.2)
else:raise ValueError('Unknown acceptance probe')
