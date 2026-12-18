#!/usr/bin/env python3
# Copyright 2026 POSIM contributors
# SPDX-License-Identifier: Apache-2.0
"""Build the bluerov2 playground in a fresh run directory."""

import math
import os
import xml.etree.ElementTree as ET
from pathlib import Path

ET.register_namespace("gz", "http://gazebosim.org")
FLOOR = -3.96
ASSETS = Path(__file__).resolve().with_name("assets")


def add(parent, tag, value):
    ET.SubElement(parent, tag).text = str(value)


def plugin(parent, filename, name, **params):
    node = ET.SubElement(parent, "plugin", filename=filename, name=name)
    for tag, value in params.items():
        add(node, tag, value)
    return node


def marker(name, pose, count, ixx, izz):
    """Expand the repeated two-axis joints of each anchored marker buoy."""
    text = (ASSETS / "marker.xml").read_text(encoding="utf-8")
    model = ET.fromstring(text.replace("{last}", f"segment_{count}_cylinder"))
    model.set("name", name)
    add(model, "pose", pose)
    section = model.find("segment")
    model.remove(section)
    parent = "base_link"
    parts = []
    for i in range(1, count + 1):
        block = ET.tostring(section, encoding="unicode").format(
            i=i, parent=parent, ixx=ixx, izz=izz
        )
        parts.extend(ET.fromstring(block))
        parent = f"segment_{i}_cylinder"
    model[2:2] = parts
    return model


def vehicle(root):
    model = ET.parse(root / "description/bluerov2/model.sdf").find("model")
    for node in list(model):
        if node.get("name") in {
            "gnss_link",
            "gnss_joint",
            "posim::Gnss",
            "gz::sim::systems::OdometryPublisher",
            "gz::sim::systems::Imu",
            "gz::sim::systems::JointStatePublisher",
        }:
            model.remove(node)
    for uri in model.findall(".//mesh/uri"):
        uri.text = str(root / uri.text.removeprefix("model://"))
    model.find("pose").text = "-1.5 1 0 0 0 -0.3"
    ap = model.find('plugin[@name="ArduPilotPlugin"]')
    ap.set("filename", "ArduPilotPlugin")
    ap.find("fdm_port_in").text = "9232"
    camera = model.find('.//sensor[@type="camera"]')
    camera.find("always_on").text = "true"
    camera.find("update_rate").text = "12"
    camera.find("camera/image/width").text = "640"
    camera.find("camera/image/height").text = "360"

    # Borrow just the forward sonar sensor, keeping the standard six-thruster vehicle.
    source = root / "description/bluerov2_heavy_multibeam_sonar/model.sdf"
    sonar = ET.parse(source).find('.//sensor[@name="multibeam_sonar"]')
    # Keep the fan above the floor even when the vehicle pitches down.
    vertical_fov = 2
    half_angle = math.radians(vertical_fov / 2)
    add(sonar, "pose", f".220 0 .032 0 {-math.radians(5)} 0")
    sonar.find(".//vertical/min_angle").text = str(-half_angle)
    sonar.find(".//vertical/max_angle").text = str(half_angle)
    for key, value in dict(
        topic="/dive/sonar",
        update_rate=8,
        beams=128,
        rays=48,
        verticalFOV=vertical_fov,
        max=5,
        maxDistance=5,
        raySkips=2,
        sensorGain=1,
        writeLog="false",
        debugFlag="false",
    ).items():
        sonar.find(".//" + key).text = str(value)
    base = model.find('link[@name="base_link"]')
    base.append(sonar)
    # Keep buoyancy unchanged when adding the two skids at the bottom of the mesh.
    height = 0.065 - 2 * 0.32 * 0.012 * 0.008 / (0.457 * 0.338)
    base.find("collision/geometry/box/size").text = f".457 .338 {height}"
    for i, y in enumerate((-0.112, 0.112)):
        base.append(
            ET.fromstring(
                f"""
          <collision name="skid{i}"><pose>0 {y} -.109 0 0 0</pose>
          <geometry><box><size>.32 .012 .008</size></box></geometry></collision>"""
            )
        )
    base.append(
        ET.fromstring(
            """
        <visual name="bridle"><pose>-.21 0 .132 0 .64 0</pose>
          <geometry><box><size>.082 .019 .019</size></box></geometry>
          <material>
            <ambient>.046 .058 .064 1</ambient>
            <diffuse>.083 .105 .115 1</diffuse>
            <specular>.045 .049 .055 1</specular>
            <pbr><metal><metalness>0</metalness><roughness>.82</roughness></metal></pbr>
          </material>
        </visual>"""
        )
    )
    base.append(
        ET.fromstring(
            """
        <sensor name="hull_contact" type="contact"><always_on>true</always_on>
        <topic>/dive/hull</topic><contact><collision>base_link_collision</collision>
        <collision>skid0</collision><collision>skid1</collision></contact></sensor>"""
        )
    )
    plugin(
        model,
        "gz-sim-odometry-publisher-system",
        "gz::sim::systems::OdometryPublisher",
        dimensions=3,
        odom_publish_frequency=50,
        odom_topic="/dive/odom",
    )
    line = plugin(
        model,
        "TetherSystem",
        "posim::TetherSystem",
        anchor="-1.86 1.13 0",
        attachment="-.240 0 .155",
        hull_size=".460 .345 .256",
        hull_center="-.007 0 .012",
        initial_length=0.22,
        min_length=0.20,
        max_length=300,
        floor_z=FLOOR,
        resolve_self_contact="true",
        iterations=6,
        spacing=0.05,
        substep=0.001,
        diameter=0.0076,
        visual_diameter=0.014,
        visual_brightness=1.55,
        mass_per_m=0.055,
        displaced_area=0.000043,
        ea=43000,
        ei=0.006,
        cd_normal=1.41554,
        payout_on=3,
        payout_off=1.8,
        payout_speed=1.2,
        retrieve_speed=0.235,
        retrieve_limit=38,
        max_twist=3.14,
        twist_warning_ratio=0.8,
        max_wrap=3.8,
        mesh_model="pipe_surface",
        log="cable.csv",
        node_stride=1,
        status_topic="/dive/tether",
        retrieve_topic="/dive/retrieve",
    )
    add(line, "mesh_model", "tank_surface")
    return model


def main():
    if not os.getenv("BLUE"):
        raise SystemExit("Set BLUE to the installed share/posim_robot_models directory.")
    model = vehicle(Path(os.environ["BLUE"]).resolve())
    sdf = ET.parse(ASSETS / "tank.sdf")
    world = sdf.find("world")
    plugin(
        world,
        os.environ.get("POSIM_UNDERWATER_PLUGIN", "posim_underwater"),
        "posim::Underwater",
        session_nonce="bluerov2_playground",
    )
    for uri in world.findall(".//mesh/uri"):
        uri.text = (ASSETS / uri.text).resolve(strict=True).as_uri()
    world.append(marker("mark1", ".5 .5 -3.97 0 0 0", 50, 3.08e-7, 9e-9))
    world.append(marker("mark2", "-1 0 -3.93 0 0 0", 30, 5.28e-7, 1.54e-8))
    world.append(model)
    ET.indent(sdf)
    sdf.write("world.sdf", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
