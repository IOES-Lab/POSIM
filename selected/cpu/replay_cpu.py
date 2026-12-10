"""Apply the three frozen report dispatches to the deterministic CPU backend on macOS."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/"report-cases/scripts"))
import replay

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("executable", type=Path)
    exe = cli.parse_args().executable.resolve()
    assert subprocess.check_output([exe,"--commit"],text=True).strip()==replay.PIN
    hardware = subprocess.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip()
    scores = []
    for case in ("hf-0deg","lf-15deg","lf-30deg"):
        source = ROOT/"report-cases/inputs"/case/"diagnostic"
        dest = HERE/case
        dest.mkdir(exist_ok=True)
        with TemporaryDirectory() as tmp:
            raw = Path(tmp)/"raw"
            run = subprocess.run([exe,"cpu",source,raw,"4"],text=True,stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT,check=True)
            assert "backend cpu" in run.stdout and "completed_pings 4" in run.stdout
            (dest/"kernel.log").write_text(run.stdout)
            axis = np.fromfile(source/"ranges.bin","<f4")
            centers = np.fromfile(raw/"central.cf32","<c8").reshape(4,2,-1)
            ref = np.fromfile(raw/"reference-frame.cf32","<c8").reshape(256,-1)
            assert np.isfinite(ref).all()
            np.testing.assert_array_equal(centers,np.broadcast_to(ref[127:129],centers.shape))
            power = np.fromfile(raw/"mean-power.f64","<f8").reshape(ref.shape)
            np.testing.assert_allclose(power, np.abs(ref.astype(np.complex128))**2,rtol=1e-13)
            np.savez_compressed(dest/"samples.npz",reference_frame_index=3,full_reference_frame=ref,
                                central_complex=centers,range_m=axis,receiver_rad=np.fromfile(source/"receiver.bin","<f4"))
            shutil.copyfile(raw/"pings.csv",dest/"pings.csv")
        profile = np.abs(centers[0,0].astype(np.complex128))
        peaks = ROOT/"report-measurements"/f"{case}-peaks.csv"
        for row in csv.DictReader(peaks.open()):
            idx = np.flatnonzero((axis>=float(row["gate_min_m"])) & (axis<=float(row["gate_max_m"])))
            i = idx[np.argmax(profile[idx])]
            scores.append(dict(case=case,target=row["target"],range_m=float(axis[i]),level_db=20*np.log10(profile[i])))
        replay.write_json(dest/"receipt.json",dict(source=replay.PIN,adapter=hardware,backend="simplified CPU",
                          matched_frame_indices=[0,1,2,3],input_sha256={f:replay.digest(source/f) for f in replay.FIELDS}))
    with (HERE/"peaks.csv").open("w",newline="") as fh:
        writer=csv.DictWriter(fh,scores[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(scores)

if __name__=="__main__":
    main()
