# Oculus M1200d tank comparison on native macOS

The horizontal aluminum rod pivots about its left end. One high-frequency zero-degree recording sets the rig position, rod reflectivity and one common gain. The two low-frequency cases use that calibration at 15° and 30°. The evaluation uses the central lower beam (index 127 of 256), on each acquisition's own range array. The results below are pressure magnitudes on the fitted device-code scale. The Oculus image codes have no retrieved absolute acoustic calibration.

| Native Metal, pings 100–199 | Rod range (m) | Rod level (dB) | Far-wall range (m) | Far-wall level (dB) | Tank background (dB) |
|---|---:|---:|---:|---:|---:|
| HF, 0° | 0.508652 | 37.011 | 1.614045 | 41.810 | −27.187 |
| LF, 15° | 0.533690 | 38.067 | 1.621020 | 48.408 | −16.214 |
| LF, 30° | 0.553641 | 36.907 | 1.621020 | 48.409 | −16.599 |

A profile is the arithmetic mean of complex magnitudes in each range bin over 100 pings. The rod maximum is taken between 0.45 and 0.56 m in HF0 and LF15 and between 0.50 and 0.62 m in LF30. The far-wall maximum uses 1.54–1.68 m throughout. The background is the median of that same linear profile over 0.80–1.20 m. All levels use 20 log10 after averaging. These ranges correspond to the features labeled in the original comparison. A wider HF0 rod gate would also include a later echo near 0.567 m. The ambient tank return was excluded from fitting. The small simulated background gives much greater peak-to-background contrast than the recording.

## Fixture, sensor and fit

The supplied 2021 lab report's fixture diagram on page 8 labels a 7-inch-long, 4-inch-diameter horizontal rod whose left end stays in the 50 cm plane. The tank inner diameter is 92 inches and the water depth is 48 inches. The reconstruction sets the sensor and rod center 0.60 m above the floor, on a level boresight. The fitted 50 cm plane offset is an effective correction from the nominal fixture and the simulator's binning and scattering. There is no direct metrology of the underwater sonar face or angular mounting. The original slide experiment reported historical reflectivities of 0.1 (rod) and 2.0 (tank). The 2025 paper reports 0.1 and 0.2. The constants below were fitted for this release's forward model. [Choi et al., 2025, Section 3](https://doi.org/10.3390/s25051516) · [Historical model archive](https://github.com/IOES-Lab/nps_uw_multibeam_sonar/tree/47dae1f2896ba124e2fb8a10e03109d80f4648cd)

1. The initial HF0 scene placed the sensor at X = −0.50 m and the rod center at X = 0. Its two labeled simulated peaks were 0.451819 and 1.676561 m. The measured HF0 peaks were 0.510072 and 1.615466 m. The range residuals set sensor X = −0.438905 m and rod-center distance = 0.558253 m at zero degrees. The native replay then placed both echoes within half an HF bin of the marked measurements.
2. In the fitted tank frame the fixed cap center is (0.1193484, 0.0889, 0.60) m. +X points forward and +Y points left. For rod length L and yaw θ, the center moves to (0.1193484 + L sin(θ)/2, L[1−cos(θ)]/2, 0.60) m. The LF acquisition changes only mode and rod angle. All calibrated SDF hashes and parameters were written before either new LF simulation. Other project comparisons had previously examined the LF recordings.
3. Each HF0 material was independently excited at 0.001 and unit pressure gain for 200 matched-speckle pings. Using pings 0–99 only, the predicted complex pressure is wall response plus a positive multiple of the rod response. The multiplier scales with the square root of its reflectivity. The rod/wall peak contrast fixes their ratio. Holding the wall coefficient at 0.001, one common pressure gain sets the absolute level. The resulting rod coefficient is 0.000013890207810618449 and sensorGain is 0.21019978821277618. These effective values incorporate the unknown device-code scale. Source level remains 170 dB for every case. The fitted HF0 levels were 38.191120 and 42.011545 dB.
4. Both LF modes and the independent HF speckle evaluation use the frozen parameters and frames 100–199. The HF geometry, gain, and material fits consume no LF amplitude or range data. All six unit-material series are included for clearly identified secondary analyses.

| Sensor property | HF | LF |
|---|---:|---:|
| Recorded center frequency | 2,098,880.5 Hz | 1,196,808.5 Hz |
| Recorded native image | 256 beams × 703 bins | 256 beams × 400 bins |
| Fan azimuth × elevation | 60° × 12° | 130° × 20° |
| Recorded receive width | 0.4° | 0.6° |
| Effective simulator bandwidth from recorded bin spacing | 263,933.1395 Hz | 150,368.2840 Hz |
| Native simulator sample spacing | 2.84163 mm | 4.98775 mm |
| Native simulated central bearing | −0.11765° | −0.25490° |
| Central bearing in the recordings | −0.11° | −0.20° |

The release legacy beam-correction model uses a uniform 256-beam angular grid and 102 elevation samples with stride one. Recorded physical beamwidths are metadata. They cannot be independently specified in this forward model. Its clock starts range bins at zero; recorded bin centers start half a bin later. The recordings store zero in the sound-speed field. The reconstruction uses 1,500 m/s, fixed 0.0354 dB/m absorption, common seed 12345, and typed per-ping indices. Device pulse width, emitted source calibration, analog filtering and receiver gain are unknown. The scene contains first-hit geometry only. The tank floor is outside the selected rays; the rig, free-surface multipath, reverberation and measured receiver noise are absent. The recorded interpeak background therefore has a different physical origin from the simulated response.

## Files and reproduction

