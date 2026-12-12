"""Replace approved public manual/video assets; run from an administrator shell."""
import argparse,hashlib,json,os
from pathlib import Path
import tempfile


def replace(directory,kind,source):
    directory=Path(directory).resolve(strict=True);source=Path(source).resolve(strict=True)
    suffix={'manual':'.pdf','video':'.mp4'}[kind]
    if not source.is_file() or source.suffix.lower()!=suffix:raise ValueError('Choose a '+suffix+' file')
    manifest=directory/'manifest.json'
    data=json.loads(manifest.read_bytes())
    if data.get('schema')!='dreamm-web-result/1':raise ValueError('Resource manifest is unavailable')
    owner=directory.stat();fd,name=tempfile.mkstemp(prefix='incoming-',dir=directory)
    try:
        h=hashlib.sha256();size=0
        with os.fdopen(fd,'wb') as target,source.open('rb') as original:
            for block in iter(lambda:original.read(1048576),b''):
                target.write(block);h.update(block);size+=len(block)
            target.flush();os.fsync(target.fileno())
        if size==0:raise ValueError('Resource is empty')
        filename=kind+'-'+h.hexdigest()[:16]+suffix
        if os.geteuid()==0:os.chown(name,owner.st_uid,owner.st_gid)
        os.chmod(name,0o640);os.replace(name,directory/filename)
        old=data['artifacts'].get(kind,{})
        data['artifacts'][kind]={**old,'name':filename,'role':old.get('role','document' if kind=='manual' else 'video'),'label':'DREAMM user manual' if kind=='manual' else 'DREAMM tutorial','bytes':size,'sha256':h.hexdigest()}
        fd,pending=tempfile.mkstemp(prefix='manifest-',dir=directory)
        try:
            with os.fdopen(fd,'w') as stream:json.dump(data,stream);stream.flush();os.fsync(stream.fileno())
            if os.geteuid()==0:os.chown(pending,owner.st_uid,owner.st_gid)
            os.chmod(pending,0o640);os.replace(pending,manifest)
        finally:Path(pending).unlink(missing_ok=True)
    finally:Path(name).unlink(missing_ok=True)
    return {'resource':kind,'bytes':size,'sha256':h.hexdigest(),'URL':'/manual.pdf' if kind=='manual' else '/DREAMM_subbed.mp4'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('kind',choices=('manual','video'));p.add_argument('file',type=Path);p.add_argument('--directory',type=Path,default=Path('/extra/dreamm/web-data/resources'))
    a=p.parse_args();print(json.dumps(replace(a.directory,a.kind,a.file)))
