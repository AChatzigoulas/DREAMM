"""Resume only inference on an administrator-authorized, verified feature checkpoint."""
import argparse,hashlib,json,os
from pathlib import Path
import sys,time


def main(directory):
    assert os.geteuid()!=0
    request=json.loads((directory/'job.json').read_bytes());plan=request['resume_inference']
    assert request['spec']['mode'] in ('M1','M2')
    config=json.loads((directory/'config.json').read_bytes())
    sys.path.insert(0,config['application'])
    from dreamm.modern_runtime import enable_imports
    enable_imports(Path(sys.executable).absolute().parents[2])
    from dreamm_m1.identity import canonical,digest,require
    from dreamm_m1.local_budget import local_budget,UNLIMITED
    from dreamm.cli import write_private,sync_directory
    from dreamm.modern_inference import verify_checkpoint,infer_checkpoint
    from dreamm.trusted import validate_results
    from dreamm.exports import export
    output=directory/'output';attempt=output/'attempt';work=attempt/'failed-artifacts'
    scientific=work/'scientific';checkpoint=scientific/'extraction/checkpoint.json'
    old_run=(attempt/'run.json').read_bytes()
    require(digest(old_run)==plan['prior_run_sha256'] and digest(checkpoint.read_bytes())==plan['checkpoint_sha256'],
            'CHECKPOINT_INVALID','recovery authorization changed')
    prior=json.loads(old_run)
    require(prior['source_sha256']==request['sha256'] and prior['runtime_sha256']==config['runtime_sha256'],
            'CHECKPOINT_INVALID','recovery scientific identity differs')
    history=directory/'recovery-history'/plan['prior_job_attempt']
    with local_budget(UNLIMITED,UNLIMITED,UNLIMITED):
        # Full feature reconstruction, schema and input correspondence are verified
        # by the original inference checkpoint verifier before loading the model.
        _,source=verify_checkpoint(scientific/'extraction',plan['checkpoint_sha256'])
        require(source==request['sha256'],'CHECKPOINT_INVALID','source mismatch')
        upstream={str(p.relative_to(scientific)):hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in scientific.rglob('*') if p.is_file() and 'prediction' not in p.parts
                  and not p.name.startswith('inference')}
        if (scientific/'prediction').exists():os.rename(scientific/'prediction',history/'partial-prediction')
        for name in ('inference.stderr','inference.stdout','inference-request.json'):
            if (scientific/name).exists():os.rename(scientific/name,history/name)
        inference=json.loads((history/'inference-request.json').read_bytes())
        require(inference['sha256']==plan['checkpoint_sha256'],'CHECKPOINT_INVALID','inference input differs')
        inference.update(checkpoint=str(scientific/'extraction'),output=str(scientific/'prediction'))
        write_private(scientific/'inference-request.json',canonical(inference))
        start=time.monotonic();infer_checkpoint(argparse.Namespace(**inference))
        require(all(hashlib.sha256((scientific/name).read_bytes()).hexdigest()==sha for name,sha in upstream.items()),
                'CHECKPOINT_INVALID','an upstream stage changed during continuation')
        provenance={'schema':'dreamm-inference-recovery/1','source_sha256':source,
          'feature_checkpoint_sha256':plan['checkpoint_sha256'],'prior_job_attempt':plan['prior_job_attempt'],
          'current_job_attempt':request['attempt'],'prior_run_sha256':plan['prior_run_sha256'],
          'application_sha256':hashlib.sha256(Path(config['application']).read_bytes()).hexdigest(),
          'reexecuted_stages':['inference'],'upstream_files_verified':len(upstream)}
        write_private(scientific/'recovery.json',canonical(provenance))
        current={**prior,'attempt':request['attempt'],'application_sha256':provenance['application_sha256'],
                 'resumed_feature_checkpoint':True,'scratch':UNLIMITED,'artifact_bytes':UNLIMITED}
        os.rename(attempt/'run.json',history/'run.json');write_private(attempt/'run.json',canonical(current))
        summary,inventory=validate_results(work,current)
        write_private(attempt/'artifacts.json',canonical(inventory));os.rename(work,attempt/'results')
        supervision={'resumed':True,'wall_seconds':time.monotonic()-start,'stages_executed':['inference'],
                     'completed_upstream_stages_reused':True}
        write_private(attempt/'.complete.pending',canonical({'summary':summary,'supervision':supervision,
                     'artifact_manifest_sha256':digest(canonical(inventory))}))
        os.rename(attempt/'.complete.pending',attempt/'complete.json');sync_directory(attempt)
        result=export(argparse.Namespace(attempt=attempt,output=output/'exports'))
        write_private(output/'.complete.pending',canonical({'completed':True,'prediction':summary,'exports':result,
                     'recovery':provenance}))
        os.rename(output/'.complete.pending',output/'complete.json');sync_directory(output)
    print(json.dumps({'recovered':True,'residues':summary['residues'],'eligible':summary['eligible_residues'],
                      'membrane_calls':summary['membrane_calls'],'upstream_recomputed':False}))

if __name__=='__main__':main(Path(sys.argv[1]))
