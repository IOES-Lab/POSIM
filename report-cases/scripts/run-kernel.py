"""Produce matched-material basis data or a mixed-material 200-ping acquisition."""
import argparse,csv,json,shutil,tempfile
from pathlib import Path
import numpy as np
import replay as core
from profile import measures
p=argparse.ArgumentParser()
p.add_argument('action',choices=['basis','inputs','mixed']);p.add_argument('case',choices=['hf-0deg','lf-15deg','lf-30deg']);p.add_argument('--exe',type=Path)
a=p.parse_args();d=Path(__file__).resolve().parents[1]
case=a.case
if a.action=='basis':
    out=d/'basis'/case;out.mkdir(parents=True,exist_ok=True)
    for label,r,w in [('rod',.001,0.),('wall',0.,.001)]:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);inp=path/'in';ans=path/'out'
            info=core.materialize(case,d,inp,r,w,1.)
            info.update(core.replay(a.exe.resolve(),inp,200,ans,False))
            for src,dname in [('samples.npz',f'{label}.npz'),('kernel.log',f'{label}-kernel.log'),('pings.csv',f'{label}-pings.csv')]:
                shutil.copyfile(ans/src,out/dname)
            core.write_json(out/f'{label}-run.json',info)
    # Two independent production calls reconstruct the uniform-material native reference.
    pa=np.load(out/'rod.npz')['central_complex'][3].astype('complex128')
    pb=np.load(out/'wall.npz')['central_complex'][3].astype('complex128')
    native,params,_,_=core.geometry(case,d)
    raw=np.fromfile(native/'dispatch-cf32.bin','<c8').reshape(int(params['beams']),int(params['frequencies']))[127:129]
    err=float(np.linalg.norm(pa+pb-raw)/np.linalg.norm(raw)); assert err<2e-5
    core.write_json(out/'superposition.json',{'relative_l2':err,'frame':3})
else:
    fit=json.loads((d/'calibration.json').read_text())
    dest=d/'inputs'/case/'diagnostic';out=d/'results'/case
    if a.action=='inputs':
        info=core.materialize(case,d,dest,fit['rod_reflectivity'],fit['wall_reflectivity'],fit['sensor_gain'])
        assert float(core.read_settings(dest)['source_level'])==170.
        core.write_json(d/'proofs'/f'{case}-inputs.json',info)
    else:
        info=core.replay(a.exe.resolve(),dest,200,out,True)
        core.write_json(out/'run.json',info)
        with np.load(out/'samples.npz') as z:
            center=z['central_complex'][:,0].astype('complex128')
            ranges=z['range_m']; prof=np.abs(center).reshape(2,100,-1).mean(axis=1)
        groups={'0-99':measures(prof[0],ranges,case),'100-199':measures(prof[1],ranges,case)}
        core.write_json(out/'metrics.json',groups)
        with (out/'profiles.csv').open('w') as stream:
            w=csv.writer(stream);w.writerow(['range_m','mean_magnitude_0_99','mean_magnitude_100_199']);w.writerows(zip(ranges,*prof))
        if case=='hf-0deg':
            assert all(abs(groups['0-99'][k]['db']-fit['hf_targets'][k]['db'])<.002 for k in ['rod','wall'])
        print(case, groups['100-199'])
