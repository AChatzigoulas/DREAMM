"""Fixed job-to-CLI adapter. Runs only within the installed job unit."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT=Path('/extra/dreamm')
PREFIX=Path('/extra/deployment/runtime-v1.1')


def main(job):
    if not re.fullmatch(r'[0-9a-f]{32}',job) or not os.path.ismount('/extra'):
        raise ValueError('Invalid contained job')
    directory=ROOT/'jobs'/job
    # systemd assigns a distinct DynamicUser first. The coordinator transfers
    # only this job tree to that UID and unlocks its root directory last.
    ready=time.monotonic()+30
    while True:
        try:
            if directory.stat().st_uid==os.geteuid():break
        except PermissionError:pass
        if time.monotonic()>ready:raise RuntimeError('Private job ownership handoff timed out')
        time.sleep(.1)
    request=json.loads((directory/'job.json').read_bytes())
    if request.get('schema')!='dreamm-staging-job/1' or request['id']!=job:
        raise ValueError('Job identity mismatch')
    source=directory/request['source']
    if source.name not in ('source.cif','source.pdb') or source.is_symlink():
        raise ValueError('Invalid source')
    spec=request['spec']
    if spec['mode'] in ('M2','M4') and not 0<source.stat().st_size<=100000000:
        raise ValueError('Uploaded source exceeds the 100 MB limit')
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
    if spec['mode'] in ('M2','M4') and not 0<len(raw)<=100000000:
        raise ValueError('Uploaded source exceeds the 100 MB limit')
    command=[str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',config['application'],
             'run','--mode',spec['mode'],'-i',str(source),'--config',str(path),
             '--output',str(directory/'output'),'--processes','15','--timeout','86400']
    for stage in ('preparation','dssp','freesasa','msms','hhblits','dynamics','protdcal','inference','generation','essa','p2rank'):
        if stage in ('generation','essa','p2rank') and spec['mode'] in ('M1','M2'):
            continue
        command+=['--stage-timeout',stage+'=86400']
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
    (directory/'tmp').mkdir(mode=0o700,exist_ok=True)
    deadline=time.monotonic()+86400
    def remaining():return max(1,int(deadline-time.monotonic()))
    if request.get('resume_ensemble'):
        # Root-authorized continuation only. The CLI revalidates every saved
        # reference/generation file before scientific use; no labels or frames
        # are synthesized, and the previous attempt remains intact.
        plan=request['resume_ensemble']
        if spec['mode']!='M5' or plan.get('kind')!='ensemble' or not re.fullmatch(r'[0-9a-f]{32}',plan['prior_job_attempt']):
            raise ValueError('Invalid ensemble recovery authorization')
        history=directory/'recovery-history'/plan['prior_job_attempt']/'output'
        generation=directory/'generation-checkpoint'
        with (directory/'generation-export.log').open('xb') as log:
            subprocess.run([str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',config['application'],
                            'export-generation','--attempt',str(history/'attempt'),'--output',str(generation)],
                           stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=env,check=True,timeout=remaining())
        if hashlib.sha256((generation/'generation-checkpoint.json').read_bytes()).hexdigest()!=plan['generation_result_sha256']:
            raise ValueError('Exported generation differs from the authorized checkpoint')
        command+=['--reference-checkpoint',str(history/'reference'),'--reference-sha256',plan['reference_sha256'],
                  '--generation-checkpoint',str(generation),
                  '--generation-checkpoint-sha256',hashlib.sha256((generation/'checkpoint.json').read_bytes()).hexdigest()]
    if spec['mode'] in ('M2','M4'):
        with (directory/'upload-validation.log').open('xb') as log:
            subprocess.run([str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',
                            '/opt/dreamm/deploy/rocky/inspect_upload.py',str(directory)],
                           stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=env,check=True,timeout=120)
    with (directory/'stdout.log').open('xb') as out,(directory/'stderr.log').open('xb') as err:
        if request.get('resume_inference'):
            command=[str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',
                     '/opt/dreamm/deploy/rocky/recover_inference.py',str(directory)]
        result=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=out,stderr=err,env=env,timeout=remaining())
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
                           stdout=out,stderr=subprocess.STDOUT,env=env,check=True,timeout=remaining())
    candidates=directory/'candidates'
    candidates.mkdir(mode=0o700)
    with (directory/'publication.log').open('xb') as out:
        subprocess.run([str(PREFIX/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',
                        '/opt/dreamm/deploy/rocky/publish.py',str(directory),str(candidates),job,request['attempt']],
                       stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,env=env,check=True,timeout=remaining())


if __name__=='__main__':
    main(sys.argv[1])
