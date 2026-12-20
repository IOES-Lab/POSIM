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

## Run without Gazebo

The [TetherDyn guide](https://github.com/IOES-Lab/TetherDyn/blob/3e434868dda0debfa5ca258e55818d994bf312c9/README.md)
describes the Rust and C interfaces, configuration, and slack-line examples.
Run its commands from `tetherdyn/`. For a Rust application next to
`posim_gz_tether`, set the dependency path to `../posim_gz_tether/tetherdyn`.

## Build the standalone library from the plugin directory

Use Cargo, CMake 3.18 or later and C and C++ compilers. Build the static
library and run the C example from the plugin directory.

```sh
cmake -S . -B build -DTETHERDYN_STANDALONE=ON -DBUILD_TESTING=ON \
  -DCMAKE_INSTALL_PREFIX="$PWD/install"
cmake --build build
(cd build && ctest --output-on-failure)
cmake --install build
```

Run `./build/tetherdyn/tether_example` to check payout and twist thresholds.
An external CMake project can use `find_package(TetherDyn 1.2.0 EXACT CONFIG REQUIRED)`
and link `TetherDyn::TetherDyn` with this install prefix on `CMAKE_PREFIX_PATH`.
For Gazebo, leave `TETHERDYN_STANDALONE` off. The normal plugin build links
the solver privately and does not install its C headers or archive.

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
