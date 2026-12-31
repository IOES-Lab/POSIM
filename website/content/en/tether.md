# BlueROV2 tether and winch

The surface winch pays out line when the load at the guide releases the brake. If the ROV turns back, the excess line stays in the water until you command retrieval.

Set up [two terminals](terminals.md). Build with Cargo and Rust available in a POSIM workspace. Source the workspace in each terminal.

```bash
cd "$POSIM_WS"
git -C src/posim submodule update --init -- gazebo/posim_gz_tether/tetherdyn
source /opt/ros/lyrical/setup.bash
colcon build --merge-install --packages-select posim_robot_models posim_gz_tether
source install/setup.bash
```

## bluerov2 playground

The BlueROV2 leaves the surface, touches down, then rises to a depth of 2.32 m. It holds there for 4 s before descending to line up with the tunnel. Once the stern clears the far end, it turns 180° and drives forward through the same tunnel. The winch leaves the line out on the return leg, so the slack folds in the 0.17 m/s crosscurrent.

The `stage` table in `control.py` gives each phase a target position (x, y, z) in the Gazebo world frame, in metres. The companion controller integrates body-frame velocities to estimate position and uses sonar range and tether status to decide when to change phases. It sends MAVLink `MANUAL_CONTROL` commands to ArduSub SITL without uploading waypoints. ArduSub drives the thrusters. The camera records the passage.

All three demos target real time (1×). The playground keeps a 130° horizontal field of view and narrows the vertical fan to 2°. The forward sonar points 5° up to keep the lower beams off the floor.

<figure><video controls preload="none" playsinline aria-label="BlueROV2 passing through the same tunnel in both directions" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/en/tunnel.mp4"></video><figcaption>The video combines simultaneous recordings from the external Gazebo camera, the onboard ROV camera and the sonar during a single POSIM run. In the external view, the tank and tunnel walls hide parts of the tether. The 7.6 mm tether appears 14 mm thick for visibility.</figcaption></figure>

Both demos require a full POSIM setup with ROS 2, `gz-sim10`, POSIM Underwater and the Rust tether package built above. Native plugins use `.dylib` on macOS and `.so` on Linux. For the playground, put `ardusub` on `PATH`, install `numpy`, `Pillow` and `pymavlink` for Python, and leave local port 9232 free.

```bash
export BLUE="$(ros2 pkg prefix --share posim_robot_models)"
examples="$(ros2 pkg prefix --share posim_gz_tether)/examples"
ext=so
if [ "$(uname -s)" = Darwin ]; then ext=dylib; fi
export POSIM_UNDERWATER_PLUGIN="$(ros2 pkg prefix posim_gz_rendering)/lib/posim_underwater.$ext"
export GZ_IP=127.0.0.1
cd "$(mktemp -d)" || exit 1
python3 -u "$examples/bluerov2_playground/mission.py"
```

At the first warning after the return transit, the controller adjusts the target heading against the twist and keeps that correction while holding position. For comparison, run `mission.py` with `--no-twist-avoidance`. Warnings and the automatic stop stay active.

The mission starts a local Gazebo server without a GUI. To watch live, source the same workspace in a second terminal, set `GZ_PARTITION` to the printed value and `GZ_IP` to `127.0.0.1`, then run `gz sim -g`. The run directory contains navigation estimates in `nav.csv` and tether data in `cable.csv`. A tether safety event stops the mission.

## Surveying beneath MOSAiC sea ice

