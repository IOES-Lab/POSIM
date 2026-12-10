# Oculus M1200d tank worlds and native macOS captures

Four static Gazebo worlds exercise the installed POSIM 1.2.0 sonar sensor at commit `e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba`. Each case includes a real Gazebo geometry capture, a complex WGPU/Metal echo, its published ROS 2 float32 dB image, the published bearing/range vectors, and eight full images from a separate stock sensor process. The fourth stock ping and the instrumented frame at index 3 agree byte for byte in all four worlds. Evaluating `20*log10(abs(z))` from complex64 in double precision agrees with published dB within 0.000007 dB across all cells. The native forward path runs on an Apple M3 Max with macOS 27.0.1 arm64, Gazebo Sim 10.5.0, OGRE-Next 2.3.3 and ROS 2 Lyrical. [Numerical verification](verification.json) · [Build identity and installed binary SHA-256](provenance/build.json)

## Worlds and settings

| World | Center frequency | Horizontal × vertical fan | Receivers × ranges | Assumed effective sampling bandwidth | Range step |
|---|---:|---:|---:|---:|---:|
| [HF, rod at 0°](worlds/hf-0deg.sdf) | 2.1 MHz | 60° × 12° | 512 × 709 | 265.500 kHz | 2.82486 mm |
| [LF, rod at 15°](worlds/lf-15deg.sdf) | 1.2 MHz | 130° × 20° | 512 × 709 | 265.500 kHz | 2.82486 mm |
| [HF, recorded sample counts](worlds/hf-0deg-acq.sdf) | 2,098,880.5 Hz | 60° × 12° | 256 × 703 | 263.933 kHz | 2.84163 mm |
| [LF, recorded sample counts](worlds/lf-15deg-acq.sdf) | 1,196,808.5 Hz | 130° × 20° | 256 × 400 | 150.368 kHz | 4.98775 mm |

The first two follow the nominal instrument specifications and use the historical HF model's 265.5 kHz for both conditions. The supplemental `-acq` worlds inherit measured frequencies, array sizes and range increments from the archived ROS messages. Their effective bandwidth is calculated as 1500 m/s divided by twice the range increment. The original recordings provide no acoustic bandwidth or nonzero sound-speed value. This parameterization changes the modeled pulse. Differences between nominal and supplemental worlds therefore combine receiver count, bandwidth, center frequency and sample grid.

