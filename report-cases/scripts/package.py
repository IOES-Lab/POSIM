"""Create and verify the small core archive and list the separate lossless spectra."""
import argparse
import hashlib
from pathlib import Path
import zipfile
import json

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

p=argparse.ArgumentParser()
p.add_argument('out',type=Path)
args=p.parse_args()
root=Path(__file__).resolve().parents[1]
files=[root/name for name in ('README.md','calibration.json','parameter-lock.json')]
for directory in ('assets','basis','captures','inputs','proofs','provenance','results','scripts','worlds','full-complex'):
    for path in (root/directory).rglob('*'):
        if not path.is_file() or path.is_symlink() or any(x.startswith('.') or x=='__pycache__' for x in path.relative_to(root).parts):
            continue
        if directory=='full-complex' and path.suffix=='.npz':
            continue
        files.append(path)
full=list(sorted((root/'full-complex').glob('*/*.npz')))
for case in ('hf-0deg','lf-15deg','lf-30deg'):
    manifest=json.loads((root/'full-complex'/case/'manifest.json').read_text())
    assert len(manifest['files'])==4
    for item in manifest['files']:
        path=root/'full-complex'/case/item['name']
        assert path.stat().st_size==item['bytes'] and sha(path)==item['sha256']
large=root/'FULL-COMPLEX-SHA256SUMS'
large.write_text(''.join(f'{sha(x)}  {x.relative_to(root).as_posix()}\n' for x in full))
files.append(large)
public=root/'PUBLIC-FILES.txt'
public.write_text(''.join(f'{p.relative_to(root).as_posix()}\n' for p in sorted(files+[public,root/'SHA256SUMS'])))
files.append(public)
sums=root/'SHA256SUMS'
sums.write_text(''.join(f'{sha(p)}  {p.relative_to(root).as_posix()}\n' for p in sorted(files)))
files.append(sums)
args.out.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(args.out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for x in sorted(files):
        z.write(x,x.relative_to(root))
with zipfile.ZipFile(args.out) as z:
    assert len(z.namelist())==len(files)
    assert z.testzip() is None
    for line in sums.read_text().splitlines():
        digest,name=line.split('  ',1)
        assert hashlib.sha256(z.read(name)).hexdigest()==digest
print(args.out,args.out.stat().st_size,sha(args.out),len(files),sum(x.stat().st_size for x in full))
