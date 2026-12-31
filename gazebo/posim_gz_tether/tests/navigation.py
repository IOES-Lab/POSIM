# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
"""Check log ownership and navigation snapshots on normal and exceptional exit."""

import csv
import os
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples/bluerov2_playground"))

with tempfile.TemporaryDirectory() as work:
    os.chdir(work)
    truth, nav = Path("truth.csv"), Path("nav.csv")
    truth.write_text("previous flight")
    import control

    assert truth.read_text() == "previous flight"
    assert not nav.exists()
    for existing in (truth, nav):
        directory = Path(work) / existing.stem
        directory.mkdir()
        os.chdir(directory)
        existing.write_text("previous flight")
        try:
            with ExitStack() as files:
                control.open_logs(files)
        except FileExistsError:
            assert existing.read_text() == "previous flight"
        else:
            raise AssertionError(f"Overwrote {existing}")

    params = {
        k: SimpleNamespace(double_value=0.0) for k in ("length", "anchor_N", "wrap", "twist")
    }
    params["twist_warning"] = SimpleNamespace(bool_value=False)
    line = SimpleNamespace(params=params)
    for interrupted in (False, True):
        directory = Path(work) / ("trip" if interrupted else "normal")
        directory.mkdir()
        os.chdir(directory)
        try:
            with ExitStack() as files:
                control.open_logs(files)
                for i in range(3):
                    control.nav[0] = 0.25 * i
                    control.drive((i + 1) * 0.042, 0.042, False, line, 2, 0.01, True)
                assert len(nav.read_text().splitlines()) == 1
                if interrupted:
                    raise InterruptedError
        except InterruptedError:
            assert interrupted
        with nav.open() as f:
            assert [float(row["x"]) for row in csv.DictReader(f)] == [0.0, 0.25, 0.5]

    class Length:
        @property
        def double_value(self):
            # Cross the home threshold while drive reads the tether.
            control.update(odom, 1.021)
            return 0.0

    os.chdir(work)
    truth.unlink()
    zero = SimpleNamespace(x=0.0, y=0.0, z=0.0, w=1.0)
    twist = SimpleNamespace(linear=SimpleNamespace(x=-0.22, y=0.0, z=0.0), angular=zero)
    odom = SimpleNamespace(twist=twist, pose=SimpleNamespace(position=zero, orientation=zero))
    control.state = "back"
    control.prev = 1.0
    control.M = np.eye(3)
    control.nav[:] = [-1.448, -0.35, -3.70]
    control.integral[:] = 0
    with ExitStack() as files:
        control.open_logs(files)
        params["length"] = Length()
        control.drive(1.0, 0.042, True, line, 2, 0.01, True)
        params["length"] = SimpleNamespace(double_value=0.0)
        control.drive(1.042, 0.042, True, line, 2, 0.01, True)
    with nav.open() as f:
        before, after = csv.DictReader(f)
    assert before["stage"] == "back" and float(before["x"]) == -1.448, before
    assert float(before["vx"]) == 0.0 and int(before["forward"]) < 0
    assert after["stage"] == "home" and abs(float(after["x"]) + 1.45262) < 1e-9
    assert float(after["vx"]) == -0.22
