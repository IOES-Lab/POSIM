#!/usr/bin/env python3
"""Independently check all replay archives against the captured scene and each other."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SHA_FIELDS = ("input.txt", "depth.bin", "normal.bin", "reflectivity.bin", "elevation.bin",
              "receiver.bin", "matrix.bin", "window.bin", "ranges.bin")
CONDITIONS = ("hf-0deg", "lf-15deg", "hf-0deg-acq", "lf-15deg-acq")
PIN = "e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(condition, backend):
    scene = ROOT.parent/"simulation"/"captures"/condition/"diagnostic"
    results = ROOT/"results"/condition
    metadata = json.loads((results/f"{backend}-run.json").read_text())
    assert metadata["backend"] == backend and metadata["source_commit"] == PIN
    assert metadata["input_sha256"] == {name:digest((scene/name).read_bytes()) for name in SHA_FIELDS}
    assert metadata["input_parameters"] == dict(line.split() for line in (scene/"input.txt").read_text().splitlines())
    compact = json.dumps(metadata["input_sha256"], sort_keys=True, separators=(",", ":")).encode()
    sample_count = 1 if backend == "cpu" else 100
    n_beams = metadata["counts"]["beams"]
    n_ranges = metadata["counts"]["range_cells"]
    assert metadata["counts"]["pings"] == sample_count
    filename = results/f"{backend}.npz"
    assert metadata["archive_sha256"] == digest(filename.read_bytes())
    with np.load(filename, allow_pickle=False) as npz:
        assert set(npz.files) == {"central_complex", "mean_power", "range_m", "bearing_rad",
                                 "reference_frame", "central_beam_ids", "frame_indices", "reference_frame_index"}
        assert npz["central_complex"].dtype == np.complex64 and npz["mean_power"].dtype == np.float64
        center = npz["central_complex"]
        reference = npz["reference_frame"]
        power = npz["mean_power"]
        assert reference.shape == power.shape == (n_beams,n_ranges)
        assert center.shape == (sample_count,2,n_ranges)
        assert np.isfinite(reference).all() and np.isfinite(power).all() and np.all(power >= 0)
        assert np.isfinite(center).all()
        beams = [n_beams//2-1, n_beams//2]
        np.testing.assert_array_equal(npz["central_beam_ids"], beams)
        np.testing.assert_array_equal(npz["frame_indices"], np.arange(sample_count))
        np.testing.assert_array_equal(npz["range_m"], np.fromfile(scene/"ranges.bin", "<f4"))
        np.testing.assert_array_equal(npz["bearing_rad"], np.fromfile(scene/"receiver.bin", "<f4"))
        np.testing.assert_allclose(power[beams], np.mean(np.abs(center.astype(np.complex128))**2, axis=0),
                                   rtol=2e-14, atol=0)
        assert len({digest(p.tobytes()) for p in center}) == sample_count
        assert metadata["counts"]["unique_central_complex_frames"] == sample_count
        ref_index = int(npz["reference_frame_index"])
        assert ref_index == (0 if backend == "cpu" else int(metadata["input_parameters"]["frame_index"]))
        np.testing.assert_array_equal(center[ref_index], reference[beams])
        assert digest(reference.tobytes()) == metadata["reference_frame_cf32_sha256"]
        if backend == "wgpu":
            assert reference.tobytes() == (scene/"dispatch-cf32.bin").read_bytes()
    with (results/f"{backend}-pings.csv").open() as stream:
        times = list(csv.DictReader(stream))
    assert [int(r["frame_index"]) for r in times] == list(range(sample_count))
    if backend == "cuda":
        intervals = [(int(row["unix_second_before_compute"]), int(row["unix_second_after_compute"])) for row in times]
        assert all(start <= end for start, end in intervals)
        assert all(a[1] < b[0] for a, b in zip(intervals, intervals[1:]))
        assert "Quadro RTX 3000" in metadata["adapter"]
    return digest(compact)


if __name__ == "__main__":
    for case in CONDITIONS:
        hashes = [verify(case, backend) for backend in ("cpu", "wgpu", "cuda")]
        assert len(set(hashes)) == 1
        print(f"{case}: identical inputs on three backends; 1 CPU, 100 Metal and 100 CUDA pings; "
              f"full Metal frame 3 matches native capture; input SHA-256 {hashes[0]}")
