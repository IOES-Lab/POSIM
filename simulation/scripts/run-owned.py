"""Subscribe before starting Gazebo, then stop only this test's processes."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

python, subscriber, out_arg, kind, ruby, gz, world = sys.argv[1:]
out = Path(out_arg)
ready = out / 'subscriber.ready'

def stop(child):
    if child is None or child.poll() is not None:
        return
    for sig, grace in ((signal.SIGINT, 7), (signal.SIGTERM, 5), (signal.SIGKILL, 5)):
        os.killpg(child.pid, sig)
        try:
            child.wait(timeout=grace)
            return
        except subprocess.TimeoutExpired:
            pass

with (out/'subscriber.log').open('w') as sublog, (out/'server.log').open('w') as serverlog:
    sub = subprocess.Popen([python, subscriber, out, kind], stdout=sublog,
                           stderr=sublog, start_new_session=True)
    server = None
    try:
        deadline = time.monotonic() + 30
        while not ready.exists() and sub.poll() is None and time.monotonic() < deadline:
            time.sleep(.1)
        if not ready.is_file():
            raise RuntimeError('ROS subscriber startup failed; see subscriber.log')
        server = subprocess.Popen([ruby, gz, 'sim', '-r', '-s', '-v', '4', world],
                                  stdout=serverlog, stderr=serverlog,
                                  env={**os.environ, 'DYLD_PRINT_LIBRARIES':'1'},
                                  start_new_session=True)
        deadline = time.monotonic() + 110
        while sub.poll() is None and server.poll() is None and time.monotonic() < deadline:
            time.sleep(.25)
        if sub.poll() != 0:
            raise RuntimeError(f'Capture failed: subscriber={sub.poll()}, Gazebo={server.poll()}')
    finally:
        stop(sub)
        stop(server)
