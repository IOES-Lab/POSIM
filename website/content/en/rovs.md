# ROVs and BlueROV2

Select a packaged robot description with the `namespace` argument. This argument chooses a model directory, rather than merely renaming ROS topics.

Try the [BlueROV2 tether and winch](tether.md) in Gazebo.

## Available descriptions

| Description | Use |
| --- | --- |
| `rexrov` | ROV with Gazebo thrusters, hydrodynamics and odometry |
| `bluerov2` | BlueROV2 with ArduSub SITL and MAVROS integration |
| `bluerov2_heavy` | Heavy configuration |
| `bluerov2_heavy_multibeam_sonar` | Heavy configuration with sonar |

Use the [prepared POSIM terminal](terminals.md) for your installation route. For REXROV, use the [example below](#start-rexrov).

## Start BlueROV2

```bash
ros2 launch posim_demos posim_robot.launch.py \
  namespace:=bluerov2 world_name:=posim_ocean_waves z:=-0.5 paused:=false \
  gui:=true headless:=false use_teleop:=false use_web_joystick:=false \
  open_qgc:=false open_virtual_joystick:=false
```

Use `namespace:=bluerov2_heavy` to select the Heavy variant. Inspect the launch output and `/mavros/state` to check autopilot connectivity. The sonar-equipped description needs the [setup](sonar-tuning.md).

## Keyboard control

In an interactive desktop terminal, set `gui:=true headless:=false use_teleop:=true`. The BlueROV keyboard mapping is:

| Key | Action |
| --- | --- |
| `c` / `x` | Arm / disarm |
| `w` / `s` | Forward / reverse |
| `a` / `d` | Yaw left / right |
| `r` / `f` | Ascend / descend |
| `h` / `j` | ALT_HOLD / STABILIZE |
| Space | Neutral command |

## Local browser joystick

Serve the installed joystick page from a separate sourced terminal:

```bash
python3 -m http.server 8080 --bind 127.0.0.1 \
  --directory "$(ros2 pkg prefix --share posim_robot_models)/web"
```

Launch BlueROV2 with teleoperation enabled:

```bash
ros2 launch posim_demos posim_robot.launch.py \
  namespace:=bluerov2 world_name:=posim_ocean_waves z:=-0.5 paused:=false \
  gui:=true headless:=false use_teleop:=true use_web_joystick:=true \
  joystick_ws_host:=127.0.0.1 joystick_ws_port:=8765 \
  open_virtual_joystick:=true open_qgc:=false \
  virtual_joystick_url:='http://127.0.0.1:8080/virtual_joystick.html?host=127.0.0.1&port=8765'
```

Keep `use_teleop:=true`: it enables the teleoperation launch containing the WebSocket bridge. If the browser does not open automatically, open the URL on the same Linux desktop. For QGC installation, virtual joysticks and camera video, follow [Control with QGroundControl](qgroundcontrol.md). The POSIM Docker images include QGC.

For programmatic sensor subscriptions and commands, continue to [ROS 2 and control](ros.md).

## See the robot in motion

<figure><a href="{{ASSET_PREFIX}}media/notion/rovs-670c9419.gif"><img width="782" height="494" src="{{ASSET_PREFIX}}media/notion/rovs-670c9419.gif" alt="REXROV underwater motion and attitude" loading="lazy" decoding="async"></a><figcaption>REXROV underwater motion and attitude</figcaption></figure>

Figures and videos: POSIM Notion Wiki. See [Citation and licenses](citation.md) for DAVE documentation attribution. Use this page's code blocks for execution commands and topic names.

## Start REXROV {#start-rexrov}

In [prepared Terminal A](terminals.md), run this separate example for the Python and thruster-control guides. It starts the ocean world, spawns REXROV at z = −5 m and starts its ROS bridges. Keep this session running while using Terminal B for those guides.

```bash
ros2 launch posim_demos posim_robot.launch.py \
  namespace:=rexrov world_name:=posim_ocean_waves z:=-5 paused:=false \
  gui:=true headless:=false use_teleop:=false use_web_joystick:=false
```
