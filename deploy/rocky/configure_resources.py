"""Idempotent NEW-VM encrypted-swap and filesystem-reserve provisioning."""
import json,os,shutil,subprocess
from pathlib import Path

GIB=1024**3

def command(*args):return subprocess.check_output(args,text=True,timeout=180).strip()

def main():
    assert os.geteuid()==0 and Path('/extra').is_mount()
    assert command('findmnt','-no','UUID','/extra')=='62b9ec22-65a3-48fd-ba03-facb1cc39033'
    assert not command('systemctl','list-units','--state=running','--no-legend','dreamm-job@*.service')
    saved=Path('/var/lib/dreamm-deployment/resource-policy');saved.mkdir(mode=0o700,exist_ok=True)
    if not shutil.which('cryptsetup'):
        subprocess.run(['dnf','install','-y','--setopt=install_weak_deps=False','cryptsetup'],check=True,timeout=180)
    folder=Path('/var/lib/dreamm-swap');folder.mkdir(mode=0o700,exist_ok=True);folder.chmod(0o700)
    backing=folder/'swap.img'
    if not backing.exists():
        free=shutil.disk_usage('/').free
        size=min(18,(free-8*GIB-128*1024**2)//GIB)*GIB
        assert size>=16*GIB,'Insufficient system disk space for swap plus 8 GiB reserve'
        fd=os.open(backing,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:os.posix_fallocate(fd,0,size);os.fsync(fd)
        finally:os.close(fd)
    assert backing.is_file() and not backing.is_symlink() and 16*GIB<=backing.stat().st_size<=18*GIB
    backing.chmod(0o600)
    assert shutil.disk_usage('/').free>=8*GIB
    lines={Path('/etc/crypttab'):'dreammswap /var/lib/dreamm-swap/swap.img /dev/urandom swap,cipher=aes-xts-plain64,size=256,nofail',
           Path('/etc/fstab'):'/dev/mapper/dreammswap none swap defaults,nofail,x-systemd.device-timeout=30s 0 0'}
    for path,line in lines.items():
        raw=path.read_bytes() if path.exists() else b''
        backup=saved/path.name
        if not backup.exists():backup.write_bytes(raw);backup.chmod(0o600)
        existing=[x for x in raw.decode().splitlines() if x.strip() and not x.lstrip().startswith('#') and 'dreammswap' in x]
        assert not existing or existing==[line],'Existing swap entry differs; refuse overwrite'
        if not existing:
            path.write_bytes(raw.rstrip(b'\n')+b'\n'+line.encode()+b'\n')
    Path('/etc/sysctl.d/90-dreamm-memory.conf').write_text('vm.swappiness = 60\n')
    subprocess.run(['sysctl','-p','/etc/sysctl.d/90-dreamm-memory.conf'],check=True)
    subprocess.run(['restorecon','-RF',str(folder),'/etc/crypttab'],check=True)
    direct=Path('/etc/systemd/system/systemd-cryptsetup@dreammswap.service.d')
    direct.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(Path(__file__).with_name('swap-direct-io.conf'),direct/'dreamm-direct-io.conf')
    subprocess.run(['systemctl','daemon-reload'],check=True)
    subprocess.run(['systemctl','start','dev-mapper-dreammswap.swap'],check=True,timeout=60)
    subprocess.run(['/usr/bin/python3','-I','-B',str(Path(__file__).with_name('swap_direct_io.py'))],check=True)
    info=command('tune2fs','-l','/dev/vdb')
    fields=dict(line.split(':',1) for line in info.splitlines() if ':' in line)
    block=int(fields['Block size']);reserved=(5*GIB+block-1)//block
    before={'reserved_blocks':int(fields['Reserved block count']),'block_size':block}
    receipt=saved/'filesystem-before.json'
    if not receipt.exists():receipt.write_text(json.dumps(before));receipt.chmod(0o600)
    if before['reserved_blocks']!=reserved:
        subprocess.run(['tune2fs','-r',str(reserved),'/dev/vdb'],check=True)
    v=os.statvfs('/extra')
    assert (v.f_bfree-v.f_bavail)*v.f_frsize>=5*GIB
    report={'backing_file':str(backing),'backing_bytes':backing.stat().st_size,
      'system_disk_free_bytes':shutil.disk_usage('/').free,'swaps':Path('/proc/swaps').read_text(),
      'encryption':command('cryptsetup','status','dreammswap'),'swappiness':command('sysctl','vm.swappiness'),
      'data_kernel_reserved_bytes':(v.f_bfree-v.f_bavail)*v.f_frsize,
      'data_unprivileged_available_bytes':v.f_bavail*v.f_frsize,
      'persistence':'crypttab + fstab; random key on every activation; no stored key; no hibernation',
      'cryptsetup_package':command('rpm','-q','cryptsetup')}
    (saved/'configured.json').write_text(json.dumps(report,indent=2));(saved/'configured.json').chmod(0o600)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
