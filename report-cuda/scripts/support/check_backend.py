#!/usr/bin/env python3
"""Transfer the frozen Metal calibration to production CPU or CUDA with identical inputs."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import numpy as np
from calibrate import FIELDS, PIN, TRAIN, digest, gate_peaks, read_settings, write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend",choices=["cpu","cuda"])
    parser.add_argument("case",choices=["hf-15deg","lf-15deg"])
    parser.add_argument("dispatch",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--executable",type=Path,required=True)
    opts=parser.parse_args()
    out=opts.output
    out.mkdir(parents=True,exist_ok=True)
    assert subprocess.check_output([opts.executable,"--commit"],text=True).strip()==PIN
    s=read_settings(opts.dispatch)
    assert s["randomize"]=="1" and s["stride"]=="1"
    count=TRAIN if opts.backend=="cuda" else 4
    with tempfile.TemporaryDirectory(prefix="oculus-backend-check-") as base:
        raw=Path(base)/"raw"
        run=subprocess.run([opts.executable,opts.backend,opts.dispatch,raw,str(count)],text=True,
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (out/"kernel.log").write_text(run.stdout)
        run.check_returncode()
        assert f"completed_pings {count}" in run.stdout and f"backend {opts.backend}" in run.stdout
        if opts.backend=="cuda":
            adapter=re.search(r"^adapter (.+)$",run.stdout,re.M).group(1)
            assert "Quadro RTX 3000" in adapter
        else:
            adapter=subprocess.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip()
            assert adapter=="Apple M3 Max"
        nb=int(s["beams"]); nr=int(s["frequencies"])
        center=np.fromfile(raw/"central.cf32","<c8").reshape(count,2,nr)
        ref=np.fromfile(raw/"reference-frame.cf32","<c8").reshape(nb,nr)
        power=np.fromfile(raw/"mean-power.f64","<f8").reshape(nb,nr)
        ranges=np.fromfile(opts.dispatch/"ranges.bin","<f4")
        bearings=np.fromfile(opts.dispatch/"receiver.bin","<f4")
        np.testing.assert_array_equal(ref[127:129],center[3])
        np.testing.assert_allclose(power[127:129],np.mean(np.abs(center.astype(np.complex128))**2,axis=0),rtol=3e-14)
        assert np.isfinite(ref).all() and np.isfinite(power).all()
        unique=len({hashlib.sha256(c.tobytes()).digest() for c in center})
        assert unique==(TRAIN if opts.backend=="cuda" else 1)
        with (raw/"pings.csv").open() as stream:
            rows=list(csv.DictReader(stream))
        assert [int(row["frame_index"]) for row in rows]==list(range(count))
        times=[(int(r["unix_second_before_compute"]),int(r["unix_second_after_compute"])) for r in rows]
        assert all(a<=b for a,b in times)
        if opts.backend=="cuda":
            assert all(x[1]<y[0] for x,y in zip(times,times[1:]))
        else:
            np.testing.assert_array_equal(center, np.broadcast_to(center[0],center.shape))
        np.savez_compressed(out/"samples.npz",central_complex=center,full_reference_frame=ref,
            reference_frame_index=np.int32(3),mean_power_all_pings=power,
            center_beam_ids=np.array([127,128],dtype=np.int32),frame_indices=np.arange(count,dtype=np.int32),
            range_m=ranges,receiver_rad=bearings)
        profile=np.abs(center[:,0].astype(np.complex128)).mean(axis=0)
        peaks=gate_peaks(profile,ranges)
        np.savetxt(out/"mean-amplitude-profile.csv",np.column_stack((ranges,profile)),delimiter=",",
                   header=f"range_m,mean_magnitude_f0_to_{count-1}",comments="")
        shutil.copyfile(raw/"pings.csv",out/"pings.csv")
        info={"case":opts.case,"backend":opts.backend,"adapter":adapter,"pings":count,
            "source_revision":PIN,"executable_sha256":digest(opts.executable),"data_sha256":digest(out/"samples.npz"),
            "input_sha256":{f:digest(opts.dispatch/f) for f in FIELDS},"frames":[0,count-1],
            "distinct_central_complex_frames":unique,"peaks":peaks}
        if opts.backend=="cuda":
            info.update(actual_speckle_seed="time(NULL)",disjoint_seed_intervals=True,
                exact_seed_seconds=sum(a==b for a,b in times),seed_second_min=times[0][0],seed_second_max=times[-1][1])
        write_json(out/"run.json",info)
    print(opts.case,adapter,peaks)


if __name__=="__main__":
    main()
