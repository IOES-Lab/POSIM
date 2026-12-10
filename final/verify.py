"""Verify final mixed-material outputs on all three native grids against the independent pressure model."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'selected'))
from verify_pressure import LIMIT,reference

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--record-with',type=Path,help='Replay four pings to export the missing full-frame reference')
    exe=cli.parse_args().record_with
    results=[]
    for case in ('hf-0deg','lf-15deg','lf-30deg'):
        run=ROOT/'selected/two-mode-replays/effective_lf_source'/case
        input_dir=run/'input'
        output=HERE/f'{case}-frame3.npz'
        if exe is not None:
            meta=json.loads((run/'receipt.json').read_text())
            assert subprocess.check_output([exe,'--commit'],text=True).strip()==meta['source_revision']
            with TemporaryDirectory() as tmp:
                target=Path(tmp)/'raw'
                proc=subprocess.run([exe,'wgpu',input_dir,target,'4'],check=True,env=dict(os.environ,WGPU_BACKEND='metal'),
                                    text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                assert 'selected adapter: Apple M3 Max' in proc.stdout and 'completed_pings 4' in proc.stdout
                frame=np.fromfile(target/'reference-frame.cf32','<c8').reshape(256,-1)
                with np.load(run/'samples.npz') as z:
                    np.testing.assert_array_equal(frame[127:129],z['central_complex'][3])
                np.savez_compressed(output,complex_pressure=frame,frame=3)
        with np.load(output) as z:
            assert z['frame']==3
            actual=z['complex_pressure']
        expected=reference(input_dir,3)
        assert actual.shape==expected.shape
        e=float(np.linalg.norm(actual-expected)/np.linalg.norm(expected))
        assert e<LIMIT
        results.append(dict(case=case,frame=3,cells=actual.size,relative_complex_l2=e,limit=LIMIT))
    (HERE/'verification.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results)
if __name__=='__main__':
    main()
