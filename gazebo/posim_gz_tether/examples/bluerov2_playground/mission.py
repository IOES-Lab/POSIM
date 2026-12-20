#!/usr/bin/env python3
# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
"""Run bluerov2 playground with local ArduSub SITL in a fresh directory."""

import argparse
from contextlib import ExitStack
import io
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time

STEP = 0.003
FIRST_COMMAND = 1260
COMMAND_PERIOD = 14
SIM_LIMIT = 110


def stamp(message):
    t = message.header.stamp
    return t.sec + 1e-9 * (t.nanosec if hasattr(t, "nanosec") else t.nsec)


class Recorder:
    """Concatenate JPEG frames and index them by simulation time and byte offset."""

    def __init__(self, files, name, layout):
        self.layout = layout
        self.video = files.enter_context(open(name + ".mjpg", "xb"))
        self.index = files.enter_context(open(name + ".csv", "x"))
        self.index.write("t,offset,bytes\n")
        self.count = 0

    def write(self, message):
        from PIL import Image

        size = (message.width, message.height)
        frame = Image.frombytes("RGB", size, bytes(message.data), "raw", self.layout, message.step)
        buffer = io.BytesIO()
        frame.save(buffer, format="JPEG", quality=91)
        data = buffer.getvalue()
        self.index.write(f"{stamp(message):.6f},{self.video.tell()},{len(data)}\n")
        self.video.write(data)
        self.count += 1


class Autopilot:
    def __init__(self, files):
        from pymavlink.dialects.v20 import ardupilotmega as mav

        self.sock = files.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        self.sock.bind(("127.0.0.1", 0))
        self.sock.setblocking(False)
        self.peer = None
        self.armed = False
        self.lost = False
        self.telemetry = files.enter_context(open("mav.log", "x"))
        self.mav = mav
        self.link = mav.MAVLink(self, srcSystem=255, srcComponent=190)

    def write(self, data):
        if self.peer:
            self.sock.sendto(data, self.peer)

    def arm(self, enabled):
        self.link.command_long_send(1, 1, 400, 0, int(enabled), 0, 0, 0, 0, 0, 0)

    def receive(self, t, flying):
        for _ in range(24):
            try:
                data, src = self.sock.recvfrom(65000)
            except BlockingIOError:
                break
            if src[0] != "127.0.0.1" or (self.peer and src != self.peer):
                continue
            # Until a peer is selected, keep partial frames from different senders separate.
            parser = self.link if self.peer else self.mav.MAVLink(None)
            parser.robust_parsing = True
            for msg in parser.parse_buffer(data) or []:
                if msg.get_srcSystem() != 1 or msg.get_srcComponent() != 1:
                    continue
                kind = msg.get_type()
                if kind == "HEARTBEAT":
                    if (
                        msg.type != self.mav.MAV_TYPE_SUBMARINE
                        or msg.autopilot != self.mav.MAV_AUTOPILOT_ARDUPILOTMEGA
                    ):
                        continue
                    self.peer = src
                    self.armed = bool(msg.base_mode & 128)
                    if flying and not self.armed:
                        self.lost = True
                    print("HB", round(t, 2), msg.custom_mode, self.armed)
                elif not self.peer:
                    continue
                if kind in ("STATUSTEXT", "COMMAND_ACK"):
                    print(msg)
                if kind == "STATUSTEXT" and (
                    "Lost manual control" in msg.text
                    or (flying and "Disarming motors" in msg.text)
                ):
                    self.lost = True
                if kind in ("SERVO_OUTPUT_RAW", "ATTITUDE", "SCALED_PRESSURE2", "RC_CHANNELS"):
                    print(t, msg, file=self.telemetry)

    def heartbeat(self, t, waiting):
        self.link.heartbeat_send(6, 8, 0, 0, 4)
        if self.peer:
            self.link.request_data_stream_send(1, 1, 0, 20, 1)
            if t > 4 and not self.armed and waiting:
                self.link.set_mode_send(1, 1, 19)  # ArduSub MANUAL
                self.arm(True)


