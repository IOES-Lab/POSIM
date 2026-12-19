# TetherDyn

TetherDyn is the Rust cable and winch solver in `posim_gz_tether`. The Gazebo
system supplies the vehicle pose and applies the returned force and torque.
You can also drive the same solver from a Rust, C or C++ program without
starting Gazebo or installing ROS.

## Use the solver in Rust

Add a path dependency to your program's Cargo.toml. Set the path to this
directory relative to your manifest.

```toml
[dependencies]
tetherdyn = { package = "posim_gz_tether", path = "../posim_gz_tether" }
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

Run `cargo test --locked --offline` in this directory to exercise the solver.
Use `cargo doc --no-deps --offline --open` for the Rust interface.

## Install the C interface

Use Cargo, CMake 3.16 or later and C and C++ compilers. From this directory,
build the static library and run the [C example](examples/tetherdyn.c).

```sh
cmake -S . -B build -DTETHERDYN_STANDALONE=ON -DBUILD_TESTING=ON \
  -DCMAKE_INSTALL_PREFIX="$PWD/install"
cmake --build build
(cd build && ctest --output-on-failure)
cmake --install build
```

Include [tetherdyn.h](include/tetherdyn.h) and link with `libtetherdyn.a`.
For example, on macOS with the default library directory, run

```sh
cc -std=c11 -Iinstall/include examples/tetherdyn.c -Linstall/lib -ltetherdyn -lm -o example
./example
```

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
