"""Quantify differences between independent finite-speckle averages for the two GPU backends."""
import csv
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def sample(folder,start):
    with np.load(folder/'samples.npz') as z:
        return z['range_m'],np.abs(z['central_complex'][start:start+100,0].astype(np.complex128))

def main():
    rng=np.random.default_rng(128)
    rows=[]
    for case in ('hf-0deg','lf-15deg','lf-30deg'):
        r,w=sample(ROOT/'selected/two-mode-replays/effective_lf_source'/case,100)
        cr,c=sample(ROOT/'final-cuda'/case,0)
        np.testing.assert_array_equal(r,cr)
        gates=list(csv.DictReader((ROOT/'report-measurements'/f'{case}-peaks.csv').open()))
        iw=rng.integers(0,100,(2000,100))
        ic=rng.integers(0,100,(2000,100))
        for gate in gates:
            mask=(r>=float(gate['gate_min_m'])) & (r<=float(gate['gate_max_m']))
            wp,cp=w[:,mask],c[:,mask]
            observed=20*np.log10(wp.mean(axis=0).max()/cp.mean(axis=0).max())
            trials=20*np.log10(wp[iw].mean(axis=1).max(axis=1)/cp[ic].mean(axis=1).max(axis=1))
            lo,hi=np.percentile(trials,[2.5,97.5])
            rows.append(dict(case=case,target=gate['target'],wgpu_minus_cuda_db=observed,
                             bootstrap_p025_db=lo,bootstrap_p975_db=hi))
    with (HERE/'backend-difference.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
if __name__=='__main__':
    main()
