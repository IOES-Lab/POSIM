#!/usr/bin/env python3
"""Check raw CUDA samples against the calibrated report worlds, ray inputs, axes and reported peak levels."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

CASES = ("hf-0deg", "lf-15deg", "lf-30deg")
PIN = "e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba"


def digest(path):
    with path.open("rb") as s:
        return hashlib.file_digest(s, "sha256").hexdigest()


def verify_cuda(case, report, results):
    data = results / case
    run = json.loads((data / "run.json").read_text())
    d = report / "inputs" / case / "diagnostic"
    flds = (
        "input.txt",
        "depth.bin",
        "normal.bin",
        "reflectivity.bin",
        "ranges.bin",
        "receiver.bin",
        "window.bin",
        "elevation.bin",
        "matrix.bin",
    )
    input_sha = {f: digest(d / f) for f in flds}
    assert run["input_sha256"] == input_sha
    proof_path = report / "proofs" / f"{case}-inputs.json"
    metal_proof = json.loads(proof_path.read_text())
    assert metal_proof["actual_kernel_input_sha256"] == input_sha
    metal_dir = report / "results" / case
    metal_run = json.loads((metal_dir / "run.json").read_text())
    assert (
        metal_run["adapter"] == "Apple M3 Max" and metal_run["backend"] == "WGPU Metal"
    )
    assert metal_run["source_revision"] == PIN and metal_run["frames"] == 200
    assert metal_run["samples_sha256"] == digest(metal_dir / "samples.npz")
    assert run["case"] == case and run["source_revision"] == PIN
    assert "Quadro RTX 3000" in run["adapter"] and run["pings"] == 100
    settings = dict(line.split() for line in (d / "input.txt").read_text().splitlines())
    assert settings == run["frozen_input_parameters"] and settings["randomize"] == "1"
    calibration_path = report / "calibration.json"
    calibration = json.loads(calibration_path.read_text())
    assert calibration["fit_case"] == "hf-0deg"
    assert float(settings["source_level"]) == calibration["source_levels_db"][case[:2]]
    assert (
        float(settings["gain_v120"])
        == calibration["sensor_gain"]
        == metal_proof["sensor_gain"]
    )
    ids = report / "captures" / case / "diagnostic" / "material-id.u8"
    assert digest(ids) == metal_proof["material_id_sha256"]
    expected = np.array(
        [0, calibration["rod_reflectivity"], calibration["wall_reflectivity"]],
        dtype="<f4",
    )
    np.testing.assert_array_equal(
        np.fromfile(d / "reflectivity.bin", "<f4"), expected[np.fromfile(ids, "u1")]
    )
    assert digest(data / "samples.npz") == run["data_sha256"]
    with np.load(data / "samples.npz", allow_pickle=False) as z, np.load(
        metal_dir / "samples.npz", allow_pickle=False
    ) as metal:
        c = z["central_complex"]
        r = z["range_m"]
        nb = int(settings["beams"])
        nr = int(settings["frequencies"])
        assert c.shape == (100, 2, nr) and c.dtype == np.complex64
        np.testing.assert_array_equal(z["frame_indices"], np.arange(100))
        np.testing.assert_array_equal(r, np.fromfile(d / "ranges.bin", "<f4"))
        np.testing.assert_array_equal(
            z["receiver_rad"], np.fromfile(d / "receiver.bin", "<f4")
        )
        np.testing.assert_array_equal(z["center_beam_ids"], [127, 128])
        np.testing.assert_array_equal(metal["range_m"], r)
        np.testing.assert_array_equal(metal["receiver_rad"], z["receiver_rad"])
        np.testing.assert_array_equal(metal["center_beam_ids"], z["center_beam_ids"])
        assert metal["central_complex"].shape == (200, 2, nr)
        np.testing.assert_array_equal(
            metal["full_reference_frame"][127:129], metal["central_complex"][3]
        )
        np.testing.assert_array_equal(z["full_reference_frame"][127:129], c[3])
        assert z["full_reference_frame"].shape == (nb, nr) and z[
            "mean_power_all_pings"
        ].shape == (nb, nr)
        assert all(
            np.isfinite(v).all()
            for v in (c, z["full_reference_frame"], z["mean_power_all_pings"])
        )
        np.testing.assert_allclose(
            z["mean_power_all_pings"][127:129],
            np.mean(np.abs(c.astype(np.complex128)) ** 2, axis=0),
            rtol=3e-14,
        )
        assert len({hashlib.sha256(x.tobytes()).digest() for x in c}) == 100
        profile = np.mean(np.abs(c[:, 0].astype(np.complex128)), axis=0)
        met = json.loads((data / "metrics.json").read_text())
        gates = {
            "rod": [0.50, 0.62] if case == "lf-30deg" else [0.45, 0.56],
            "wall": [1.54, 1.68],
        }
        assert gates == run["range_gates_m"] == met["peak_gates_m"]
        for name, (lo, hi) in gates.items():
            idx = np.flatnonzero((r >= lo) & (r <= hi))
            k = idx[np.argmax(profile[idx])]
            peak = met["peaks"][name]
            assert k == peak["index"] and r[k] == peak["range_m"]
            np.testing.assert_allclose(
                [profile[k], 20 * np.log10(profile[k])],
                [peak["mean_amplitude"], peak["db"]],
                rtol=1e-12,
            )
        bg = np.median(profile[(r >= 0.80) & (r <= 1.20)])
        np.testing.assert_allclose(
            [bg, 20 * np.log10(bg)],
            [met["background_median_of_100ping_mean_magnitude"], met["background_db"]],
            rtol=1e-12,
        )
        arr = np.loadtxt(data / "mean-amplitude-profile.csv", delimiter=",", skiprows=1)
        np.testing.assert_array_equal(arr, np.column_stack((r, profile)))
    with (data / "pings.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert [int(row["frame_index"]) for row in rows] == list(range(100))
    times = [
        (int(row["unix_second_before_compute"]), int(row["unix_second_after_compute"]))
        for row in rows
    ]
    assert all(a <= b for a, b in times) and all(
        a[1] < b[0] for a, b in zip(times, times[1:])
    )
    return {
        "case": case,
        "source_revision": PIN,
        "cuda_adapter": run["adapter"],
        "hf_only_calibration_sha256": digest(calibration_path),
        "material_mask_sha256": digest(ids),
        "input_sha256": input_sha,
        "cuda_samples_sha256": run["data_sha256"],
        "pings": 100,
        "unique_two_central_beam_returns": 100,
        "metal_adapter": metal_run["adapter"],
        "metal_samples_sha256": metal_run["samples_sha256"],
        "metal_materialized_input_proof_sha256": digest(proof_path),
        "cross_backend_equal_input_files": len(flds),
        "cuda_executable_sha256": run["executable_sha256"],
        "metal_executable_sha256": metal_run["executable_sha256"],
        "cuda_exact_seed_seconds": sum(a == b for a, b in times),
        "earliest_cuda_seed_second": times[0][0],
        "latest_cuda_seed_second": times[-1][1],
    }


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=root)
    p.add_argument("--report", type=Path, default=root.parent / "report-cases")
    p.add_argument("--case", choices=CASES)
    o = p.parse_args()
    records = [
        verify_cuda(c, o.report, o.results) for c in ((o.case,) if o.case else CASES)
    ]
    times = sorted(
        (v["earliest_cuda_seed_second"], v["latest_cuda_seed_second"]) for v in records
    )
    assert all(a[1] < b[0] for a, b in zip(times, times[1:]))
    print(json.dumps(records, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
