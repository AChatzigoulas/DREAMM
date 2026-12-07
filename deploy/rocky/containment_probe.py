"""Functional staging probe only; consumes no scientific input or benchmark."""
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time

job=sys.argv[1]
directory=Path('/extra/dreamm/jobs')/job
assert os.geteuid()!=0
assert 'NoNewPrivs:\t1' in Path('/proc/self/status').read_text()
assert int(next(l.split()[1] for l in Path('/proc/self/status').read_text().splitlines() if l.startswith('CapEff:')),16)==0
try:
    Path('/etc/dreamm-write-probe').write_text('must fail')
except OSError:
    pass
else:
    raise AssertionError('Root filesystem was writable')
try:
    (Path('/extra/dreamm/queue')/'queue.sqlite').read_bytes()
except OSError:
    pass
else:
    raise AssertionError('Private queue was accessible')
try:
    socket.socket(socket.AF_INET,socket.SOCK_STREAM)
except OSError:
    pass
else:
    raise AssertionError('Internet address family was available')
child=subprocess.Popen([sys.executable,'-I','-B','-c','import time; time.sleep(600)'])
record={'uid':os.geteuid(),'pid':os.getpid(),'child':child.pid,'root_write_denied':True,
        'queue_read_denied':True,'network_family_denied':True,'no_new_privileges':True,
        'capabilities_empty':True,'file_limit':resource.getrlimit(resource.RLIMIT_FSIZE)}
(directory/'containment.json').write_text(json.dumps(record))
while True:
    time.sleep(5)
