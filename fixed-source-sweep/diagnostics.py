"""Sensitivity checks on the original calibration window and on the known LF30 record."""
import numpy as np
from sweep import HERE, CASES, FIT_BLOCKS, inputs, peaks, parameter_triplet, replay


def optimize(objective):
    xs=np.linspace(-150,34,1841)
    center=xs[np.argmin([objective(x)[0] for x in xs])]
    for radius in (.15,.006,.0004,.00002):
        xs=np.linspace(center-radius,center+radius,51)
        center=xs[np.argmin([objective(x)[0] for x in xs])]
    loss,shift=objective(center)
    return center,shift,float(loss)


def analyze(mode):
    train_blocks=(0,) if mode=='original_hf_guard' else FIT_BLOCKS
    train=sum([inputs(case,0,train_blocks) for case in CASES[:2]],[])
    valid=inputs(CASES[2],100,(1,))
    cells=train if mode=='original_hf_guard' else train+valid
    if mode=='hf_only':
        cells=train[:2]
    def objective(x):
        vals=peaks(cells,x)
        error=vals[:,1]-vals[:,3]
        if np.max(np.abs(vals[:2,0]-vals[:2,2])) > np.diff(train[0][2])[0]+1e-7:
            return np.inf,None
        if mode=='hf_only':
            shift=-error.mean()
            return float(np.linalg.norm(error+shift)),shift
        if mode=='original_hf_guard':
            lo,hi=max(-3-error[:2]),min(3-error[:2])
            if lo>hi:return np.inf,None
            shift=np.clip(-error[2:4].mean(),lo,hi)
            return float(np.linalg.norm(error[2:4]+shift)),shift
        if mode=='validation_match':
            shift=-error[4:].mean()
            return float(np.linalg.norm(error[4:]+shift)),shift
        shift=-(error.min()+error.max())/2
        return float(np.abs(error+shift).max()),shift
    x,shift,loss=optimize(objective)
    vals=peaks(train+valid,x)
    return dict(parameters=parameter_triplet(x,shift),loss=loss,
                errors_db=(vals[:,1]+shift-vals[:,3]).tolist())
if __name__=='__main__':
    result={k:analyze(k) for k in ('original_hf_guard','hf_only','all_six_minimax','validation_match')}
    replay.write_json(HERE/'diagnostics.json',result)
    for k,v in result.items():print(k,np.round(v['errors_db'],3))
