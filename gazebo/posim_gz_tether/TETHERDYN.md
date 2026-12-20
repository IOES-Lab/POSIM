# TetherDyn

[TetherDyn](https://github.com/IOES-Lab/TetherDyn) simulates a cable and
winch in Rust. The `posim_gz_tether` Gazebo system supplies the vehicle pose
and applies the returned force and torque. You can also drive the solver
from Rust, C or C++ without Gazebo or ROS.

## Get the solver

POSIM pins the solver in the `tetherdyn` Git submodule. From the POSIM root,
run these commands after cloning or switching revisions.

```sh
git submodule update --init -- gazebo/posim_gz_tether/tetherdyn
cd gazebo/posim_gz_tether
```

For an offline build, include the populated `tetherdyn` directory when
copying the source. A Git archive of POSIM alone omits the submodule files.
The commands below start in `gazebo/posim_gz_tether` unless noted otherwise.

## Use the solver in Rust

Add a path dependency to your program's Cargo.toml. Set the path to the
submodule relative to your manifest.

```toml
[dependencies]
tetherdyn = { path = "../posim_gz_tether/tetherdyn" }
```

```rust
use tetherdyn::{Config, Input, System};

fn main() -> Result<(), &'static str> {
    let mut pose = Input {
        end: [4., 0., 0.],
        rotation: [1., 0., 0., 0.],
        flow: [0.; 3],
        dt: 0.002,
        retrieve: false,
    };
    let mut line = System::create(Config::default(), &pose)?;
    for i in 1..=500 {
        pose.end[0] = 4. + 0.1 * i as f64 * pose.dt;
        let step = line.advance(&pose, &[])?;
        println!("{} {} {}", step.length, step.anchor_load, line.nodes().len());
    }
    Ok(())
}
```

Run `cargo test --locked --offline` in `tetherdyn` to exercise the solver.
Use `cargo doc --no-deps --offline --open` for the Rust interface.

## Compare two slack lines

Run `tetherdyn/examples/slack.rs` twice with different bending
rigidities EI in N m². The example moves one end of a submerged 4 m line
sideways through five cycles in 10 s. Both runs start 3 m from the guide.

```sh
cargo run --manifest-path tetherdyn/Cargo.toml --locked --offline --release \
  --example slack -- 0.01 > soft.csv
cargo run --manifest-path tetherdyn/Cargo.toml --locked --offline --release \
  --example slack -- 0.04 > stiff.csv
```

Plot `mid_z_m` against `time_s` to compare the vertical motion. Compare
`end_y_m` and `mid_y_m` to see how the midpoint follows the attachment.
Each file has 500 samples at 50 Hz. The solver takes four 1 ms substeps
per 4 ms input. The guide load in each row averages the last 4 ms.

The midpoint stays at node 10 because this example has 20 equal spans
and a fixed deployed length. Payout or local refinement changes that
mapping. To estimate EI, fit positions on a calibration run and compare
both positions and loads on a different run. Drag, buoyancy and the end
fitting can also affect the inferred value.

## Install the C interface

Use Cargo, CMake 3.18 or later and C and C++ compilers. Build the static
library and run the C example from the plugin directory.

```sh
cmake -S . -B build -DTETHERDYN_STANDALONE=ON -DBUILD_TESTING=ON \
  -DCMAKE_INSTALL_PREFIX="$PWD/install"
cmake --build build
(cd build && ctest --output-on-failure)
cmake --install build
```

Include `tetherdyn.h` and link with `libtetherdyn.a`.
For example, on macOS with the default library directory, run

```sh
cc -std=c11 -Iinstall/include tetherdyn/examples/tetherdyn.c -Linstall/lib -ltetherdyn -lm -o example
./example
```

For a CMake project with an executable target named `vehicle`, add

```cmake
find_package(TetherDyn 1.2.0 EXACT CONFIG REQUIRED)
target_link_libraries(vehicle PRIVATE TetherDyn::TetherDyn)
```

Pass `-DCMAKE_PREFIX_PATH=/absolute/path/to/install` when configuring the
project. You can move the entire install directory and configure again.
Use a dedicated prefix if you plan to remove the library later.

Use the header from the same build as the library. Each successful
`tether_create` call gives the caller one handle. Check for a null handle,
serialize calls on each handle and call `tether_destroy` once. A nonempty
`event` ends the simulation. Later steps return that reason without advancing
the line. Create a new handle to start again. The Gazebo plugin uses the same
interface. Leave `TETHERDYN_STANDALONE` off for the normal Gazebo build.

## Choose the boundary conditions

- Set the fixed guide position and deployed length in metres. With the default
  configuration the guide is at the origin and the line is 4 m long. Specify
  mass per length in kg/m, displaced area in m² and axial stiffness in N. If
  you change the diameter, update the displaced area for the cable you model.
- A slack line starts on a circular arc. It bows upward when displaced water
  outweighs the cable and downward otherwise. Nearly vertical spans start
  with a lateral arc. Allow transients to decay before measuring steady loads.
- Supply the attachment position in world axes, vehicle orientation as a
  unit quaternion in wxyz order, water velocity in m/s and a positive time
  interval in seconds. The initial pose defines zero twist. Use a small enough
  interval to resolve motion and contact. The solver interpolates the position
  over substeps. It samples orientation once per call.
- Supply cylinders with unit axes, or set a static mesh with three world
  vertices per triangle. To omit cylinders in C pass NULL and a zero count.
  The mesh is copied. Node positions are borrowed and ordered from the guide
  to the vehicle. Read the count again after every step since payout, retrieval
  and local refinement can change it.
- A true retrieval flag requests winding in under the load limit. Otherwise
  the winch can hold or pay out according to the guide load. Read the mode and
  deployed length after each step. The default properties and trip limits are
  simulation settings. Choose values for the cable and winch you are modelling.

## Interpret a successful step

The returned force (N) and torque (N m) act on the vehicle in world axes.
The guide load is the mean over internal steps. The peak load is the maximum
along the line and across those steps. Read floor, hull and self-contact loads
separately. Twist (rad) accumulates rotation about the terminal tangent relative
to a frame transported along the line. Wrap (rad) describes bending around
obstacles. Neither quantity identifies a knot. The warning helper compares
absolute twist against a fraction of a positive stop limit. Check the step
result for hard stops even when the warning is clear.

## Model a line that crosses the water surface

The solver assumes full immersion unless you specify a flat water surface.
After creating the line, call `line.set_water_level(z)` in Rust or
`tether_set_water_level(line, z)` in C. In Gazebo set `<water_level>` in the
plugin configuration. Use the world height in metres. A nonfinite height
leaves the previous setting in place and returns false from the setter.

Each substep starts by integrating the wet portion of each straight span
with linear nodal weights. A horizontal span exactly on the surface counts
as half wet. Only the wet fraction contributes buoyancy, drag and added
mass. The whole cable retains its weight and structural mass. The initial
arc still uses fully submerged properties. Allow time for it to adjust.
This approximation omits waves, air drag and water-entry impulses.
The force at the attachment includes the reaction from the last bend.

## Check a warning and a stop

Run `./build/tetherdyn/tether_example` after the standalone build. The first
exercise pulls the attachment 0.1 m and checks that the winch pays out.
The second rotates the attachment about a straight, single-span line. The
warning starts at 0.8 rad and the stop limit is 1 rad. Expect these samples.

```text
17 nodes, 4.099 m deployed, 6.269 N at guide, twist warning 0
0.75 rad, warning 0, event none
0.85 rad, warning 1, event none
1.05 rad, warning 1, event twist
```

The example exits successfully only if both exercises pass, including
a check that the first stop stays latched. These angles exercise the
interface. Select limits independently for your own simulation.

## Read the final load record

Rust returns an error on a stop. In C check `event` and
`tether_last_duration(line)`. The latter gives the interval in seconds
covered by the load averages. Gazebo records it as `load_duration_s`.
The log timestamp is the simulator update time. The logged position is
the last computed attachment position. Gazebo never applies a stopped
step's wrench to the vehicle.

A positive interval includes the internal step that tripped the limit.
Force, guide tension and contact loads are means over that interval.
Peak, strain, contact count and wrap are maxima and gap is the minimum.
Only a successful step or a twist trip has a new twist, warning state
and torsional moment. An earlier trip reports only the mean hull moment
in the torque field. With a zero interval, use only the stop reason.
This covers rejected input, an interrupted mesh solve and calls after
a stop. Destroy the handle before starting a new run.


## Review a playground flight

The BlueROV2 playground keeps navigation samples in memory during the
time-limited mission. It writes the rows to `nav.csv` on exit, including
after a trip. Wait for the process to exit before reading the file.
A forced process termination can leave only the header. The separate
`truth.csv` log still records samples during the flight.
