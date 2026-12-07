"""Unprivileged, contained publication-only recovery of a completed M1/M2.

Use the existing job unit with a temporary operator-owned ExecStart override.
It verifies every scientific artifact and reruns no scientific calculation.
"""
import json,os
from pathlib import Path
import re,sys

def main(job):
    assert os.geteuid()!=0 and re.fullmatch(r'[a-f0-9]{32}',job)
    directory=Path('/extra/dreamm/jobs')/job
    request=json.loads((directory/'job.json').read_bytes())
    assert request['id']==job and request['spec']['mode'] in ('M1','M2')
    prefix=Path('/extra/deployment/runtime-v1.1')
    sys.path.insert(0,str(prefix/'dreamm-v1.1.pyz'))
    from dreamm.exports import verified_files
    manifest,_=verified_files(directory/'output/attempt',load=set())
    assert manifest['source_sha256']==request['sha256']
    assert json.loads((directory/'output/complete.json').read_bytes())['completed'] is True
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from publish import build
    candidates=directory/'candidates';candidates.mkdir(mode=0o700)
    build(directory,candidates,job,request['attempt'])

if __name__=='__main__':
    if sys.version_info[:2]!=(3,14):
        python='/extra/deployment/runtime-v1.1/runtime/tree/science/bin/python3.14'
        os.execv(python,[python,'-I','-S','-B',__file__,*sys.argv[1:]])
    main(sys.argv[1])
