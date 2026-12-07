"""Avoid loop page-cache recursion when encrypted file-backed swap reclaims memory."""
import os,subprocess
from pathlib import Path
device=Path('/dev/mapper/dreammswap');info=device.stat()
sysdev=Path('/sys/dev/block')/f'{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}'
slaves=list((sysdev/'slaves').iterdir());assert len(slaves)==1
name=slaves[0].name;assert name.startswith('loop') and name[4:].isdecimal()
loop=Path('/sys/block')/name
assert (loop/'loop/backing_file').read_text().strip()=='/var/lib/dreamm-swap/swap.img'
subprocess.run(['losetup','--direct-io=on','/dev/'+name],check=True)
assert (loop/'loop/dio').read_text().strip()=='1','Direct I/O is required before swap activation'
print('Encrypted DREAMM swap loop direct I/O verified')
