# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
"""Navigation samples survive an interrupted flight and keep their original positions."""

import csv
import os
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples/bluerov2_playground"))

with tempfile.TemporaryDirectory() as work:
    os.chdir(work)
    import control

    params = {
        k: SimpleNamespace(double_value=0.0) for k in ("length", "anchor_N", "wrap", "twist")
    }
    params["twist_warning"] = SimpleNamespace(bool_value=False)
    line = SimpleNamespace(params=params)
    try:
        with ExitStack() as stack:
            stack.callback(control.flush_navigation)
            for i in range(3):
                control.nav[0] = 0.25 * i
                control.drive((i + 1) * 0.042, 0.042, False, line, 2, 0.01, True)
            assert len(Path("nav.csv").read_text().splitlines()) == 1
            raise InterruptedError
    except InterruptedError:
        pass
    control.flush_navigation()
    with Path("nav.csv").open() as f:
        assert [float(row["x"]) for row in csv.DictReader(f)] == [0.0, 0.25, 0.5]
