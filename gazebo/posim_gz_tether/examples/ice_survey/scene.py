#!/usr/bin/env python3
# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
"""Write world.sdf and a downward-facing ice mesh in the current run directory."""

import csv
import math
import os
import xml.etree.ElementTree as ET
from pathlib import Path

ET.register_namespace("gz", "http://gazebosim.org")
HERE = Path(__file__).resolve().parent


def ice_mesh():
    """Use the original, unevenly spaced MOSAiC samples without filling gaps."""
    with (HERE / "draft.csv").open(encoding="utf-8") as source:
        rows = csv.reader(source)
        x = [float(v) - (-22.45) for v in next(rows)[1:]]
        points = [list(map(float, row)) for row in rows]
    if len(x) != 53 or len(points) != 43 or any(len(row) != 54 for row in points):
        raise ValueError("Expected the complete 53 by 43 MOSAiC crop")
    with Path("ice.obj").open("w", encoding="utf-8") as out:
        vertices = []
        for y, *draft in points:
            for east, depth in zip(x, draft):
                if not math.isfinite(depth):
                    raise ValueError("Missing ice draft")
                vertices.append((east, y, -depth))
                out.write(f"v {east:.2f} {y - 214.60:.2f} {-depth:.2f}\n")
        # OBJ indices start at 1. Wind both triangles toward the water (-Z).
        n = len(x)
        for j in range(len(points) - 1):
            for i in range(n - 1):
                k = 1 + i + n * j
                # DART requires a normal for every vertex of a collision mesh.
                for side, face in enumerate(((k, k + n, k + 1), (k + n, k + n + 1, k + 1))):
                    a, b, c = (vertices[v - 1] for v in face)
                    u = [b[m] - a[m] for m in range(3)]
                    v = [c[m] - a[m] for m in range(3)]
                    normal = [u[m - 2] * v[m - 1] - u[m - 1] * v[m - 2] for m in range(3)]
                    length = math.hypot(*normal)
                    print("vn", *(value / length for value in normal), file=out)
                    index = 2 * (j * (n - 1) + i) + side + 1
                    print("f", *(f"{idx}//{index}" for idx in face), file=out)


def heavy(robots, sensors):
    model = ET.parse(robots / "description/bluerov2_heavy_multibeam_sonar/model.sdf").find("model")
    model.find("pose").text = "-6 0 -5.45 0 0 0"
    # Use local thrust commands. Omit unused payloads and competing command sources.
    for node in list(model):
        if node.get("name") in {
            "ArduPilotPlugin",
            "posim::Gnss",
            "gz::sim::systems::Imu",
            "gz::sim::systems::OdometryPublisher",
            "gz::sim::systems::JointStatePublisher",
            "gnss_joint",
            "gnss_link",
        }:
            model.remove(node)
    model.find('.//sensor[@type="camera"]/always_on').text = "true"
    base = model.find("link[@name='base_link']")
    base.remove(base.find("sensor"))
    base.append(
        ET.fromstring(
            """
        <visual name="tail_guide"><pose>-.223 0 .13 0 .74 0</pose>
          <geometry><box><size>.085 .02 .02</size></box></geometry>
          <material><diffuse>1 .55 .04 1</diffuse></material>
        </visual>"""
        )
    )

    # Point the sonar's +X axis up. Only the exposed head adds buoyant volume.
    link = model.find("link[@name='sonar_link']")
    link.find("pose").text = f"0 0 .143 0 {-math.pi / 2} 0"
    link.find("visual/pose").text = "-.014 0 0 0 0 0"
    link.find("visual/geometry/mesh/scale").text = ".475 .6 .6"
    link.find("collision/pose").text = f"-.006 0 0 0 {math.pi / 2} 0"
    geometry = link.find("collision/geometry")
    geometry.remove(geometry.find("mesh"))
    geometry.append(
        ET.fromstring("<cylinder><radius>.03835</radius><length>.03</length></cylinder>")
    )
    for uri in model.findall(".//mesh/uri"):
        root = sensors if "blueview_p900" in uri.text else robots
        uri.text = str((root / uri.text.removeprefix("model://")).resolve(strict=True))
    # Use the same visual-only finish on the Heavy in both survey worlds.
    assets = HERE / "heavy"
    appearance = ET.parse(assets / "visuals.xml")
    for item in appearance.findall(".//uri") + appearance.findall(".//albedo_map"):
        item.text = str((assets / item.text).resolve(strict=True))
    base.remove(base.find("visual[@name='base_link_visual']"))
    base.extend(appearance.find("body"))
    link.find("visual").append(appearance.find("sonar/material"))

    sensor = link.find("sensor")
    sensor.find("update_rate").text = "9.37"
    for axis, width, count, n in (("horizontal", 120, "beams", 256), ("vertical", 3, "rays", 3)):
        scan = sensor.find(".//scan/" + axis)
        scan.find(count).text = str(n)
        scan.find("min_angle").text = str(-math.radians(width / 2))
        scan.find("max_angle").text = str(math.radians(width / 2))
    sensor.find(".//range/max").text = "10"
    for key, value in dict(
        verticalFOV=3,
        sonarFreq=240000,
        soundSpeed=1436,
        bandwidth=2000,
        maxDistance=10,
        raySkips=1,
        sensorGain=1,
        writeLog="false",
        debugFlag="false",
        frameName="upward_sonar",
    ).items():
        sensor.find(".//spec/" + key).text = str(value)
    return model


def main():
    if not os.getenv("BLUE"):
        raise SystemExit("Set BLUE to the installed share/posim_robot_models directory.")
    robots = Path(os.environ["BLUE"])
    sensors = Path(os.getenv("SENSORS", robots.parent / "posim_sensor_models"))
    model = heavy(robots, sensors)
    scene = ET.parse(HERE / "ice.sdf.in")
    world = scene.find("world")
    water = world.find('plugin[@name="posim::Underwater"]')
    water.set("filename", os.environ.get("POSIM_UNDERWATER_PLUGIN", "posim_underwater"))
    ice_mesh()
    for uri in world.findall(".//mesh/uri"):
        uri.text = str(Path("ice.obj").resolve())
    systems = world.find("model[@name='survey_systems']")
    model.extend(systems)
    world.remove(systems)
    world.append(model)
    ET.indent(scene)
    scene.write("world.sdf", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
