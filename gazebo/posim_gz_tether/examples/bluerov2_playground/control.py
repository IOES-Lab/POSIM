# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
"""Dead reckoning and forward-only tunnel transits for bluerov2 playground."""

import csv
import math
import threading
import time
from math import atan2, cos, sin

import numpy as np

started = time.monotonic()
nav_lock = threading.Lock()
nav = np.array([-1.5, 1.0, 0.0])
M = np.array([[cos(-0.3), -sin(-0.3), 0], [sin(-0.3), cos(-0.3), 0], [0, 0, 1.0]])
v = np.zeros(3)
w = np.zeros(3)
prev = 0.0
# The mission has a fixed time limit. Keep scalar snapshots off the send path.
pending = []


def open_logs(files):
    global truth

    def log(name, header):
        f = files.enter_context(open(name + ".csv", "x", buffering=1))
        f.write(header + "\n")
        return csv.writer(f)

    truth = log("truth", "t,wall,x,y,z,qw,qx,qy,qz,u,v,w,p,q,r")
    record = log(
        "nav",
        "t,wall,stage,x,y,z,yaw,vx,vy,vz,rate,forward,right,lift,turn,range,age,length,load,wrap,"
        "twist,twist_warning,yaw_offset",
    )

    def flush_navigation():
        record.writerows(pending)
        pending.clear()

    files.callback(flush_navigation)


def update(z, t):
    global M, v, w, prev, nav
    a, b = z.twist.linear, z.twist.angular
    angular = np.array([b.x, b.y, b.z])
    u = np.array([a.x, a.y, a.z])
    W = np.array([[0, -b.z, b.y], [b.z, 0, -b.x], [-b.y, b.x, 0]])
    with nav_lock:
        dt = t - prev if prev else 0
        prev = t
        w = angular
        v = M @ u
        nav = nav + v * dt
        M = M @ (np.eye(3) + dt * W + 0.5 * dt**2 * (W @ W))
    # Score the navigation independently, never feed the published pose to control.
    p, q = z.pose.position, z.pose.orientation
    truth.writerow(
        [t, time.monotonic() - started, p.x, p.y, p.z, q.w, q.x, q.y, q.z, *u, *angular]
    )


yaw_offset = 0.0
sense = 1.0
state = "wait"
entered = 0
integral = np.zeros(3)


def change(name, t, position):
    global entered, state, integral
    print("phase", round(t, 3), name, position)
    state, entered, integral = name, t, np.zeros(3)


stage = {
    "wait": (-1.5, 1, -0.30),
    "dive": (-1.5, 1, -4.06),
    "rise": (-1.52, 0.36, -2.32),
    "observe": (-1.52, 0.36, -2.32),
    "lineup": (-1.52, -0.35, -3.70),
    "out": (1.42, -0.35, -3.70),
    "far": (1.48, -0.35, -3.70),
    "turn": (1.46, -0.35, -3.70),
    "back": (-1.52, -0.35, -3.70),
    "home": (-1.5, 1.2, -3.72),
    "settle": (-1.5, 1.2, -3.72),
    "done": (-1.5, 1.2, -3.72),
}


def drive(t, dt, armed, line, depth, age, avoid_twist):
    global integral, yaw_offset
    # update replaces each array, so these references stay valid for the entire command.
    with nav_lock:
        position, velocity, angular, rotation = nav, v, w, M
    x, y, z = position
    yaw = atan2(rotation[1, 0], rotation[0, 0])
    length, load, wrap, twist = (
        line.params[n].double_value for n in ("length", "anchor_N", "wrap", "twist")
    )
    elapsed = t - entered
    if armed and state == "wait" and age < 0.6:
        change("dive", t, position)
        elapsed = 0.0
    elif state == "dive" and z < -3.832 and abs(velocity[2]) < 0.035 and elapsed > 7:
        change("rise", t, position)
    elif state == "rise" and abs(z + 2.32) < 0.05 and abs(velocity[2]) < 0.045:
        change("observe", t, position)
    elif state == "observe" and elapsed > 4:
        change("lineup", t, position)
    elif (
        state == "lineup"
        and abs(y + 0.35) < 0.037
        and abs(z + 3.7) < 0.05
        and abs(yaw) < 0.06
        and abs(velocity[1]) < 0.045
        and age < 0.45
    ):
        change("out", t, position)
    elif state == "out" and ((x > 1.34 and age < 0.35 and depth < 0.405) or x > 1.445):
        change("far", t, position)
    elif state == "far" and elapsed >= 2.5 and x > 1.42 and age < 0.35 and depth < 0.405:
        change("turn", t, position)
    elif (
        state == "turn"
        and elapsed >= 7
        and line.params["mode"].string_value == "hold"
        and x > 1.395
        and abs(abs(yaw) - math.pi) < 0.035
        and abs(angular[2]) < 0.05
        and age < 0.35
        and abs(z + 3.70) < 0.045
        and abs(y + 0.35) < 0.035
    ):
        change("back", t, position)
    elif state == "back" and x < -1.45:
        change("home", t, position)
    elif (
        state == "home"
        and abs(y - stage["home"][1]) < 0.055
        and abs(x + 1.5) < 0.08
        and abs(velocity[1]) < 0.045
    ):
        change("settle", t, position)
    elif state == "settle" and elapsed > 7:
        change("done", t, position)
    err = np.array(stage[state]) - position
    limits = np.array([0.28, 0.28, 0.38])
    if state in ("out", "back"):
        limits[0] = 0.24
    ref = np.clip(1.5 * err, -limits, limits)
    if state == "out" and (age > 0.55 or depth < 0.24):
        ref[0] = min(ref[0], 0.04)
    if state == "back" and (age > 0.55 or depth < 0.24):
        ref[0] = max(ref[0], -0.04)
    dv = ref - velocity
    integral = np.clip(integral + dt * dv, -0.26, 0.26)
    force = dv * [46, 50, 56] + integral * 31 + np.abs(ref) * ref * [33.7, 54, 73.2]
    fx, fy, fz = rotation.T @ force
    # Clear the surface guide before aligning the stern with the tunnel.
    heading = -0.3 if state in ("wait", "dive") and z > -0.6 else 0.0
    if state == "turn":
        heading = sense * min(math.pi, max(0.0, t - entered) * 0.54)
    if state in ("back", "home", "settle", "done"):
        heading = sense * math.pi
    warning = line.params["twist_warning"].bool_value
    # Only change heading in open water after the second transit. Keep the
    # correction through station keeping so the stern does not wind back up.
    if avoid_twist and warning and state in ("home", "settle", "done") and not yaw_offset:
        yaw_offset = -math.copysign(math.radians(85), twist)
        print("twist avoidance", t, twist, yaw_offset)
    heading += yaw_offset
    torque = 3.2 * math.remainder(heading - yaw, 2 * math.pi) - 1.4 * angular[2]
    out = np.rint(
        np.clip(
            [fx / 0.0707, -fy / 0.0707, fz / 0.1, -torque / 0.014],
            [-420, -420, -370, -220],
            [420, 420, 330, 220],
        )
    ).astype(int)
    if not armed:
        out[:] = 0
    pending.append(
        [
            t,
            time.monotonic() - started,
            state,
            *position,
            yaw,
            *velocity,
            angular[2],
            *out,
            depth,
            age,
            length,
            load,
            wrap,
            twist,
            int(warning),
            yaw_offset,
        ]
    )
    return out.tolist(), False, state == "done" and t - entered > 1.5
