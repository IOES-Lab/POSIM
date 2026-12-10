"""Estimate one global gain and one material ratio from the HF0 training pings only."""
import csv,json,math
from pathlib import Path
import numpy as np
from profile import case_gates
import replay
d=Path(__file__).resolve().parents[1]
targets={}
for row in csv.DictReader((d/'provenance/hf-0deg-peaks.csv').open()):
    k=row['target']; assert row['case']=='hf-0deg' and (int(row['first_ping']),int(row['last_ping']))==(0,99)
    assert tuple(map(float,[row['gate_min_m'],row['gate_max_m']]))==case_gates('hf-0deg')[k]
    targets[k]={'db':float(row['peak_db']),'mean_code':float(row['peak_code']),'range_m':float(row['peak_range_m'])}
    assert abs(targets[k]['db']-20*math.log10(targets[k]['mean_code']))<1e-10
assert set(targets)=={'rod','wall'}
basis=d/'basis/hf-0deg'
with np.load(basis/'rod.npz') as f:
    A=f['central_complex'][:100,0].astype('complex128')
    x=f['range_m']
with np.load(basis/'wall.npz') as f:
    B=f['central_complex'][:100,0].astype('complex128');np.testing.assert_array_equal(x,f['range_m'])
# Evaluate only predeclared peak gates. Fit contrast first, then the common scale.
parts={k:(A[:,(x>=lo)&(x<=hi)],B[:,(x>=lo)&(x<=hi)]) for k,(lo,hi) in case_gates('hf-0deg').items()}
def evaluate(log_ratio):
    peaks={k:float(20*np.log10(np.abs(b+np.exp(log_ratio)*a).mean(axis=0).max())) for k,(a,b) in parts.items()}
    return peaks['rod']-peaks['wall']-targets['rod']['db']+targets['wall']['db'],peaks
grid=np.linspace(np.log(1e-5),np.log(1e3),161);vals=[evaluate(p)[0] for p in grid]
cross=np.flatnonzero(np.array(vals[:-1])*np.array(vals[1:])<=0);assert len(cross)==1
lo,hi=grid[cross[0]:cross[0]+2];sig=evaluate(lo)[0]
for i in range(58):
    m=(lo+hi)/2
    if sig*evaluate(m)[0] <= 0: hi=m
    else:lo=m
m=(lo+hi)/2
_,peaks=evaluate(m)
gain_db=np.mean([targets[k]['db']-peaks[k] for k in peaks])
settings={'hf_targets':targets,'fit_frames':[0,99],'fit_case':'hf-0deg','wall_reflectivity':.001,'rod_reflectivity':float(np.float32(.001*math.exp(2*m))),'sensor_gain':float(np.float32(10**(gain_db/20.))),'sensor_gain_db':float(gain_db),'source_levels_db':{'hf':170.,'lf':170.},'gate_intervals_m':case_gates('hf-0deg'),'coefficient_method':'Fit one positive sqrt-reflectivity ratio by contrast root; fit a single gain from the common level offset. Wall reflectivity is fixed as the gauge.','target_file_sha256':replay.digest(d/'provenance/hf-0deg-peaks.csv'),'HF_basis_rod_sha256':replay.digest(basis/'rod.npz'),'HF_basis_wall_sha256':replay.digest(basis/'wall.npz')}
assert 0<settings['rod_reflectivity']<=1 and settings['sensor_gain']>0
replay.write_json(d/'calibration.json',settings)
print(settings['sensor_gain'],settings['rod_reflectivity'])