All worlds use 102 elevation rays, stride 1, 1500 m/s, 170 dB source level, unit pressure gain and seed 12345. The 5 Hz publishing rate keeps production geometry static for deterministic replay. The upper camera at 3 m starts the macOS rendering system. It has no geometry in the fan. The historical HF depth sensor used 256 × 102 pixels and gain 1. The current nominal grids use the paper's listed 512 beams and retain 102 as a sampled elevation count. The historical model also listed 150 dB and a 1.2 m maximum. Here the paper's 170 dB and the plotted 2 m span set the nominal runs. [Choi 2025, Section 3 and Table 1](https://doi.org/10.3390/s25051516) · [Pinned original sensor](provenance/upstream-sensor.xml)

The active paper geometry is a 92-inch-diameter tank with 48 inches of water and a 4-inch-diameter, 7-inch-long 6061 aluminum cylinder. The rod center is at `(0,0,0.6)` m, horizontal along the tank's Y direction in the HF condition and yawed by +15° in LF. The source lies at `(-0.5,0,0.6)` m, facing +X. Thus the quoted 0.50 m is interpreted as center to center. For the perpendicular HF cylinder this puts the near face at 0.4492 m, before range binning. The exact sonar-face reference, measured rod center, sign or plane of tilt, mount pitch and water conditions were not recovered. This choice was fixed before comparison. The public historical world independently places the sonar at a 0.50 m horizontal offset from tank center and height 0.60 m, with a −0.1 rad model pitch. It also contains a displaced rod-model pose and mesh offsets. It supplies a reference for the stand-off and height, while the reconstruction uses a centered, level boresight. [Pinned original world](provenance/upstream-world.xml) · [Available historical model files](https://github.com/IOES-Lab/nps_uw_multibeam_sonar/tree/47dae1f2896ba124e2fb8a10e03109d80f4648cd)

The portable binary STL has a circular inner wall of radius 1.1684 m and an upward-facing floor. It has 360 equal angular facets and an open top. The direct central path to the unobstructed far wall is 1.6684 m. The rod occludes the central horizontal rays, while adjacent rays and the receive correction can still contribute to center-beam tank echoes. The two lowest-magnitude center bearings are recorded separately in `verification.json`. For HF nominal they are ±0.05871°, LF nominal ±0.12720°, HF supplemental ±0.11765°, and LF supplemental ±0.25490°. The measured central directions are ±0.11° and ±0.20°. The measured starts are 1.42081 and 2.49388 mm. POSIM's uniform grids start at zero and end at 1.994823 and 1.990114 m in the supplemental cases.

Both nominal and supplemental runs use the production legacy beam correction shared by all three backends. Its nominal receive width in the published ping is fan width divided by receiver count minus one. The measured device reports horizontal receive widths of 0.4° HF and 0.6° LF. POSIM's optional physical directivity mode takes an explicit width and switches the forward model, and the simplified CPU cannot run that mode. The experimental paper also used different reflectivities for the rod (0.1) and tank (0.2). The released renderer assigns 0.001 to every surface, verified in each captured reflectivity buffer. Its absorption is a fixed 0.0354 dB/m. These worlds include the first visible surface on each ray. Tank reverberation, surface multipath, mounting hardware, measured transducer response and the device image-processing chain are outside the simulation. No geometry or gain has been fitted to the experimental echo levels. [Release sensor code](https://github.com/IOES-Lab/POSIM/blob/e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba/gazebo/posim_gz_multibeam_sonar/multibeam_sonar/MultibeamSonarSensor.cc)

## Data layout

Each `captures/<world>/diagnostic/` contains the production call to `SonarComputeBackend::Compute` at frame 3 and its return. Binary files are little endian, contiguous and C row-major.

| File | Type and axes |
|---|---|
| `input.txt` | Scalar parameters, seed, frame, readout mode and Gazebo timestamp |
| `depth.bin`, `reflectivity.bin` | float32 elevation rows × geometry columns |
| `normal.bin` | float32 elevation rows × geometry columns × 3 normal components |
| `matrix.bin` | float32 receiver × receiver, exactly as supplied to the backend |
| `receiver.bin`, `elevation.bin` | float32 angle vectors in radians |
| `window.bin`, `ranges.bin` | float32 spectral window and range-bin centers in meters |
| `dispatch-cf32.bin` | complex64 receiver × range |
| `published-db.npy` | NumPy float32 receiver × range. ROS `ProjectedSonarImage` data decoded from range-major wire order |
| `axes.json`, `messages.jsonl` | Published unit direction vectors, range values, frame ID, timestamps, arrival indices |

Each `stock/` has the same metadata and eight full `published-00.npy` through `published-07.npy` frames. Process logs include selected renderer, actual dyld loads, sensor settings and subscription completion. Machine-local path prefixes and unrelated dyld loads are omitted. The SDK also logs duplicate descriptor registrations during startup. All eight sessions delivered the expected ROS messages.

## Reproduce on native macOS

Use the released ROS 2 Lyrical/Gazebo Jetty toolchain with its environment sourced, a working GUI-capable Metal adapter, native SDK Ruby and Python, and installed POSIM `wgpu_vendor`, `posim_interfaces` and `multibeam_sonar_system` dependencies. `provenance/build.json` records the Git tree identities shared by those installed dependencies and this release. Set `POSIM_SOURCE`, `POSIM_SDK`, `POSIM_OVERLAY`, `OCULUS_WORK_DIR`, and, if separately installed, `CV_BRIDGE_PREFIX` to absolute local directories. Use a fresh work and result directory. Supply the same CMake toolchain options as the native installation.

```bash
python3 scripts/make-worlds.py
python3 scripts/make-acquisition-worlds.py
bash scripts/build-macos.sh -DCMAKE_OSX_SYSROOT="$SDKROOT" \
    -DCMAKE_TOOLCHAIN_FILE="$CMAKE_TOOLCHAIN_FILE"
for world in hf-0deg lf-15deg hf-0deg-acq lf-15deg-acq; do
    bash scripts/capture-macos.sh "$world" diagnostic 160 "$OCULUS_WORK_DIR/results/$world/diagnostic"
    bash scripts/capture-macos.sh "$world" stock 161 "$OCULUS_WORK_DIR/results/$world/stock"
done
python3 scripts/verify.py "$OCULUS_WORK_DIR/results" verification-rebuilt.json
```

For existing captures, run `python3 scripts/verify.py captures verification-rechecked.json` and compare it to `verification.json`. The script checks all file shapes, finite geometry, uniform material, complete bearing/range axes, complex-to-published level conversion and identical full stock pressure-level images. The unmodified sensor and the diagnostic overlay were built separately. The [diagnostic patch](scripts/diagnostic.diff) copies existing buffers immediately before and after the backend call.
