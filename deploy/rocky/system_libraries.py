"""Qualify Rocky 9's bzip2 ABI for the unchanged pinned DSSP 3.0 binary.

Rocky's signed bzip2-libs 1.0.8 exposes libbz2.so.1; the vendor binary
requests Debian's libbz2.so.1.0 spelling. Only an absent compatibility name
is added. No vendor library, executable, runtime manifest or hash is changed.
"""
import ctypes,hashlib,json,os
from pathlib import Path
import re,subprocess

def qualify():
    assert os.geteuid()==0
    package=subprocess.check_output(['rpm','-q','--qf','%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}','bzip2-libs'],text=True)
    assert package.startswith('bzip2-libs-1.0.8-') and package.endswith('.x86_64')
    verified=subprocess.run(['rpm','-V','bzip2-libs'],capture_output=True,text=True)
    assert verified.returncode==0 and not verified.stdout
    library=Path('/usr/lib64/libbz2.so.1').resolve(strict=True)
    assert library.parent==Path('/usr/lib64') and library.stat().st_uid==0 and not library.stat().st_mode&0o022
    loaded=ctypes.CDLL(str(library));loaded.BZ2_bzlibVersion.restype=ctypes.c_char_p
    assert loaded.BZ2_bzlibVersion().startswith(b'1.0.8,')
    root=Path('/extra/deployment/runtime-v1.1/runtime/tree')
    imports=subprocess.check_output(['nm','-D','--undefined-only',str(root/'native/lib/libboost_iostreams.so.1.73.0')],text=True)
    exports=subprocess.check_output(['nm','-D','--defined-only',str(library)],text=True)
    needed=set(re.findall(r'\bBZ2_\w+',imports));available=set(re.findall(r'\bBZ2_\w+',exports))
    assert needed and needed<=available
    alias=Path('/usr/lib64/libbz2.so.1.0');created=False
    if not os.path.lexists(alias):alias.symlink_to('libbz2.so.1');created=True
    assert alias.is_symlink() and alias.resolve(strict=True)==library
    checked=subprocess.run(['ldd','-r',str(root/'native/bin/mkdssp')],capture_output=True,text=True)
    if checked.returncode or 'not found' in checked.stdout or 'undefined symbol' in checked.stdout:
        if created:alias.unlink()
        raise RuntimeError('DSSP ABI qualification failed: '+checked.stdout)
    receipt={'package':package,'rpm_verification':'PASS','upstream_version':loaded.BZ2_bzlibVersion().decode(),
             'library':str(library),'sha256':hashlib.sha256(library.read_bytes()).hexdigest(),
             'alias':str(alias),'target':os.readlink(alias),'required_symbols':sorted(needed),'DSSP_loader':'PASS',
             'scientific_executables_modified':False}
    Path('/var/lib/dreamm-deployment/system-libraries.json').write_text(json.dumps(receipt,indent=2))
    print(json.dumps(receipt))

if __name__=='__main__':qualify()
