"""Reuse the installed lossless source readers inside the unprivileged job unit."""
import hashlib,json,os
from pathlib import Path
import sys


def inspect(directory):
    assert os.geteuid()!=0
    config=json.loads((directory/'config.json').read_bytes())
    request=json.loads((directory/'job.json').read_bytes());spec=request['spec']
    assert spec['mode'] in ('M2','M4')
    fmt=spec.get('source_format','pdb');assert fmt in ('pdb','mmcif')
    assert request['source']==('source.cif' if fmt=='mmcif' else 'source.pdb')
    raw=(directory/request['source']).read_bytes()
    assert 0<len(raw)<=10000000 and hashlib.sha256(raw).hexdigest()==spec['source_sha256']
    sys.path.insert(0,config['application'])
    from dreamm.modern_runtime import enable_imports
    from dreamm_m1.local_budget import local_budget
    runtime=Path(sys.executable).absolute().parents[2]
    enable_imports(runtime,stage='science')
    with local_budget(10000000,512*1024**2):
        if fmt=='mmcif':
            from dreamm.modern_source import read_source
            source=read_source(raw,expected_sha256=spec['source_sha256'],runtime_sha256=config['runtime_sha256'])
        else:
            from dreamm_m1.pdb_input import read_pdb_source
            source=read_pdb_source(raw,expected_sha256=spec['source_sha256'])
    count=len(source.model_ids)
    if not 1<=count<=20000:raise ValueError('The upload exceeds the configured 20,000-model limit.')
    if spec['source_model_count'] is not None and count!=spec['source_model_count']:
        raise ValueError('Upload model inventory differs from the submitted inventory.')
    return {'ok':True,'format':fmt,'source_sha256':source.sha256,'source_model_count':count,
            'model_ids':list(source.model_ids),'atom_count':len(source.atoms),'reference_model_index':0}


if __name__=='__main__':
    directory=Path(sys.argv[1])
    try:report=inspect(directory)
    except Exception as error:
        report={'ok':False,'code':str(getattr(error,'code','SOURCE_INVALID')),'detail':str(error)[:200] or type(error).__name__}
    (directory/'upload-inspection.json').write_text(json.dumps(report,separators=(',',':')))
    if not report['ok']:raise SystemExit(2)
