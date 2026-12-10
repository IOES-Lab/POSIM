"""Validate the complete complex series and split its lossless archive into 50-ping blocks."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import subprocess
import os
import numpy as np
import replay

p=argparse.ArgumentParser()
p.add_argument('case',choices=['hf-0deg','lf-15deg','lf-30deg'])
p.add_argument('--exe',type=Path,required=True)
p.add_argument('--existing-run',type=Path)
a=p.parse_args()
base=Path(__file__).resolve().parents[1]
dest=base/'full-complex'/a.case
dest.mkdir(parents=True,exist_ok=True)
exe=a.exe.resolve()
assert subprocess.check_output([exe,'--commit'],text=True).strip()==replay.PIN
with tempfile.TemporaryDirectory() as temp:
    if a.existing_run:
        raw=a.existing_run
        log=raw.with_suffix('.log')
        shutil.copyfile(log,dest/'kernel.log')
    else:
        raw=Path(temp)/'raw'
        with (dest/'kernel.log').open('w') as log:
            subprocess.run([exe,'wgpu',base/'inputs'/a.case/'diagnostic',raw,'200','--full-complex'],
                           env=dict(os.environ,WGPU_BACKEND='metal'),stdout=log,stderr=subprocess.STDOUT,check=True)
    assert 'completed_pings 200' in (dest/'kernel.log').read_text()
    with np.load(base/'results'/a.case/'samples.npz') as primary:
        nr=len(primary['range_m'])
        shape=(200,256,nr)
        f=raw/'all.cf32'
        assert f.stat().st_size==np.prod(shape)*8
        data=np.memmap(f,dtype='<c8',mode='r',shape=shape)
        np.testing.assert_array_equal(data[:,127:129,:],primary['central_complex'])
        np.testing.assert_array_equal(data[3],primary['full_reference_frame'])
        power=np.zeros(shape[1:],dtype='float64')
        for frame in data:
            real=frame.real.astype('float64');imag=frame.imag.astype('float64')
            power+=real*real+imag*imag
        delta=np.max(np.abs(power/200-primary['mean_power_all_pings']))
        np.testing.assert_allclose(power/200,primary['mean_power_all_pings'],rtol=1e-14)
    files=[]
    for start in range(0,200,50):
        stop=start+50
        target=dest/f'{a.case}-metal-pings-{start:03d}-{stop-1:03d}.npz'
        np.savez_compressed(target,complex_spectrum=data[start:stop],
                            frame_indices=np.arange(start,stop,dtype=np.int32))
        with np.load(target) as z:
            np.testing.assert_array_equal(z['complex_spectrum'],data[start:stop])
            np.testing.assert_array_equal(z['frame_indices'],np.arange(start,stop))
        files.append({'name':target.name,'sha256':replay.digest(target),'bytes':target.stat().st_size})
    shutil.copyfile(raw/'pings.csv',dest/'pings.csv')
    replay.write_json(dest/'manifest.json',{'case':a.case,'backend':'release WGPU Metal / Apple M3 Max',
        'source':replay.PIN,'executable_sha256':replay.digest(exe),'files':files,'decoded_shape':shape,
        'dtype':'little-endian complex64','axes':['frame','beam','range'],
        'all_uncompressed_sha256':replay.digest(f),'reference_frame3_matches':True,'all_central_matches':True,
        'all_mean_power_verified_max_absolute_error':float(delta)})
print(a.case,sum(x['bytes'] for x in files))
