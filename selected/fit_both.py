"""Describe a two-mode fit using only the HF 0 degree and LF 15 degree peak levels."""
import csv
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TRAIN=('hf-0deg','lf-15deg')
WALL=.001


def load(case):
    folder=ROOT/'report-cases/basis'/case
    with np.load(folder/'rod.npz') as rod, np.load(folder/'wall.npz') as wall:
        r=rod['range_m']
        assert np.array_equal(r,wall['range_m'])
        a=rod['central_complex'][:,0].astype(np.complex128)
        b=wall['central_complex'][:,0].astype(np.complex128)
    with (ROOT/'report-measurements'/f'{case}-peaks.csv').open() as f:
        data=list(csv.DictReader(f))
    cells=[]
    for row in data:
        inside=(r>=float(row['gate_min_m'])) & (r<=float(row['gate_max_m']))
        cells.append((a[:,inside],b[:,inside],r[inside],float(row['peak_range_m']),float(row['peak_db'])))
    return cells


def values(cells,x,first):
    peaks=[]
    for a,b,r,observed_range,level in cells:
        amp=np.abs((10.**x)*a[first:first+100] + b[first:first+100]).mean(axis=0)
        i=int(np.argmax(amp))
        peaks.append((float(r[i]),20*np.log10(amp[i]),observed_range,level))
    return np.array(peaks)


def fit(cells,mode_offset):
    def evaluate(x):
        v=values(cells,x,0)
        if np.max(np.abs(v[:2,0]-v[:2,2]))>float(np.diff(cells[0][2])[0])+1e-7:
            return np.inf,None
        delta=(v[:,3]-v[:,1]).reshape(2,2)
        shift=delta.mean(axis=1) if mode_offset else np.repeat(delta.mean(),2)
        rms=float(np.sqrt(np.mean((delta-shift[:,None])**2)))
        return rms,shift
    grid=np.linspace(-8,1.5,951)
    for radius in (.015,.001,.00005,.000002,.0000001):
        center=min(grid,key=lambda x:evaluate(x)[0])
        grid=np.linspace(max(-8,center-radius),min(1.5,center+radius),41)
    best=float(min(grid,key=lambda x:evaluate(x)[0]))
    rms,shift=evaluate(best)
    sol=dict(rod_reflectivity=WALL*10.**(2*best),wall_reflectivity=WALL,
             sensor_gain=10.**(shift[0]/20),hf_source_level_db=170.,
             lf_source_level_db=170.+float(shift[1]-shift[0]),training_rms_db=rms)
    return sol,best,shift


def main():
    train=sum([load(c) for c in TRAIN],[])
    result={}
    for label,mode_offset in [('common_source',False),('effective_lf_source',True)]:
        settings,x,shift=fit(train,mode_offset)
        # HF and LF 15° alone determine settings. LF 30° enters only the scoring below.
        cases={}
        for i,c in enumerate((*TRAIN,'lf-30deg')):
            cells=load(c)
            for first in (0,100):
                v=values(cells,x,first)
                off=shift[min(i,1)]
                cases[f'{c}_frames_{first}_{first+99}']=[
                    dict(target=name,range_m=r,level_db=m+off,level_error_db=m+off-meas)
                    for name,(r,m,_,meas) in zip(('rod','wall'),v)]
        result[label]={'settings':settings,'cases':cases}
    (HERE/'two-mode-fits.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
