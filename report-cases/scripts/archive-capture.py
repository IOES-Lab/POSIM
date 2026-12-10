"""Retain the native arrays and runtime log, with system path prefixes removed."""
import re
import shutil
from pathlib import Path
import socket
import sys
src,dest=map(Path,sys.argv[1:])
dest.mkdir(parents=True,exist_ok=True)
for name in ['input.txt','depth.bin','normal.bin','reflectivity.bin','elevation.bin','receiver.bin',
                'ranges.bin','window.bin','matrix.bin','dispatch-cf32.bin','published-db.npy','axes.json',
                'published-03.npy','messages.jsonl','subscriber.log','material-id.u8']:
    if (src/name).exists():
        shutil.copy2(src/name,dest/name)
lines=[]
for line in (src/'server.log').read_text().splitlines():
    if line.startswith('dyld['):
        if not re.search(r'/(libmultibeam_sonar(_system)?\.dylib|libgz-sim\.10\.5\.0\.dylib|libgz-rendering-ogre2\.10\.0\.2\.dylib|RenderSystem_Metal\.2\.3\.3\.dylib|libfastdds\.3\.6\.2\.0\.dylib)$',line):
            continue
        # Exact binary identities are recorded separately.
        line=line.rsplit(' ',1)[0]+' '+line.rsplit('/',1)[-1]
    line=line.replace(str(Path.home()),'$HOME').replace(socket.gethostname(),'LOCALHOST')
    line=re.sub(r'\$HOME/[^\]\s]*?/worlds/(?=[a-z][^/]*\.sdf)', '$BUNDLE/worlds/',line)
    line=re.sub(r'/Volumes/[^\]\s]*', '$SDK',line)
    line=re.sub(r'/var/folders/[^\]\s]*','$TMPDIR',line)
    lines.append(line)
(dest/'server.log').write_text('\n'.join(lines)+'\n')