class Sensors:
    def __init__(self, files, control):
        import gz.transport as gt
        from gz.msgs.contacts_pb2 import Contacts
        from gz.msgs.image_pb2 import Image
        from gz.msgs.odometry_pb2 import Odometry
        from gz.msgs.param_pb2 import Param
        from gz.msgs.pointcloud_packed_pb2 import PointCloudPacked
        from gz.msgs.vector3d_pb2 import Vector3d
        import rclpy
        from sensor_msgs.msg import Image as RosImage

        self.line = None
        self.range = (6.0, -100.0)
        self.camera = Recorder(files, "camera", "RGB")
        self.sonar = Recorder(files, "sonar", "BGR")
        self.hull = files.enter_context(open("hull.log", "x", buffering=1))
        self.node = gt.Node()
        self.flow = self.node.advertise("/ocean_current", Vector3d)
        robot = "/world/water_tank/model/bluerov2/link/base_link"
        for msg, topic, handler in (
            (Contacts, robot + "/sensor/hull_contact/contact", self.contacts),
            (Image, "/model/bluerov2/camera", self.camera.write),
            (Odometry, "/dive/odom", lambda odom: control.update(odom, stamp(odom))),
            (Param, "/dive/tether", self.tether),
            (PointCloudPacked, "/dive/sonar/point_cloud", self.cloud),
        ):
            if not self.node.subscribe(msg, topic, handler):
                raise RuntimeError(f"Cannot subscribe to {topic}")
            files.callback(self.node.unsubscribe, topic)

        rclpy.init()
        files.callback(rclpy.try_shutdown)
        ros = rclpy.create_node("tunnel_recorder")
        files.callback(ros.destroy_node)
        ros.create_subscription(RosImage, "/dive/sonar/sonar_image", self.sonar.write, 5)
        stop = threading.Event()

        def record_sonar():
            while not stop.is_set() and rclpy.ok():
                rclpy.spin_once(ros, timeout_sec=0.03)

        self.images = threading.Thread(target=record_sonar)
        self.images.start()
        files.callback(self.images.join)
        files.callback(stop.set)

    def tether(self, message):
        self.line = message

    def contacts(self, message):
        for hit in message.contact:
            print(
                stamp(message),
                hit.collision1.name,
                hit.collision2.name,
                max(hit.depth, default=0.0),
                file=self.hull,
            )

    def cloud(self, message):
        import numpy as np

        points = np.ndarray(
            (message.height, message.width, 3),
            dtype="<f4",
            buffer=message.data,
            strides=(message.row_step, message.point_step, 4),
        )
        y, x = message.height // 2, message.width // 2
        center = points[slice(y - 3, y + 3), slice(x - 3, x + 3), 0]
        valid = center[(center > 0.06) & np.isfinite(center)]
        self.range = (float(np.median(valid)) if valid.size else 5.0, stamp(message))


def stop_process(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGINT)
        try:
            process.wait(timeout=7)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def start(files, args, log, stdin=None):
    print(args)
    with open(log, "xb") as output:
        job = subprocess.Popen(
            args, stdin=stdin, stdout=output, stderr=subprocess.STDOUT, start_new_session=True
        )
    files.callback(stop_process, job)
    return job