The ice geometry comes from a 99 × 99 crop of the original [MOSAiC sea ice observations](https://doi.org/10.1594/PANGAEA.971872) from 5 May 2020 (Anhaus et al., 2024, CC BY 4.0). The grid preserves the measured draft and the original, uneven spacing of about 0.5 m. The ice texture is illustrative. The live demo and the video use the same physically based materials for the ROV and its sonar housing.

<figure><video controls preload="none" playsinline aria-label="BlueROV2 Heavy surveying the underside of sea ice" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>The BlueROV2 Heavy passes beneath an ice ridge at a depth of 5.45 m, holds for 4 s and backs up 1.4 m. It then moves forward on the same heading, rising to a depth of 3.85 m. The multibeam sonar faces up.</figcaption></figure>

```bash
export BLUE="$(ros2 pkg prefix --share posim_robot_models)"
examples="$(ros2 pkg prefix --share posim_gz_tether)/examples"
ext=so
if [ "$(uname -s)" = Darwin ]; then ext=dylib; fi
export POSIM_UNDERWATER_PLUGIN="$(ros2 pkg prefix posim_gz_rendering)/lib/posim_underwater.$ext"
export GZ_IP=127.0.0.1
export SENSORS="$(ros2 pkg prefix --share posim_sensor_models)"
export GZ_PARTITION="ice_$$"
cd "$(mktemp -d)" || exit 1
python3 "$examples/ice_survey/scene.py" && gz sim -r world.sdf
```

In the `ice` world, the tether exits 30 cm below the ice at a depth of 1.87 m. This demo assumes a jacketed optical fiber 3 mm in diameter with a mass of 8.2 g/m. In seawater at 1,025 kg/m³ its net downward force is about 0.0094 N/m. The line gradually sags as the ROV moves away. The reel starts paying out at 0.35 N and applies 0.28 N of running resistance. When the ROV backs up, slack sinks without automatic retrieval. The display draws the line 16 mm thick. Monitor length and tension on `/ice/tether`.

## Run the winch demo

The [example world](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf) isolates the winch. A ballasted BlueROV2 sinks under its own weight and pulls line from the guide. This single-body example runs without the tunnel, autopilot or sonar.

Start Gazebo. Watch the line extend from the orange stern fitting as the ROV descends.

```bash
gz sim -r "$(ros2 pkg prefix --share posim_gz_tether)/examples/bluerov2_tether.sdf"
```

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="Yellow tether between the surface guide and the stern of the descending BlueROV2"></figure>

Wait for touchdown. In a second terminal, sample the status, start retrieval and sample again as the ROV rises.

```bash
source "$POSIM_WS/install/setup.bash"
gz topic -e -t /model/bluerov2/tether/status -n 1
gz topic -t /model/bluerov2/tether/retrieve -m gz.msgs.Boolean -p 'data: true'
gz topic -e -t /model/bluerov2/tether/status -n 1
```

Wait for `mode` to reach `min`. Release the winch to let the vehicle descend again.

```bash
gz topic -t /model/bluerov2/tether/retrieve -m gz.msgs.Boolean -p 'data: false'
```

## SDF template

Place this plugin inside the vehicle's `<model>`. Set `anchor` in world coordinates. Set `attachment` and `hull_center` in the frame of `link_name`. All three positions are in metres. Start with distinct endpoints and enough `initial_length` to span them. The 300 m setting limits payout. Keep the attachment outside the hull box by more than one cable radius.

Set the target segment length in metres with `<spacing>0.05</spacing>` as in bluerov2 playground. Halving the spacing roughly doubles the number of segments at the same deployed length. The solver adds or removes nodes as the reel moves. Check the actual node count (`nodes`) and step time in microseconds (`solver_us`) in `cable.csv`. The under-ice example uses `<spacing>0.06</spacing>`.

To adjust only the tether brightness, set `<visual_brightness>1.55</visual_brightness>` as in bluerov2 playground. The under-ice and winch demos use `1.25`. The default is 1. The range is 0 to 2. Zero hides the line while the solver keeps running. The line still responds to scene lighting. `visual_diameter` controls its drawn width in metres. Neither setting affects drag, buoyancy or the sonar.

```xml
<plugin filename="TetherSystem" name="posim::TetherSystem">
  <link_name>base_link</link_name>
  <anchor>-0.24 0 0</anchor>
  <attachment>-0.24 0 0.155</attachment>
  <hull_size>0.46 0.345 0.256</hull_size>
  <hull_center>-0.007 0 0.012</hull_center>
  <floor_z>-3</floor_z>
  <initial_length>0.75</initial_length>
  <min_length>0.75</min_length>
  <max_length>300</max_length>
  <payout_on>3</payout_on>
  <payout_off>1.8</payout_off>
  <payout_speed>1.2</payout_speed>
  <retrieve_speed>0.25</retrieve_speed>
  <retrieve_limit>38</retrieve_limit>
  <spacing>0.1</spacing>
  <substep>0.001</substep>
  <iterations>6</iterations>
  <diameter>0.0076</diameter>
  <visual_diameter>0.014</visual_diameter>
  <visual_brightness>1.25</visual_brightness>
  <twist_warning_ratio>0.8</twist_warning_ratio>
  <displaced_area>0.000043</displaced_area>
  <mass_per_m>0.055</mass_per_m>
  <ea>43000</ea>
  <ei>0.006</ei>
  <cd_normal>1.41554</cd_normal>
  <resolve_self_contact>true</resolve_self_contact>
</plugin>
```

These values describe a sinking line for this demo. Calibrate them for your cable. Use `diameter` for physics. A positive `visual_diameter` draws the line through Gazebo’s `MarkerManager`. Keep that GUI plugin in a custom world.

## How the line loads the ROV

- **Weight and buoyancy.** Downward load per metre is `(mass_per_m − density × displaced_area) × 9.81` N/m. A negative value makes the line rise. Measure dry mass per metre and displaced volume per metre separately. Added mass increases inertia by `added_mass × density × displaced_area` kg/m.
- **Current.** Rust splits water velocity relative to the moving line into normal and tangential components. Quadratic drag in each direction depends on `cd_normal` and `cd_tangent` respectively. Set `current` in world axes (m/s) or publish a `gz.msgs.Vector3d` on `/ocean_current` to replace it.
- **Stretch and bending.** The solver adds or removes segments at the guide. It solves a tridiagonal system for axial constraints with stiffness `ea` (N) and includes bending stiffness `ei` (N·m²). Smaller `spacing` (m) resolves tighter bends at higher cost. Check peak tension and contact again with finer spacing and a shorter `substep` (s) before using a longer line.
- **Twist.** The solver transports a reference frame along the line and tracks the fitting’s rotation relative to it. The restoring torque along the last segment is `−gj × twist / length` (N·m). A 180° heading change need not produce half a turn of twist.

The [Gazebo adapter](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc) passes the fitting pose to the [Rust solver](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src) before each physics update. It applies the returned force and torque at the attachment with `AddWorldWrench`.

## Read the winch and contact signals

The `status` topic carries `gz.msgs.Param`. Replace `bluerov2` in the commands if the model name changes.

| Signal | Interpretation |
| --- | --- |
| `mode`, `length` | At `payout_on` (N) the drum starts paying out. Below `payout_off` it slows to a stop. `max` means all available line is out. Length is in metres. |
| `anchor_N`, `peak_N` | Mean guide load and highest segment tension over the physics step. Retrieval slows under load, stalls at `retrieve_limit` and resumes when the load drops. It stops at `min_length`. |
| `floor_drag_N`, `self_N`, `hull_N` | Seabed friction, line self-contact and hull contact loads. Set `floor_z` to the seabed height and fit the moving box with `hull_size`. |
| `twist`, `wrap` | Signed axial twist and a local measure of bending around obstacles, both in radians. These angles cannot identify a knot. |
| `twist_ratio`, `twist_warning` | The ratio is `abs(twist) / max_twist`. The warning is `true` when the ratio reaches or exceeds the threshold. The playground logs both values in `cable.csv`. |

For a tunnel, add `<mesh_model>tunnel</mesh_model>` inside the plugin and supply a static model named `tunnel` with a triangle mesh collision. Use `<cylinder_model>post</cylinder_model>` for a static cylindrical collision. List each obstacle explicitly. Visual geometry alone cannot block the line.

By default, self-contact stops the simulation. The template enables `resolve_self_contact` so slack can buckle, touch and slide with friction. Deep unresolved overlap can still stop the run. Check `event` for the cause. The plugin also stops Gazebo at `max_tension` (N), `max_twist` (absolute radians) or `max_wrap` (radians).

Use `max_twist` to set the stop angle. Its default is 4π rad (two turns). The playground sets 3.14 rad (about half a turn). Set the warning threshold in the plugin SDF with `<twist_warning_ratio>0.8</twist_warning_ratio>` (default). Choose a value strictly between 0 and 1. The reel does not unwind the cable automatically.
