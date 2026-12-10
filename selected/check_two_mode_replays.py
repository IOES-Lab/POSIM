"""Replay each two-mode fit in the production kernel and check the predicted peak levels."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
CASES = HERE.parent / "report-cases"
sys.path.insert(0, str(CASES / "scripts"))
import replay
from profile import measures

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    solutions = json.loads((HERE / "two-mode-fits.json").read_text())
    checked = []
    for variant, solution in solutions.items():
        s = solution["settings"]
        for case in ("hf-0deg", "lf-15deg", "lf-30deg"):
            dest = HERE / "two-mode-replays" / variant / case
            inp = dest / "input"
            replay.materialize(case, CASES, inp, s["rod_reflectivity"], s["wall_reflectivity"], s["sensor_gain"])
            source_level = s["hf_source_level_db"] if case == "hf-0deg" else s["lf_source_level_db"]
            settings = inp / "input.txt"
            lines = settings.read_text().splitlines()
            assert sum(row.startswith("source_level ") for row in lines) == 1
            settings.write_text("\n".join(f"source_level {float(np.float32(source_level)):.17g}"
                                           if row.startswith("source_level ") else row for row in lines) + "\n")
            receipt = replay.replay(args.executable.resolve(), inp, 200, dest, False)
            with np.load(dest / "samples.npz") as run:
                ranges = run["range_m"]
                center = run["central_complex"][:, 0].astype(np.complex128)
            for first in (0,100):
                profile = np.abs(center[first:first+100]).mean(axis=0)
                actual = measures(profile, ranges, case)
                predicted = solution["cases"][f"{case}_frames_{first}_{first+99}"]
                for pred in predicted:
                    found = actual[pred["target"]]
                    difference = found["db"] - pred["level_db"]
                    assert abs(difference) < 0.002 and abs(found["range_m"] - pred["range_m"]) < 1e-7
                    checked.append(dict(fit=variant, case=case, target=pred["target"], first_ping=first,
                                        level_db=found["db"], level_minus_basis_db=difference, range_m=found["range_m"]))
            receipt.update({f"{f}_sha256": replay.digest(inp/f) for f in replay.FIELDS})
            replay.write_json(dest / "receipt.json", receipt)
    replay.write_json(HERE / "two-mode-replay-check.json", checked)

if __name__ == "__main__":
    main()
