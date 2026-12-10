"""Validate three fixed-source CUDA replays and score LF +30° against Oculus pings 100–199."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

CASES = ("hf-0deg", "lf-15deg", "lf-30deg")
FILES = (
    "input.txt",
    "depth.bin",
    "normal.bin",
    "reflectivity.bin",
    "window.bin",
    "matrix.bin",
    "elevation.bin",
    "receiver.bin",
    "ranges.bin",
)
PIN = "e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_case(root, inp, case, measured, original):
    output = root / case
    run = json.loads((output / "run.json").read_text())
    assert run["case"] == case and run["source_revision"] == PIN
    assert run["backend"] == "cuda" and "Quadro RTX 3000" in run["adapter"]
    assert run["pings"] == run["distinct_central_complex_frames"] == 100
    assert run["disjoint_seed_intervals"] and run["data_sha256"] == digest(
        output / "samples.npz"
    )
    hashes = {n: digest(inp / n) for n in FILES}
    assert run["input_sha256"] == hashes
    metal = json.loads((inp.parent / "receipt.json").read_text())
    assert metal["inputs"] == hashes and metal["source_revision"] == PIN
    assert metal["adapter"] == "Apple M3 Max" and metal["samples_sha256"] == digest(
        inp.parent / "samples.npz"
    )
    fields = dict(line.split() for line in (inp / "input.txt").read_text().splitlines())
    baseline = (original / case / "input" / "input.txt").read_text().splitlines()

    def field_line(lines):
        return [ln for ln in lines if ln.startswith("source_level ")]

    assert field_line((inp / "input.txt").read_text().splitlines()) == field_line(
        baseline
    )
    assert len(field_line(baseline)) == 1
    assert fields == run["frozen_input_parameters"] and fields["randomize"] == "1"
    with (output / "pings.csv").open() as stream:
        pings = list(csv.DictReader(stream))
    assert [int(p["frame_index"]) for p in pings] == list(range(100))
    times = [
        (int(p["unix_second_before_compute"]), int(p["unix_second_after_compute"]))
        for p in pings
    ]
    assert all(a <= b for a, b in times) and all(
        a[1] < b[0] for a, b in zip(times, times[1:])
    )
    with np.load(output / "samples.npz", allow_pickle=False) as z:
        c = z["central_complex"]
        n = int(fields["frequencies"])
        nb = int(fields["beams"])
        assert (
            c.shape == (100, 2, n) and c.dtype == np.complex64 and np.isfinite(c).all()
        )
        assert len({hashlib.sha256(a.tobytes()).digest() for a in c}) == 100
        np.testing.assert_array_equal(z["frame_indices"], np.arange(100))
        np.testing.assert_array_equal(z["center_beam_ids"], [127, 128])
        r = z["range_m"]
        np.testing.assert_array_equal(r, np.fromfile(inp / "ranges.bin", "<f4"))
        np.testing.assert_array_equal(
            z["receiver_rad"], np.fromfile(inp / "receiver.bin", "<f4")
        )
        ref = z["full_reference_frame"]
        power = z["mean_power_all_pings"]
        assert (
            ref.shape == power.shape == (nb, n)
            and np.isfinite(ref).all()
            and np.isfinite(power).all()
        )
        np.testing.assert_array_equal(ref[127:129], c[3])
        np.testing.assert_allclose(
            power[127:129],
            np.mean(np.abs(c.astype(np.complex128)) ** 2, axis=0),
            rtol=3e-14,
        )
        y = np.abs(c[:, 0].astype(np.complex128))
    profile = y.mean(axis=0)
    np.testing.assert_array_equal(
        np.loadtxt(output / "mean-amplitude-profile.csv", delimiter=",", skiprows=1),
        np.column_stack([r, profile]),
    )
    assert float(fields["source_level"]) == float(
        np.float32(170 if case == "hf-0deg" else 170.7472633459046)
    )
    gates = {
        "rod": (0.5, 0.62) if case == "lf-30deg" else (0.45, 0.56),
        "wall": (1.54, 1.68),
    }
    metrics = json.loads((output / "metrics.json").read_text())
    bg = (r >= 0.8) & (r <= 1.2)
    np.testing.assert_allclose(
        metrics["background_db"], 20 * np.log10(np.median(profile[bg])), atol=1e-12
    )
    rng = np.random.default_rng(120)
    weights = rng.multinomial(100, np.full(100, 0.01), size=2000)
    rows = []
    for echo, (lo, hi) in gates.items():
        mask = (r >= lo) & (r <= hi)
        k = np.flatnonzero(mask)[profile[mask].argmax()]
        db = 20 * np.log10(profile[k])
        bounds = np.quantile(
            20 * np.log10((weights @ y[:, mask] / 100).max(axis=1)), [0.025, 0.975]
        )
        saved = metrics["peaks"][echo]
        assert saved["index"] == k and saved["range_m"] == r[k]
        np.testing.assert_allclose(saved["db"], db, atol=1e-12)
        row = {
            "case": case,
            "peak": echo,
            "gate_low_m": lo,
            "gate_high_m": hi,
            "cuda_range_m": float(r[k]),
            "cuda_db": float(db),
            "cuda_db_bootstrap_p025": float(bounds[0]),
            "cuda_db_bootstrap_p975": float(bounds[1]),
        }
        if case == "lf-30deg":
            mr, amp = measured["range_m"], measured["mean_code"]
            bins = np.flatnonzero((mr >= lo) & (mr <= hi))
            best = bins[amp[bins].argmax()]
            md = float(20 * np.log10(amp[best]))
            row.update(
                oculus_first_ping=100,
                oculus_last_ping=199,
                oculus_range_m=float(mr[best]),
                oculus_db=md,
                cuda_minus_oculus_mm=1000 * (float(r[k]) - mr[best]),
                cuda_minus_oculus_db=float(db) - md,
            )
        rows.append(row)
    return {
        "case": case,
        "input_files_sha256": hashes,
        "matching_metal_inputs": 9,
        "metal_samples_sha256": metal["samples_sha256"],
        "cuda_samples_sha256": run["data_sha256"],
        "source_revision": PIN,
        "executable_sha256": run["executable_sha256"],
        "adapter": run["adapter"],
        "gpu_source_level_db": float(fields["source_level"]),
        "gpu_sensor_gain": float(fields["gain_v120"]),
        "material_reflectivity": np.unique(
            np.fromfile(inp / "reflectivity.bin", "<f4")
        ).tolist(),
        "unique_central_frames": 100,
        "distinct_seed_intervals": len(times),
        "exact_seed_seconds": sum(a == b for a, b in times),
        "earliest_seed_second": times[0][0],
        "latest_seed_second": times[-1][1],
    }, rows


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", choices=["B", "R"], default="R")
    p.add_argument("--case", choices=CASES)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    cal = root.parents[1]
    candidate = a.candidate
    result = root / candidate
    selection_file = root.parent / "selection.json"
    settings = json.loads(selection_file.read_text())["parameters"][candidate]
    measured_file = cal / "frequency-check/measurements/lf-30deg-profile-100-199.csv"
    measured = np.genfromtxt(measured_file, delimiter=",", names=True)
    assert len(measured) == 400 and np.all(np.diff(measured["range_m"]) > 0)
    records, rows = [], []
    cases = (a.case,) if a.case else (CASES if candidate == "R" else ("lf-30deg",))
    for case in cases:
        inp = root.parent / "metal" / candidate / case / "input"
        rec, peaks = checked_case(
            result,
            inp,
            case,
            measured,
            cal / "selected/two-mode-replays/effective_lf_source",
        )
        mask = np.fromfile(
            cal / "report-cases/captures" / case / "diagnostic/material-id.u8", "u1"
        )
        np.testing.assert_array_equal(
            np.fromfile(inp / "reflectivity.bin", "<f4"),
            np.array(
                [0, settings["rod_reflectivity"], settings["wall_reflectivity"]], "<f4"
            )[mask],
        )
        assert rec["gpu_sensor_gain"] == float(np.float32(settings["sensor_gain"]))
        records.append(rec)
        rows.extend(peaks)
    by_time = sorted(records, key=lambda rec: rec["earliest_seed_second"])
    assert all(
        left["latest_seed_second"] < right["earliest_seed_second"]
        for left, right in zip(by_time, by_time[1:])
    )
    if a.write:
        if a.case:
            p.error("--write requires all recorded cases for this candidate")
        assert all(
            rec["gpu_sensor_gain"] == records[0]["gpu_sensor_gain"]
            and rec["material_reflectivity"] == records[0]["material_reflectivity"]
            for rec in records
        )
        (result / "verification.json").write_text(
            json.dumps(
                {
                    "cases": records,
                    "candidate": candidate,
                    "selection_sha256": digest(selection_file),
                    "oculus_lf30_profile_100_199_sha256": digest(measured_file),
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )
        with (result / "gate-peaks.csv").open("w", newline="") as fs:
            writer = csv.DictWriter(fs, fieldnames=list(rows[-1]))
            writer.writeheader()
            writer.writerows(rows)
    for row in rows:
        print(json.dumps(row, allow_nan=False))


if __name__ == "__main__":
    main()
