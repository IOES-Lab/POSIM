"""Recalculate the three report-selected centerlines and echo metrics on native grids."""
import csv
import argparse
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CASES = ('hf-0deg', 'lf-15deg', 'lf-30deg')
OUTPUT = ROOT / 'selected'


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write(output, name, rows):
    with (output/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def model_profile(folder, first):
    with np.load(folder/'samples.npz') as data:
        assert np.array_equal(data['center_beam_ids'],[127,128])
        assert len(data['central_complex'])>=first+100
        assert np.array_equal(data['frame_indices'][first:first+100],np.arange(first,first+100))
        return data['range_m'], np.abs(data['central_complex'][first:first+100,0].astype(np.complex128)).mean(axis=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--joint-fit',action='store_true',help='Score the final shared material/gain fit on disjoint measured pings')
    joint=parser.parse_args().joint_fit
    output=ROOT/'final' if joint else OUTPUT
    output.mkdir(exist_ok=True)
    measured_first=100 if joint else 0
    peaks, profiles = [], []
    for case in CASES:
        measured = ROOT/'report-measurements'
        obs = read(measured/f'{case}-profile.csv')
        gates=[row for row in read(measured/f'{case}-repeatability.csv') if int(row['first_ping'])==measured_first]
        for source, first in [('Oculus',measured_first),('WGPU',100),('CUDA',0)]:
            if source=='Oculus':
                r=np.array([float(row['range_m']) for row in obs])
                a=np.array([float(row[f'mean_code_{first}_{first+99}']) for row in obs])
            else:
                folder=(ROOT/'report-cases/results'/case if source=='WGPU' else ROOT/'report-cuda'/case)
                if joint:
                    folder=(ROOT/'selected/two-mode-replays/effective_lf_source'/case if source=='WGPU' else ROOT/'final-cuda'/case)
                r,a=model_profile(folder,first)
            assert np.all(np.isfinite(a)) and np.all(a>=0) and np.all(np.diff(r)>0)
            bg=float(np.median(a[(r>=.80)&(r<=1.20)]))
            shared=dict(case=case, source=source, first_ping=first, last_ping=first+99)
            with np.errstate(divide='ignore'):
                db=20*np.log10(a)
            profiles.extend(dict(**shared,range_m=float(x),mean_magnitude=float(v),level_db=float(y))
                            for x,v,y in zip(r,a,db))
            for gate in gates:
                lo,hi=float(gate['gate_min_m']),float(gate['gate_max_m'])
                idx=np.flatnonzero((r>=lo)&(r<=hi))
                i=idx[np.argmax(a[idx])]
                contrast=float(20*np.log10(a[i]/bg))
                peaks.append(dict(**shared,target=gate['target'],gate_min_m=lo,gate_max_m=hi,
                                  range_m=float(r[i]),level_db=float(db[i]),background_db=float(20*np.log10(bg)),
                                  contrast_db=contrast, range_error_mm=1000*(float(r[i])-float(gate['peak_range_m'])),
                                  level_error_db=float(db[i])-float(gate['peak_db']),
                                  contrast_error_db=contrast-float(gate['peak_to_background_db'])))
    write(output,'peaks.csv',peaks)
    write(output,'profiles.csv',profiles)


if __name__=='__main__':
    main()
