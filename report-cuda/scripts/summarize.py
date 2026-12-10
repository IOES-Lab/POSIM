"""Summarize the lower center beam on the recorded instrument range grid."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from verify import CASES


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=root)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for case in CASES:
        output = args.results / case
        metrics = json.loads((output / "metrics.json").read_text())
        with np.load(output / "samples.npz", allow_pickle=False) as arrays:
            ping = np.abs(arrays["central_complex"][:, 0].astype(np.complex128))
            ranges = arrays["range_m"]
        n = len(ping)
        bootstrap = np.random.default_rng(120).multinomial(
            n, np.full(n, 1 / n), size=2000
        )
        for echo, (low, high) in metrics["peak_gates_m"].items():
            selected = (ranges >= low) & (ranges <= high)
            mean_level = bootstrap @ ping[:, selected] / n
            low_db, high_db = np.quantile(
                20 * np.log10(mean_level.max(axis=1)), [0.025, 0.975]
            )
            peak = metrics["peaks"][echo]
            rows.append(
                {
                    "case": case,
                    "backend": "CUDA",
                    "pings": n,
                    "beam_zero_based": 127,
                    "echo_gate": echo,
                    "gate_low_m": low,
                    "gate_high_m": high,
                    "peak_range_m": peak["range_m"],
                    "peak_mean_amplitude": peak["mean_amplitude"],
                    "peak_relative_db": peak["db"],
                    "bootstrap_peak_db_p025": low_db,
                    "bootstrap_peak_db_p975": high_db,
                    "background_relative_db": metrics["background_db"],
                    "peak_minus_background_db": metrics["peak_minus_background_db"][
                        echo
                    ],
                }
            )
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
