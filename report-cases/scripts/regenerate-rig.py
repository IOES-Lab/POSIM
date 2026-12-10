"""Reconstruct the nominal range correction and calibrated worlds from HF-only data."""
from pathlib import Path
import csv
import json
import subprocess
import sys

base=Path(__file__).resolve().parents[1]
nominal=json.loads((base/'proofs/hf0-nominal.json').read_text())
with (base/'provenance/hf-0deg-peaks.csv').open() as stream:
    targets={r['target']:float(r['peak_range_m']) for r in csv.DictReader(stream)}
# At zero angle the tank inner radius is fixed and the boresight is normal to the rod axis.
# Move the sensor relative to the tank to correct the far wall. Set the rod's range
# from the sensor independently via the nominal forward-geometry residual.
sensor_x=-.5 + nominal['wall']['range_m']-targets['wall']
separation=.5+targets['rod']-nominal['rod']['range_m']
lock=json.loads((base/'parameter-lock.json').read_text())
assert abs(sensor_x-lock['rig']['hf-0deg']['sensor_xyz_m'][0])<1e-12
gain=lock['parameters']['sensor_gain']
for case,angle,mode in [('hf-0deg',0,'hf'),('lf-15deg',15,'lf'),('lf-30deg',30,'lf')]:
    args=[mode,str(angle),str(sensor_x),str(separation)]
    def write(name,extra):
        subprocess.run([sys.executable,base/'scripts/world.py',name,*args,*extra],check=True)
    write(case,[])
    write(case+'-calibrated',['--gain',str(gain)])
    if angle in (0,15):
        write('hf-0deg-wall' if angle==0 else 'lf-common-wall',['--wall-only'])
