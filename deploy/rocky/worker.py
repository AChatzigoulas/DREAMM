"""Fixed job-to-CLI adapter. Runs only within the installed job unit."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path('/extra/dreamm')
PREFIX=Path('/extra/deployment/runtime-v1.1')


def main(job):
    if not re.fullmatch(r'[0-9a-f]{32}',job) or not os.path.ismount('/extra'):
        raise ValueError('Invalid contained job')
    directory=ROOT/'jobs'/job
    request=json.loads((directory/'job.json').read_bytes())
    if request.get('schema')!='dreamm-staging-job/1' or request['id']!=job:
        raise ValueError('Job identity mismatch')
    source=directory/request['source']
    if source.name not in ('source.cif','source.pdb') or source.is_symlink():
        raise ValueError('Invalid source')
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=request['sha256']:
        raise ValueError('Source integrity failed')
    config=json.loads(Path('/opt/dreamm/config/scientific.json').read_bytes())
    # Give the unchanged CLI private space for its installation-bound database receipt.
    receipts=directory/'runtime-receipts'
    if not receipts.is_dir():
        raise ValueError('Private runtime receipts were not supplied by the coordinator')
    config['runtime_manifest']=str(receipts/'runtime.json')
    path=directory/'config.json'
    with path.open('x') as out:json.dump(config,out)
    os.chmod(path,0o600)
    spec=request['spec']
    command=[str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',config['application'],
             'run','--mode',spec['mode'],'-i',str(source),'--config',str(path),
             '--output',str(directory/'output'),'--processes','15','--timeout','28800',
             '--scratch-mib','8192']
    for stage,seconds in [('hhblits',14400),('protdcal',7200),('generation',14400),('essa',21600),('p2rank',3600)]:
        if stage in ('generation','essa','p2rank') and spec['mode'] in ('M1','M2'):
            continue
        command+=['--stage-timeout',stage+'='+str(seconds)]
    if spec.get('auth_chains'):
        command+=['-c',*spec['auth_chains']]
    if spec['mode']=='M5':
        command+=['--additional',str(spec['n_additional'])]
    if request.get('qualification_reference_sha256'):
        command+=['--reference-checkpoint',str(directory/'reference'),
                  '--reference-sha256',request['qualification_reference_sha256']]
    env={'PATH':'/usr/bin:/bin','HOME':str(directory),'LANG':'C.UTF-8',
         'TMPDIR':str(directory/'tmp'),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1',
         'JULIA_DEPOT_PATH':str(PREFIX/'generation/depot')}
    (directory/'tmp').mkdir(mode=0o700)
    if spec['mode'] in ('M2','M4'):
        with (directory/'upload-validation.log').open('xb') as log:
            subprocess.run([str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',
                            '/opt/dreamm/deploy/rocky/inspect_upload.py',str(directory)],
                           stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=env,check=True,timeout=120)
    with (directory/'stdout.log').open('xb') as out,(directory/'stderr.log').open('xb') as err:
        result=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=out,stderr=err,env=env,timeout=28800)
    if result.returncode:
        raise RuntimeError('Scientific CLI exited '+str(result.returncode))
    complete=json.loads((directory/'output/complete.json').read_bytes())
    if complete.get('completed') is not True:
        raise RuntimeError('Scientific completion is absent')
    if spec['mode'] in ('M1','M2'):
        with (directory/'reference-export.log').open('xb') as out:
            subprocess.run([str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',config['application'],
                            'export-reference','--attempt',str(directory/'output/attempt'),
                            '--output',str(directory/'output/reference')],stdin=subprocess.DEVNULL,
                           stdout=out,stderr=subprocess.STDOUT,env=env,check=True,timeout=300)
    candidates=directory/'candidates'
    candidates.mkdir(mode=0o700)
    with (directory/'publication.log').open('xb') as out:
        subprocess.run([str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',
                        '/opt/dreamm/deploy/rocky/publish.py',str(directory),str(candidates),job,request['attempt']],
                       stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,env=env,check=True,timeout=300)


if __name__=='__main__':
    main(sys.argv[1])
