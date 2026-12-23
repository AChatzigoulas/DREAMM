"""Build the curated DREAMM source archive from tracked project files."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = ('README.md', 'INSTALL.md', 'USAGE.md', 'LICENSE', 'install.sh', 'build.py', 'core-sources.json',
              'DEVELOPERS.md','THIRD_PARTY_NOTICES.md','RELEASE_NOTES_v1.1.md','RELEASE_NOTES_v1.1.1.md','RELEASE_NOTES_v1.1.2.md','CHANGELOG.md',
              '.gitattributes', '.gitignore')
AREAS = {'src': {'.py', '.json', '.tsv', '.jl'}, 'tools': {'.py'}, 'tests': {'.py'},
         'runtime': {'.json', '.toml'}, 'java/src': {'.java'}, 'examples/1rlw': {'.pdb', '.cif', '.json'},
         'deploy/rocky': {'.py','.md','.sh','.conf','.service','.timer','.slice','.te','.txt'},
         'web/v1': {'.php','.py','.js','.mjs','.css','.svg','.md','.json','.sql','.example'}}


def build(target):
    tracked = {name for name in subprocess.check_output(
        ['git', '-C', str(ROOT), 'ls-files', '-z']).decode('utf-8').split('\0') if name}
    files = [ROOT / name for name in ROOT_FILES]
    for directory, suffixes in AREAS.items():
        files.extend(ROOT / name for name in tracked if name.startswith(directory+'/')
                     and (Path(name).suffix in suffixes or name.endswith('/LICENSE')))
    entries = {}
    for path in sorted(files):
        rel = path.relative_to(ROOT)
        maximum = 8*1024**2 if rel.as_posix() == 'web/v1/public/assets/molstar-5.13.0/molstar.js' else 1024**2
        if (any(part.startswith('.') for part in rel.parts[1:]) or not path.is_file() or
                any(p.is_symlink() for p in [path, *path.parents] if p != ROOT.parent) or
                not path.resolve().is_relative_to(ROOT.resolve()) or path.stat().st_size > maximum or
                rel.as_posix() not in tracked):
            raise ValueError(f'Unexpected source archive member: {rel}')
        raw = path.read_bytes()
        if b'\0' in raw:
            raise ValueError(f'Unexpected binary source archive member: {rel}')
        entries[rel.as_posix()] = raw
    entries['SHA256SUMS'] = ''.join(f'{hashlib.sha256(raw).hexdigest()}  {n}\n'
                                   for n, raw in entries.items()).encode('ascii')
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(entries.items()):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (0o100755 if name == 'install.sh' else 0o100644) << 16
            archive.writestr(item, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as archive:
        if set(archive.namelist()) != entries.keys() or any(archive.read(n) != raw for n, raw in entries.items()):
            raise ValueError('Archive verification failed')
    print(f'{len(entries)} files, SHA-256 {hashlib.sha256(target.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    build(parser.parse_args().output)
