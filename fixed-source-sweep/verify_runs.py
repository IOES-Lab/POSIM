"""Score recorded native Metal/CUDA samples, compare Metal to its coherent basis."""
import csv
import json
from pathlib import Path

import numpy as np

from sweep import HERE, ROOT, CASES, TARGETS, FIT_BLOCKS, CHECK_BLOCKS, DISPATCH, instrument, replay, write_csv

def read_run(folder, start):
    with np.load(folder/'samples.npz') as data:
        assert np.array_equal(data['center_beam_ids'],[127,128])
        indices=data['frame_indices'][start:start+100]
        np.testing.assert_array_equal(indices,np.arange(start,start+100))
        data_abs=np.abs(data['central_complex'][start:start+100,0].astype(np.complex128))
        assert np.isfinite(data_abs).all()
        return data['range_m'], data_abs


def main():
    selection=json.loads((HERE/'selection.json').read_text())
    rows=list(csv.DictReader((HERE/'peaks.csv').read_text().splitlines()))
    pred={(r['candidate'],r['split'],r['case'],r['target']):r for r in rows}
    records=[]
    for backend in ('WGPU','CUDA'):
        for candidate in (selection['parameters'] if backend=='WGPU' else ('A','B','R')):
            for case in CASES:
                if backend=='CUDA':
                    if candidate=='B' and case!='lf-30deg':continue
                    folder=(ROOT/'final-cuda'/case if candidate=='A' else HERE/'cuda'/candidate/case)
                    rec=json.loads((folder/'run.json').read_text())
                    inp=DISPATCH/case/'input' if candidate=='A' else HERE/'metal'/candidate/case/'input'
                    assert rec['data_sha256']==replay.digest(folder/'samples.npz')
                    assert rec['input_sha256']=={k:replay.digest(inp/k) for k in replay.FIELDS}
                    assert rec['distinct_central_complex_frames']==100 and rec['disjoint_seed_intervals']
                else:
                    folder=DISPATCH/case if candidate=='A' else HERE/'metal'/candidate/case
                    rec=json.loads((folder/'receipt.json').read_text())
                    assert rec['samples_sha256']==replay.digest(folder/'samples.npz')
                    assert rec['adapter']=='Apple M3 Max' and rec['frames']==200
                splits=[('validation',100,(1,))] if case==CASES[2] else [('calibration',0,FIT_BLOCKS),('repeat',100,CHECK_BLOCKS),('original_calibration',0,(0,))]
                for split,first,blocks in splits:
                    r,levels=read_run(folder,first if backend=='WGPU' else 0)
                    for target,(lo,hi,obs_r,obs_db) in zip(TARGETS,instrument(case,blocks)):
                        ix=np.flatnonzero((r>=lo)&(r<=hi))
                        mean=levels[:,ix].mean(axis=0)
                        i=int(np.argmax(mean)); db=20*np.log10(mean[i])
                        if backend=='WGPU':
                            check=pred[(candidate,split,case,target)]
                            assert abs(float(check['wgpu_db'])-db)<.002
                            assert abs(float(check['wgpu_m'])-r[ix[i]])<1e-7
                        records.append(dict(backend=backend,candidate=candidate,case=case,split=split,target=target,
                                            measured_db=obs_db,simulated_db=db,error_db=db-obs_db,
                                            measured_m=obs_r,simulated_m=r[ix[i]],range_error_mm=1000*(float(r[ix[i]])-obs_r)))
    write_csv(HERE/'verified-peaks.csv',records)
    # Whole-ping resampling within LF30. Re-select the peak bin each time.
    rng=np.random.default_rng(120)
    case=CASES[2]
    changes=[]
    for backend in ('WGPU','CUDA'):
        is_wgpu=backend=='WGPU'
        a=DISPATCH/case if is_wgpu else ROOT/'final-cuda'/case
        b=HERE/('metal' if is_wgpu else 'cuda')/'R'/case
        ra,ma=read_run(a,100 if is_wgpu else 0); rb,mb=read_run(b,100 if is_wgpu else 0)
        np.testing.assert_array_equal(ra,rb)
        for target,(lo,hi,_,_) in zip(TARGETS,instrument(case,(1,))):
            use=(ra>=lo)&(ra<=hi)
            weights=rng.multinomial(100,np.full(100,.01),4000)
            other=weights if is_wgpu else rng.multinomial(100,np.full(100,.01),4000)
            draws=20*np.log10((other@mb[:,use]).max(axis=1)/(weights@ma[:,use]).max(axis=1))
            diff=20*np.log10(mb[:,use].mean(axis=0).max()/ma[:,use].mean(axis=0).max())
            ci=np.percentile(draws,[2.5,97.5])
            changes.append(dict(backend=backend,target=target,change_db=diff,lower95_db=ci[0],upper95_db=ci[1],paired_seeds=is_wgpu))
    write_csv(HERE/'lf30-sampling.csv',changes)
    print(len(records),'gated peaks;',changes)
if __name__=='__main__':
    main()
