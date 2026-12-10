#!/usr/bin/env python3
"""Run one unchanged sensor dispatch and save the validated measurement archive."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("backend", choices=["cpu", "wgpu", "cuda"])
    args.add_argument("dispatch", type=Path)
    args.add_argument("output", type=Path)
    args.add_argument("--binary", type=Path, required=True)
    args.add_argument("--host", required=True)
    args.add_argument("--count", type=int)
    opts = args.parse_args()
    count = opts.count if opts.count is not None else (1 if opts.backend == "cpu" else 100)
    if opts.backend == "cpu" and count != 1:
        args.error("the published deterministic CPU result uses a single ping")
    if opts.backend != "cpu":
        fields = dict(line.split() for line in (opts.dispatch/"input.txt").read_text().splitlines())
        if count <= int(fields["frame_index"]):
            args.error("the stochastic replay must include the captured reference frame")
    with tempfile.TemporaryDirectory(prefix="oculus-replay-") as temporary:
        base = Path(temporary)
        log = base/"replay.log"
        run = base/"data"
        with log.open("w") as stream:
            replay = subprocess.run([opts.binary.resolve(), opts.backend, opts.dispatch, run, str(count)],
                                    stdout=stream, stderr=subprocess.STDOUT)
        if replay.returncode:
            sys.stderr.write(log.read_text())
            replay.check_returncode()
        subprocess.run([sys.executable, Path(__file__).with_name("collect.py"), opts.backend,
                        opts.dispatch, run, opts.output, "--driver-log", log,
                        "--binary", opts.binary, "--count", str(count), "--host", opts.host],
                       check=True)

if __name__ == "__main__":
    main()
