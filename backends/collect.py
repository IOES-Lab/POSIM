#!/usr/bin/env python3
"""Package retained complex samples, averaged power and a reference frame from one sensor replay."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np

PIN = "e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=["cpu", "wgpu", "cuda"])
    parser.add_argument("dispatch", type=Path)
    parser.add_argument("run", type=Path, help="Directory containing retained binary results")
    parser.add_argument("output", type=Path)
    parser.add_argument("--driver-log", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--host", required=True)
    opts = parser.parse_args()
    scene = opts.dispatch
    record = dict(line.split() for line in (scene/"input.txt").read_text().splitlines() if line.strip())
    nb, nr = int(record["beams"]), int(record["output_ranges"])
    indices = np.arange(opts.count, dtype=np.int32)
    beams = np.arange((nb-1)//2, nb//2+1, dtype=np.int32)
    center = np.fromfile(opts.run/"central.cf32", "<c8").reshape((len(indices),len(beams),nr))
    power = np.fromfile(opts.run/"mean-power.f64", "<f8").reshape((nb,nr))
    frame = np.fromfile(opts.run/"reference-frame.cf32", "<c8").reshape((nb,nr))
    ranges = np.fromfile(scene/"ranges.bin","<f4")
    bearings = np.fromfile(scene/"receiver.bin","<f4")
    assert ranges.shape==(nr,) and np.all(np.diff(ranges)>0)
    assert bearings.shape==(nb,) and np.all(np.diff(bearings)>0)
    assert np.isfinite(center).all() and np.isfinite(frame).all() and np.isfinite(power).all() and np.all(power>=0)
    computed = np.mean(np.abs(center.astype(np.complex128))**2,axis=0)
    np.testing.assert_allclose(power[beams],computed,rtol=2e-14,atol=0)
    captured = int(record["frame_index"]); saved = captured if opts.count>1 else 0
    np.testing.assert_array_equal(center[saved],frame[beams])
    distinct = len({hashlib.sha256(data.tobytes()).hexdigest() for data in center})
    assert distinct==opts.count, f"Only {distinct}/{opts.count} distinct central-beam returns"
    if opts.backend=="wgpu":
        assert digest(opts.run/"reference-frame.cf32")==digest(scene/"dispatch-cf32.bin"), "Metal and live captured complex frame differ"
    times=list(csv.DictReader((opts.run/"pings.csv").open()))
    assert len(times)==opts.count and [int(row["frame_index"]) for row in times]==list(indices)
    if opts.backend=="cuda":
        assert all(int(right["unix_second_before_compute"])>int(left["unix_second_after_compute"]) for left,right in zip(times,times[1:]))
    log=opts.driver_log.read_text()
    assert PIN in log and f"completed_pings {opts.count}" in log
    if opts.backend=="wgpu":
        adapter=re.search(r'\] selected adapter: ([^\r\n]+)',log).group(1)
        assert adapter=="Apple M3 Max"
    elif opts.backend=="cuda":
        adapter=re.search(r'^adapter ([^\r\n]+)',log,re.M).group(1)
        assert 'Quadro RTX 3000' in adapter or 'RTX 5060' in adapter
    else:
        adapter=opts.host
    opts.output.mkdir(parents=True,exist_ok=True)
    path=opts.output/f"{opts.backend}.npz"
    assert not path.exists()
    np.savez_compressed(path,range_m=ranges,bearing_rad=bearings,central_beam_ids=beams,frame_indices=indices,
        central_complex=center,mean_power=power,reference_frame_index=np.int32(saved),reference_frame=frame)
    hashes={name:digest(scene/name) for name in ['input.txt','matrix.bin','depth.bin','normal.bin','reflectivity.bin','ranges.bin','receiver.bin','window.bin','elevation.bin']}
    info={"source_commit":PIN,"scene":scene.parent.name,"host":opts.host,"backend":opts.backend,"adapter":adapter,
        "driver_sha256":digest(opts.binary),"archive_sha256":digest(path),"input_sha256":hashes,
        "counts":{"pings":opts.count,"unique_central_complex_frames":distinct,"beams":nb,"range_cells":nr},
        "reference_frame_index":saved,"reference_frame_cf32_sha256":digest(opts.run/"reference-frame.cf32"),
        "native_dispatch_comparison":opts.backend=="wgpu","input_parameters":record,
        "axis_order":{"central_complex":"ping, center-beam ID, range bin","mean_power":"beam, range bin","reference_frame":"beam, range bin"},
        "range_unit":"m","bearing_unit":"rad","intensity":"simulator complex pressure units, power is mean(abs(pressure)**2) over pings"}
    (opts.output/f"{opts.backend}-run.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")
    shutil.copy2(opts.run/"pings.csv",opts.output/f"{opts.backend}-pings.csv")
    shutil.copy2(opts.driver_log,opts.output/f"{opts.backend}-replay.log")
    with np.load(path,allow_pickle=False) as data:
        np.testing.assert_array_equal(data["reference_frame"],frame)
        np.testing.assert_array_equal(data["central_complex"],center)
        np.testing.assert_array_equal(data["mean_power"],power)
    print(f"{path.name}: {opts.count} unique pings, {len(beams)} central beams, {nr} bins, {adapter}, SHA-256 {info['archive_sha256']}")


if __name__=="__main__":
    main()
