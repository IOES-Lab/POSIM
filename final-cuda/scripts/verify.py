"""Verify transferred CUDA results and bootstrap gate maxima against frozen Metal output."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


CASES = ("hf-0deg", "lf-15deg", "lf-30deg")
PIN = "e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba"
INPUTS = (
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


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text())


def gate_range(case):
    return {
        "rod": (0.5, 0.62) if case == "lf-30deg" else (0.45, 0.56),
        "wall": (1.54, 1.68),
    }


def calculate_peaks(case, ranges, cuda, metal):
    rng = np.random.default_rng(120)
    weights = [
        rng.multinomial(100, np.full(100, 0.01), size=2000) for _ in (cuda, metal)
    ]
    rows = []
    for name, (lo, hi) in gate_range(case).items():
        select = (ranges >= lo) & (ranges <= hi)
        row = dict(case=case, echo_gate=name, gate_low_m=lo, gate_high_m=hi)
        samples = []
        for label, magnitudes, draw in zip(("cuda", "metal"), (cuda, metal), weights):
            values = magnitudes[:, select]
            profile = values.mean(axis=0)
            peak = profile.argmax()
            assert profile[peak] > 0
            row[label + "_peak_range_m"] = float(ranges[select][peak])
            row[label + "_peak_db"] = float(20 * np.log10(profile[peak]))
            simulated = 20 * np.log10((draw @ values / len(values)).max(axis=1))
            row[label + "_bootstrap_db_p025"], row[label + "_bootstrap_db_p975"] = (
                np.quantile(simulated, [0.025, 0.975]).tolist()
            )
            samples.append(simulated)
        row["cuda_minus_metal_db"] = row["cuda_peak_db"] - row["metal_peak_db"]
        row["difference_db_p025"], row["difference_db_p975"] = np.quantile(
            samples[0] - samples[1], [0.025, 0.975]
        ).tolist()
        rows.append(row)
    return rows


def verify(root, selected, case):
    cuda = root / case
    metal = selected / "two-mode-replays" / "effective_lf_source" / case
    run = read(cuda / "run.json")
    receipt = read(metal / "receipt.json")
    assert (
        run["case"] == case
        and run["backend"] == "cuda"
        and "Quadro RTX 3000" in run["adapter"]
    )
    assert run["pings"] == run["distinct_central_complex_frames"] == 100
    assert receipt["adapter"] == "Apple M3 Max" and receipt["frames"] == 200
    assert run["source_revision"] == receipt["source_revision"] == PIN
    assert sha(cuda / "samples.npz") == run["data_sha256"]
    assert sha(metal / "samples.npz") == receipt["samples_sha256"]
    inp = metal / "input"
    hashes = {name: sha(inp / name) for name in INPUTS}
    assert (
        hashes
        == run["input_sha256"]
        == {name: receipt[f"{name}_sha256"] for name in INPUTS}
    )
    fitted = read(selected / "two-mode-fits.json")["effective_lf_source"]["settings"]
    cfg = dict(line.split() for line in (inp / "input.txt").read_text().splitlines())
    assert run["frozen_input_parameters"] == cfg
    assert float(cfg["gain_v120"]) == float(np.float32(fitted["sensor_gain"]))
    assert float(cfg["source_level"]) == float(
        np.float32(fitted[case[:2] + "_source_level_db"])
    )
    mu = np.fromfile(inp / "reflectivity.bin", "<f4")
    np.testing.assert_array_equal(
        np.unique(mu),
        np.array([fitted["rod_reflectivity"], fitted["wall_reflectivity"]], "<f4"),
    )
    with np.load(cuda / "samples.npz", allow_pickle=False) as z, np.load(
        metal / "samples.npz", allow_pickle=False
    ) as w:
        centers = z["central_complex"]
        n = int(cfg["frequencies"])
        assert centers.shape == (100, 2, n) and centers.dtype == np.complex64
        assert w["central_complex"].shape == (200, 2, n)
        ranges = z["range_m"]
        np.testing.assert_array_equal(ranges, np.fromfile(inp / "ranges.bin", "<f4"))
        np.testing.assert_array_equal(
            z["receiver_rad"], np.fromfile(inp / "receiver.bin", "<f4")
        )
        for key in ("range_m", "receiver_rad", "center_beam_ids"):
            np.testing.assert_array_equal(z[key], w[key])
        np.testing.assert_array_equal(z["center_beam_ids"], [127, 128])
        np.testing.assert_array_equal(z["frame_indices"], np.arange(100))
        np.testing.assert_array_equal(w["frame_indices"], np.arange(200))
        assert len({hashlib.sha256(a.tobytes()).digest() for a in centers}) == 100
        assert (
            z["full_reference_frame"].shape
            == z["mean_power_all_pings"].shape
            == (256, n)
        )
        assert (
            np.isfinite(z["full_reference_frame"]).all()
            and np.isfinite(z["mean_power_all_pings"]).all()
        )
        assert np.isfinite(w["central_complex"]).all()
        np.testing.assert_array_equal(z["full_reference_frame"][127:129], centers[3])
        np.testing.assert_allclose(
            z["mean_power_all_pings"][127:129],
            np.mean(np.abs(centers.astype(np.complex128)) ** 2, axis=0),
            rtol=3e-14,
        )
        c = np.abs(centers[:, 0].astype(np.complex128))
        m = np.abs(w["central_complex"][100:, 0].astype(np.complex128))
        rows = calculate_peaks(case, ranges, c, m)
        native_csv = np.loadtxt(
            cuda / "mean-amplitude-profile.csv", delimiter=",", skiprows=1
        )
        np.testing.assert_array_equal(
            native_csv, np.column_stack((ranges, c.mean(axis=0)))
        )
    stats = read(cuda / "metrics.json")
    with (selected / "peaks.csv").open() as stream:
        measured = {
            p["target"]: p
            for p in csv.DictReader(stream)
            if p["case"] == case
            and p["source"] == "Oculus"
            and (p["first_ping"], p["last_ping"]) == ("0", "99")
        }
    assert set(measured) == {"rod", "wall"}
    for row in rows:
        actual = stats["peaks"][row["echo_gate"]]
        assert row["cuda_peak_range_m"] == actual["range_m"]
        np.testing.assert_allclose(row["cuda_peak_db"], actual["db"], atol=1e-12)
        target = measured[row["echo_gate"]]
        assert (float(target["gate_min_m"]), float(target["gate_max_m"])) == (
            row["gate_low_m"],
            row["gate_high_m"],
        )
        row["oculus_peak_range_m"] = float(target["range_m"])
        row["oculus_peak_db"] = float(target["level_db"])
        for label in ("cuda", "metal"):
            row[label + "_minus_oculus_db"] = (
                row[label + "_peak_db"] - row["oculus_peak_db"]
            )
            row[label + "_minus_oculus_mm"] = 1000 * (
                row[label + "_peak_range_m"] - row["oculus_peak_range_m"]
            )
    with (cuda / "pings.csv").open() as stream:
        pings = list(csv.DictReader(stream))
    assert [int(p["frame_index"]) for p in pings] == list(range(100))
    times = [
        (int(p["unix_second_before_compute"]), int(p["unix_second_after_compute"]))
        for p in pings
    ]
    assert all(a <= b for a, b in times) and all(
        t[1] < u[0] for t, u in zip(times, times[1:])
    )
    result = {
        "case": case,
        "source_revision": PIN,
        "cuda_adapter": run["adapter"],
        "metal_adapter": receipt["adapter"],
        "cuda_executable_sha256": run["executable_sha256"],
        "metal_executable_sha256": receipt["executable_sha256"],
        "cuda_samples_sha256": run["data_sha256"],
        "metal_samples_sha256": receipt["samples_sha256"],
        "calibrated_settings": fitted,
        "actual_float32_source_level_db": float(cfg["source_level"]),
        "matching_cuda_metal_input_sha256": hashes,
        "matching_files": len(hashes),
        "independent_cuda_pings": len(times),
        "exact_cuda_seed_seconds": sum(a == b for a, b in times),
        "first_seed_second": times[0][0],
        "last_seed_second": times[-1][1],
        "metal_comparison_frames": [100, 199],
        "receiver": 127,
    }
    return result, rows


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=root)
    parser.add_argument("--selected", type=Path, default=root.parent / "selected")
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    cases = (args.case,) if args.case else CASES
    receipts, rows = [], []
    for case in cases:
        check, peaks = verify(args.results, args.selected, case)
        receipts.append(check)
        rows.extend(peaks)
    assert all(
        a["last_seed_second"] < b["first_seed_second"]
        for a, b in zip(receipts, receipts[1:])
    )
    if args.write:
        if args.case:
            parser.error("--write requires all cases")
        (args.results / "verification.json").write_text(
            json.dumps(receipts, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
        with (args.results / "gate-summary.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    for row in rows:
        print(
            row["case"],
            row["echo_gate"],
            row["cuda_peak_range_m"],
            row["cuda_peak_db"],
            row["metal_peak_db"],
        )


if __name__ == "__main__":
    main()
