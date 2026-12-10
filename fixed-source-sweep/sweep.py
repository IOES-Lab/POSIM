"""Calibrate two material pressure scales and evaluate fixed-source Oculus replays."""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'report-cases/scripts'))
import replay

CASES = ('hf-0deg', 'lf-15deg', 'lf-30deg')
TRAIN = CASES[:2]
TARGETS = ('rod', 'wall')
BASE = json.loads((ROOT/'selected/two-mode-fits.json').read_text())['effective_lf_source']['settings']
DISPATCH = ROOT/'selected/two-mode-replays/effective_lf_source'
FIT_BLOCKS = (0, 2, 4, 6, 8, 10)
CHECK_BLOCKS = (1, 3, 5, 7, 9)
BASIS_R = 0.001
CASES_PATH = ROOT/'report-cases'


def write_csv(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def instrument(case, blocks):
    with np.load(ROOT/'report-measurements'/f'{case}-center.npz') as obs:
        assert obs['beam'] == 127
        r = obs['range_m']
        idx = np.concatenate([np.arange(i*100, (i+1)*100) for i in blocks])
        profile = obs['center_codes'][idx].mean(axis=0)
    gates = list(csv.DictReader((ROOT/'report-measurements'/f'{case}-peaks.csv').read_text().splitlines()))
    result = []
    for target, g in zip(TARGETS, gates, strict=True):
        assert g['target'] == target
        lo, hi = float(g['gate_min_m']), float(g['gate_max_m'])
        win = np.flatnonzero((r >= lo) & (r <= hi))
        peak = win[np.argmax(profile[win])]
        result.append((lo, hi, float(r[peak]), float(20*np.log10(profile[peak]))))
    return np.array(result)


def inputs(case, first, blocks):
    folder = CASES_PATH/'basis'/case
    basis = []
    for material in TARGETS:
        rec = json.loads((folder/f'{material}-run.json').read_text())
        data = folder/f'{material}.npz'
        assert replay.digest(data) == rec['samples_sha256']
        assert rec['sensor_gain'] == 1 and np.isclose(rec[f'{material}_reflectivity'], BASIS_R)
        with np.load(data) as run:
            r = run['range_m']
            assert np.array_equal(run['center_beam_ids'], [127,128])
            np.testing.assert_array_equal(run['frame_indices'][first:first+100], np.arange(first, first+100))
            basis.append(run['central_complex'][first:first+100,0].astype(np.complex128))
    observed = instrument(case, blocks)
    source = float(replay.read_settings(DISPATCH/case/'input')['source_level'])
    assert float(replay.read_settings(CASES_PATH/'captures'/case/'diagnostic')['source_level']) == 170.
    cells = []
    for target, (lo, hi, obs_r, obs_db) in zip(TARGETS, observed):
        mask = (r>=lo) & (r<=hi)
        cells.append((basis[0][:,mask], basis[1][:,mask], r[mask], source-170., obs_r, obs_db))
    return cells


def peaks(cells, contrast):
    """Contrast is 10 log10(R_rod/R_wall); arrays carry complex rod and wall pressure."""
    rows = []
    for a, b, r, source_delta, obs_r, obs_db in cells:
        amplitudes = np.abs(10**(contrast/20)*a + b).mean(axis=0)
        i = np.argmax(amplitudes)
        rows.append((r[i], 20*np.log10(amplitudes[i])+source_delta, obs_r, obs_db))
    return np.asarray(rows)


def coordinates(p):
    return (10*np.log10(p['rod_reflectivity']/p['wall_reflectivity']),
            20*np.log10(p['sensor_gain']) + 10*np.log10(p['wall_reflectivity']/BASIS_R))


def parameter_triplet(contrast, scale):
    baseline_contrast, baseline_scale = coordinates(BASE)
    wall_delta = scale-baseline_scale
    rod_delta = wall_delta + contrast-baseline_contrast
    gain_delta = (rod_delta+wall_delta)/3
    return dict(sensor_gain=BASE['sensor_gain']*10**(gain_delta/20),
                rod_reflectivity=BASE['rod_reflectivity']*10**((rod_delta-gain_delta)/10),
                wall_reflectivity=BASE['wall_reflectivity']*10**((wall_delta-gain_delta)/10))


def calibrate():
    cells = sum((inputs(case, 0, FIT_BLOCKS) for case in TRAIN), [])
    delta_r = np.diff(cells[0][2])[0] + 1e-7
    weights = np.array([[1,1,1,1], [1,1,3,3], [0,0,1,1]], float)
    def evaluate(contrast):
        raw = peaks(cells, contrast)
        residual = raw[:,1]-raw[:,3]
        shift = -(weights@residual)/weights.sum(axis=1)
        rms = np.sqrt((weights*(residual+shift[:,None])**2).sum(axis=1)/weights.sum(axis=1))
        if np.max(np.abs(raw[:2,0]-raw[:2,2])) > delta_r:
            rms[:] = np.inf
        return rms, shift
    grid = np.linspace(-150, 34, 921)
    losses = np.stack([evaluate(x)[0] for x in grid])
    params = {'A':{name:BASE[name] for name in ('rod_reflectivity','wall_reflectivity','sensor_gain')}}
    for j, name in enumerate('BCD'):
        center = grid[np.argmin(losses[:,j])]
        for rad in (.25, .014, .0008, .00005):
            local = np.linspace(center-rad,center+rad,41)
            center = local[np.argmin([evaluate(x)[0][j] for x in local])]
        params[name] = parameter_triplet(center, evaluate(center)[1][j])
        np.testing.assert_allclose(coordinates(params[name]), [center, evaluate(center)[1][j]], atol=1e-10)
    errors = {}
    for name,p in params.items():
        contrast, shift = coordinates(p)
        v = peaks(cells, contrast)
        errors[name] = (v[:,1]+shift-v[:,3]).tolist()
    feasible = [k for k in params if np.max(np.abs(errors[k][:2]))<=3]
    if feasible:
        selected = min(feasible,key=lambda k:np.linalg.norm(errors[k][2:]))
    else:
        selected = min(params,key=lambda k:np.max(np.abs(errors[k])))
    replay.write_json(HERE/'selection.json', {'parameters':params,'calibration_errors_db':errors,
                      'hf_guard_db':3,'feasible':feasible,'selected':selected,
                      'hf_source_db':170.,'lf_source_db':float(replay.read_settings(DISPATCH/'lf-15deg'/'input')['source_level'])})
    return selected


def materialize(name,case,p):
    folder = HERE/'metal'/name/case
    dest = folder/'input'
    replay.materialize(case, CASES_PATH, dest, p['rod_reflectivity'], p['wall_reflectivity'], p['sensor_gain'])
    prior = DISPATCH/case/'input'
    settings = (prior/'input.txt').read_text().splitlines()
    gain = replay.read_settings(dest)['gain_v120']
    (dest/'input.txt').write_text('\n'.join('gain_v120 '+gain if row.startswith('gain_v120 ') else row for row in settings)+'\n')
    a, b = replay.read_settings(prior), replay.read_settings(dest)
    assert {k for k in a if a[k]!=b[k]} <= {'gain_v120'} and a.keys()==b.keys()
    assert all(replay.digest(dest/k)==replay.digest(prior/k) for k in replay.FIELDS if k not in ('input.txt','reflectivity.bin'))
    return folder


def score():
    selection = json.loads((HERE/'selection.json').read_text())
    rows = []
    for case in CASES:
        splits = [('validation',100,(1,))] if case==CASES[2] else [('calibration',0,FIT_BLOCKS),('repeat',100,CHECK_BLOCKS),('original_calibration',0,(0,))]
        for split, first, blocks in splits:
            cells = inputs(case, first, blocks)
            for name,p in selection['parameters'].items():
                contrast, shift = coordinates(p)
                for target,(r,v,obs_r,obs_db) in zip(TARGETS,peaks(cells,contrast)):
                    rows.append(dict(candidate=name,case=case,split=split,target=target,
                                     measured_db=obs_db,wgpu_db=v+shift,error_db=v+shift-obs_db,
                                     measured_m=obs_r,wgpu_m=r,range_error_mm=1000*(r-obs_r)))
    write_csv(HERE/'peaks.csv',rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('fit','score','inputs','metal'))
    parser.add_argument('--executable',type=Path)
    parser.add_argument('--candidate')
    args = parser.parse_args()
    if args.action=='fit':
        print('Selected',calibrate())
    elif args.action=='score':
        score()
    else:
        s = json.loads((HERE/'selection.json').read_text())
        name=args.candidate or s['selected']
        for case in CASES:
            folder=materialize(name,case,s['parameters'][name])
            if args.action=='metal':
                rec=replay.replay(args.executable.resolve(),folder/'input',200,folder,False)
                rec['inputs']={k:replay.digest(folder/'input'/k) for k in replay.FIELDS}
                replay.write_json(folder/'receipt.json',rec)


if __name__=='__main__':
    main()
