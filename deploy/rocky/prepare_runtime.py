"""Seal a completed documented Full installation for isolated staging workers.

Run once as administrator after install-full.complete. No scientific bytes,
database metadata, dependency hashes or installation receipts are changed.
"""
import hashlib,json,os
from pathlib import Path
import subprocess
import sys

PREFIX=Path('/extra/deployment/runtime-v1.1')

def main():
    assert os.geteuid()==0 and os.path.ismount('/extra')
    assert Path('/extra/deployment/install-full.complete').is_file()
    assert not Path('/extra/dreamm/queue/scientific-admission.enabled').exists()
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from system_libraries import qualify
    qualify()
    cfg=json.loads(Path('/extra/deployment/scientific.json').read_bytes())
    assert cfg['profile']=='full' and cfg['prefix']==str(PREFIX)
    assert cfg['database']=='/extra/uniclust30_2018_08'
    raw=Path(cfg['runtime_manifest']).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==cfg['runtime_sha256']
    manifest=json.loads(raw)
    assert manifest['versions']['CPython']=='3.14.10' and manifest['versions']['Java_major']=='21'
    for folder in ('runtime/tree','p2rank','exports-runtime','generation'):
        root=PREFIX/folder;assert root.is_dir() and not root.is_symlink()
        for directory,folders,files in os.walk(root,followlinks=False):
            path=Path(directory);os.chown(path,0,0);path.chmod(0o755)
            for name in folders+files:
                path=Path(directory)/name
                os.chown(path,0,0,follow_symlinks=False)
                if not path.is_symlink():path.chmod(0o755 if path.is_dir() or path.stat().st_mode&0o111 else 0o644)
    for path in (Path(cfg['application']),Path(cfg['database_manifest'])):
        assert path.is_file() and not path.is_symlink();os.chown(path,0,0);path.chmod(0o644)
    for path in (Path('/extra/deployment'),PREFIX,PREFIX/'runtime'):path.chmod(0o711)
    config=Path('/opt/dreamm/config');config.mkdir(mode=0o755,exist_ok=True);config.chmod(0o755)
    target=config/'scientific.json';pending=target.with_name(target.name+'.pending')
    with pending.open('x') as out:json.dump(cfg,out,indent=2);out.flush();os.fsync(out.fileno())
    pending.chmod(0o644);os.replace(pending,target)
    subprocess.run(['runuser','-u','dreamm-worker','--','test','-x',str(PREFIX/'runtime/tree/science/bin/python3.14')],check=True)
    subprocess.run(['runuser','-u','dreamm-worker','--','test','-r',str(target)],check=True)
    print(json.dumps({'Full_installation_sealed':True,'runtime_sha256':cfg['runtime_sha256'],
        'configuration':str(target),'scientific_bytes_changed':False,'database_rehashed':False}))

if __name__=='__main__':main()
