#!/usr/bin/env python3
"""Run a report-selected Oculus case with its exact frozen nine-field dispatch on NVIDIA CUDA."""

import argparse
import json
from pathlib import Path
import sys

CASES = ("hf-0deg", "lf-15deg", "lf-30deg")


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=CASES)
    p.add_argument("dispatch", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--executable", type=Path, required=True)
    p.add_argument(
        "--support", type=Path, default=root.parents[1] / "report-cuda/scripts/support"
    )
    p.add_argument("--near", type=float, nargs=2, required=True)
    p.add_argument("--far", type=float, nargs=2, required=True)
    o = p.parse_args()
    sys.path.insert(0, str(o.support.resolve()))
    import calibrate as core
    import check_backend
    import numpy as np

    assert 0 <= o.near[0] < o.near[1] < o.far[0] < o.far[1]
    core.GATES.update(rod=tuple(o.near), wall=tuple(o.far))
    if (o.output / "samples.npz").exists():
        p.error("fresh output directory required")
    # This argument labels the two original instrument modes in the retained CUDA helper.
    # The production kernel receives only the nine fields in the frozen dispatch.
    helper_mode = o.case[:2] + "-15deg"
    sys.argv = [
        "check_backend.py",
        "cuda",
        helper_mode,
        str(o.dispatch),
        str(o.output),
        "--executable",
        str(o.executable),
    ]
    check_backend.main()
    rec = json.loads((o.output / "run.json").read_text())
    rec["case"] = o.case
    rec["fitting_data"] = "Fixed-source candidate selection uses HF 0 degrees and LF +15 degrees. LF +30 degrees is withheld."
    rec["range_gates_m"] = {k: list(v) for k, v in core.GATES.items()}
    rec["frozen_input_parameters"] = core.read_settings(o.dispatch)
    core.write_json(o.output / "run.json", rec)
    with np.load(o.output / "samples.npz") as z:
        assert len(np.unique(z["frame_indices"])) == 100
        mean = np.mean(np.abs(z["central_complex"][:, 0].astype(np.complex128)), axis=0)
        peaks = core.gate_peaks(mean, z["range_m"])
        bg = (z["range_m"] >= 0.80) & (z["range_m"] <= 1.20)
        assert np.any(bg)
        background = float(np.median(mean[bg]))
        assert background > 0
        bg_db = float(20 * np.log10(background))
        metrics = {
            "case": o.case,
            "peaks": peaks,
            "peak_gates_m": rec["range_gates_m"],
            "background_gate_m": [0.8, 1.2],
            "background_bins": int(bg.sum()),
            "background_median_of_100ping_mean_magnitude": background,
            "background_db": bg_db,
            "peak_minus_background_db": {k: v["db"] - bg_db for k, v in peaks.items()},
        }
        core.write_json(o.output / "metrics.json", metrics)
    assert peaks == rec["peaks"]
    print(o.case, rec["data_sha256"], peaks, flush=True)


if __name__ == "__main__":
    main()