- `worlds/*-calibrated.sdf` plus the corresponding `inputs/<case>/diagnostic/reflectivity.bin` specify each comparison. The mesh in `assets` is portable. The stock release assigns 0.001 to every surface. Launching an SDF alone therefore produces the uniform-material control. The supplied experimental material-loader patch selects a verified coefficient plane immediately before the unchanged production solver. It validates its size and range. The second instrumentation patch records one dispatch and its output.
- `captures/<case>/diagnostic` contains native unit-gain geometry plus a uint8 material ID map. Class 1 means rod, class 2 means tank wall, class 0 is unused. Removing the rod from an otherwise identical control independently identifies its pixels. Every changed depth agrees with a bounding-sphere test around the modeled rod. `captures/<case>-calibrated/material` contains the live nine input files plus the complete complex echo at frame 3, the matched ROS float32 dB image, range/angle coordinates and launch logs.
- `inputs/<case>/diagnostic` is the portable backend replay boundary. `input.txt` contains the scalar fields. The eight little-endian float32 arrays are depth [102,256], normal [102,256,3], reflectivity [102,256], matrix [256,256], window and ranges [N], receiver angles [256] and elevation angles [102]. N is 703 or 400. The legacy solver uses the native frozen correction matrix. Receiver angles are included as output coordinates. The files are distinct for each condition.
- `results/<case>/samples.npz` contains 200 pings on the two central beams (array `central_complex[ping,central beam,range]`), one complete complex frame at index 3, all-beam mean power, axes and frame indices. CSV profiles and JSON metrics include both 100-ping subsets. `basis/<case>/{rod,wall}.npz` holds the matched independent material responses. `full-complex/<case>` contains four lossless 50-ping NPZ downloads per case, each with `complex_spectrum[ping,beam,range]` as complex64 and `frame_indices`. The large downloads are distributed separately from the core ZIP. Their per-file hashes, raw-stream hash and verification records are included in the core package.
- `proofs/native-verification.json` compares fresh calibrated Gazebo ROS runs with an independent release-backend replay on Apple M3 Max. All nine inputs and every full-frame complex value at index 3 matched byte for byte for all three cases. The worst raw ROS intensity residual was 0.00000461 dB across 384,768 cells. The second recording driver preserved both central beams and all-cell mean power over all 200 pings exactly.
- `provenance` records dependency tree identity, executable hashes, acquisition templates, the measured HF fit rows, machine and source details. The source report and private ROS bags are identified by the accompanying measurement materials.

Run the following commands from an extracted copy. Python 3.11+ and NumPy suffice to verify the frozen data. Rebuilding the simulation uses the pinned source, OpenCV core and the native Gazebo/ROS/Metal dependencies listed in `provenance/build.json`. Commands use a clean build/output directory.

```sh
shasum -a 256 -c SHA256SUMS
python3 scripts/verify-native.py
python3 scripts/tank-mesh.py
python3 scripts/regenerate-rig.py
python3 scripts/verify-native.py

git clone https://github.com/IOES-Lab/POSIM.git release-source
export POSIM_SOURCE="$PWD/release-source"
git -C "$POSIM_SOURCE" checkout --detach e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba
# SDKROOT must be a compatible Xcode SDK; this run used MacOSX15.2.sdk.
cmake -S scripts/driver -B replay-build -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_OSX_SYSROOT="$SDKROOT" -DPOSIM_SOURCE="$POSIM_SOURCE"
cmake --build replay-build -j4
exe="$PWD/replay-build/oculus_replay"
for c in hf-0deg lf-15deg lf-30deg; do
    python3 scripts/run-kernel.py basis "$c" --exe "$exe"
done
python3 scripts/fit-hf.py
for c in hf-0deg lf-15deg lf-30deg; do
    python3 scripts/run-kernel.py inputs "$c"
    python3 scripts/run-kernel.py mixed "$c" --exe "$exe"
    python3 scripts/full-archive.py "$c" --exe "$exe"
done
```

To recapture the real geometry and ROS output, prepare a matching native Gazebo/ROS prefix, POSIM dependency overlay and a fresh scratch directory. Configure their environment as for the installed sensor, including `PATH`, `CMAKE_PREFIX_PATH`, any `CV_BRIDGE_PREFIX`, and `POSIM_SDK`, `POSIM_OVERLAY`, `OCULUS_WORK_DIR`. `scripts/build-macos.sh` builds stock, boundary-recording and material-loader sensor dylibs. The capture script launches an isolated Gazebo partition and a ROS subscriber before simulation startup. Each run needs its own empty output directory. Example for the low-frequency 30° case:

```sh
bash scripts/build-macos.sh -DCMAKE_OSX_SYSROOT="$SDKROOT"
bash scripts/capture-macos.sh lf-30deg diagnostic 190 "$OCULUS_WORK_DIR/geom-lf30"
bash scripts/capture-macos.sh lf-common-wall diagnostic 191 "$OCULUS_WORK_DIR/wall-lf"
python3 scripts/material-mask.py "$OCULUS_WORK_DIR/geom-lf30" "$OCULUS_WORK_DIR/wall-lf" \
  worlds/lf-30deg.sdf "$OCULUS_WORK_DIR/lf30-mask.json"
export POSIM_OCULUS_MATERIAL_MAP_FILE="$PWD/inputs/lf-30deg/diagnostic/reflectivity.bin"
bash scripts/capture-macos.sh lf-30deg-calibrated material 192 "$OCULUS_WORK_DIR/live-lf30"
cmp "$OCULUS_WORK_DIR/live-lf30/dispatch-cf32.bin" captures/lf-30deg-calibrated/material/dispatch-cf32.bin
```

For LF15 pair `lf-15deg` with `lf-common-wall`; for HF0 pair `hf-0deg` with `hf-0deg-wall`. Select the matching calibrated SDF and map in each case. Runtime and storage measurements in these files describe evidence collection with concurrent jobs. Use a dedicated timing protocol for speed comparisons.