def fly(control, pilot, sensors, server, sitl, avoid_twist):
    from gz.msgs.vector3d_pb2 import Vector3d

    begin = time.monotonic()
    tick = previous = -1
    target = FIRST_COMMAND
    t = 0.0
    try:
        while time.monotonic() - begin < 350 and t < SIM_LIMIT:
            if (
                server.poll() is not None
                or sitl.poll() is not None
                or not sensors.images.is_alive()
            ):
                raise RuntimeError("Simulation stopped early. Check gz.log and sitl.log.")
            time.sleep(0.001)
            line = sensors.line
            if line is not None:
                t = line.params["time"].double_value
                event = line.params["event"].string_value
                if event:
                    print("trip", t, event)
                    raise RuntimeError(f"Tether stopped the mission at {t:.3f} s ({event})")
            waiting = control.state == "wait"
            pilot.receive(t, not waiting)
            if pilot.lost:
                raise RuntimeError("ArduSub disarmed or lost manual control")

            now = time.monotonic() - begin
            if now - tick > 0.48:
                tick = now
                print(
                    "wall",
                    round(now, 2),
                    "sim",
                    round(t, 3),
                    sensors.camera.count,
                    sensors.sonar.count,
                )
                pilot.heartbeat(t, waiting)

            # The server waits at each 14-step boundary until one command is ready.
            step = round(t / STEP)
            if step < target or not pilot.peer:
                continue
            if step != target:
                raise RuntimeError(f"Missed control interval {step} != {target}")
            depth, measured = sensors.range
            axes, _, done = control.drive(
                t, min(0.08, t - previous), pilot.armed, line, depth, t - measured, avoid_twist
            )
            previous = t
            x, y, z, yaw = axes
            pilot.link.manual_control_send(1, x, y, 500 + z, yaw, 0)
            if control.state in ("back", "home", "settle", "done"):
                sensors.flow.publish(Vector3d(y=-0.17))
            if done:
                if not sensors.camera.count or not sensors.sonar.count:
                    raise RuntimeError("Missing camera or sonar frames")
                print("done", t, sensors.camera.count, sensors.sonar.count)
                return
            server.stdin.write(b"+")
            server.stdin.flush()
            target += COMMAND_PERIOD
        raise RuntimeError(f"Mission timed out at {t:.3f} s during {control.state}")
    finally:
        if pilot.peer:
            pilot.arm(False)
        server.stdin.close()
        deadline = time.monotonic() + 1.1
        while pilot.armed and time.monotonic() < deadline:
            pilot.receive(t, False)
            time.sleep(0.005)


def prefix(package):
    return Path(subprocess.check_output(["ros2", "pkg", "prefix", package], text=True).strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-twist-avoidance",
        action="store_true",
        help="Hold the return heading for comparison. Warnings and hard stops remain active.",
    )
    args = parser.parse_args()
    outputs = (
        "world.sdf",
        "cable.csv",
        "cable.csv.nodes",
        "truth.csv",
        "nav.csv",
        "logs",
        "eeprom.bin",
        "camera.csv",
        "camera.mjpg",
        "sonar.csv",
        "sonar.mjpg",
        "hull.log",
        "mav.log",
        "gz.log",
        "sitl.log",
    )
    if any(os.path.lexists(name) for name in outputs):
        raise SystemExit("Existing run data found. Start the mission in a fresh directory.")

    os.environ.update(
        GZ_IP="127.0.0.1", ROS_LOCALHOST_ONLY="1", ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST"
    )
    os.environ.setdefault("GZ_PARTITION", f"tunnel_{os.getpid()}")
    if not os.getenv("BLUE"):
        os.environ["BLUE"] = str(prefix("posim_robot_models") / "share/posim_robot_models")
    params = Path(os.environ["BLUE"]) / "config/bluerov2/ardusub.parm"
    server = (
        os.getenv("TUNNEL_SERVER")
        or prefix("posim_gz_tether") / "lib/posim_gz_tether/tunnel_server"
    )
    if not params.is_file() or not Path(server).is_file():
        raise SystemExit("Source the POSIM workspace with posim_robot_models and posim_gz_tether.")
    print("GZ_PARTITION", os.environ["GZ_PARTITION"])
    subprocess.run([sys.executable, str(Path(__file__).with_name("scene.py"))], check=True)

    import control

    with ExitStack() as files:
        # Flush after disarming and stopping the workers, including on a trip.
        control.open_logs(files)
        pilot = Autopilot(files)
        sensors = Sensors(files, control)
        gz = start(
            files, [str(server), str(int((SIM_LIMIT + 8) / STEP))], "gz.log", subprocess.PIPE
        )
        time.sleep(1.3)
        sitl = start(
            files,
            [
                "ardusub",
                "-I23",
                "--model",
                "JSON",
                "--speedup",
                "1",
                "--sim-address",
                "127.0.0.1",
                "--home",
                "-35.363262,149.165237,0,0",
                "--sim-port-out",
                "9232",
                "--serial0",
                f"udpclient:127.0.0.1:{pilot.sock.getsockname()[1]}",
                "--serial1",
                "none",
                "--serial2",
                "none",
                "--defaults",
                str(params),
                "-w",
            ],
            "sitl.log",
        )
        fly(control, pilot, sensors, gz, sitl, not args.no_twist_avoidance)


if __name__ == "__main__":
    main()
