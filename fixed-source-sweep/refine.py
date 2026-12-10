"""Use the unspent HF rod margin, without looking up the LF 30-degree acquisition."""
import json
import numpy as np
from sweep import HERE, TRAIN, FIT_BLOCKS, inputs, peaks, parameter_triplet, replay

s = json.loads((HERE/'selection.json').read_text())
cells = sum((inputs(case,0,FIT_BLOCKS) for case in TRAIN), [])
hf_bin = float(np.diff(cells[0][2])[0]) + 1e-7
guard = s['hf_guard_db']
def trial(contrast):
    v = peaks(cells, contrast)
    e = v[:,1]-v[:,3]
    lower = np.max(-guard-e[:2])
    upper = np.min(guard-e[:2])
    if lower > upper or np.max(np.abs(v[:2,0]-v[:2,2]))>hf_bin:
        return np.inf, None
    scale = np.clip(-np.mean(e[2:]),lower,upper)
    return np.linalg.norm(e[2:]+scale),scale

grid = np.linspace(-150,34,1841)
best = grid[np.argmin([trial(x)[0] for x in grid])]
for step in (.15,.009,.0005,.00003):
    grid = np.linspace(best-step,best+step,51)
    best = grid[np.argmin([trial(x)[0] for x in grid])]
metric,scale = trial(best)
p=parameter_triplet(best,scale)
v=peaks(cells,best)
e=v[:,1]+scale-v[:,3]
assert np.max(np.abs(e[:2])) <= guard+1e-8
assert metric < np.linalg.norm(s['calibration_errors_db']['B'][2:])
s['discrete_selection'] = 'B'
s['selected'] = 'R'
s['parameters']['R'] = p
s['calibration_errors_db']['R'] = e.tolist()
s['feasible'] = ['B','R']
replay.write_json(HERE/'selection.json',s)
print(p,e)
