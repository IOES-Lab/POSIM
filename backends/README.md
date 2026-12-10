# Oculus backend replays

Each replay starts at the production sensor's compute dispatch in POSIM commit `e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba`. Four Gazebo dispatches reproduce the two tank conditions using two sampling configurations. The unqualified condition names use the 512-beam simulation grid. The `-acq` suffix identifies the supplementary 256-beam simulations sampled at the original recording's range interval. The corresponding worlds and native captures are under `../simulation`.

| Condition | Frequency | Rod yaw | Beams × elevation rays × range bins | Central beam IDs (zero-based) |
|---|---:|---:|---:|---|
| hf-0deg | 2.1 MHz | 0° | 512 × 102 × 709 | 255, 256 |
| lf-15deg | 1.2 MHz | 15° | 512 × 102 × 709 | 255, 256 |
| hf-0deg-acq | 2.0988805 MHz | 0° | 256 × 102 × 703 | 127, 128 |
| lf-15deg-acq | 1.1968085 MHz | 15° | 256 × 102 × 400 | 127, 128 |

## Inputs and computation

The C++ driver invokes the release's `CreateComputeBackend` and `Compute` with the exact dispatched depth, three-component normals, reflectivity, beam-correction matrix, elevation centres, window and range samples. The nine source-input SHA-256 digests in each run metadata file and in `INPUTS.sha256` also cover the receiver bearings and scalar parameters. Every backend receives 102 elevation rows at stride 1. All four captures use their world's uniform reflectivity, sensor gain 1 and source level 170 dB. The row-major complex64 output is in the model's native pressure units. Receiver indices and published bearings follow the captured sensor axis.

The CPU backend has a deterministic solution for each fixed input, so each simulation uses one CPU ping. A separate four-ping repeat in each condition matched the published single ping across both central beams, the complete reference frame and the full-frame mean power (`receipts/mac-cpu-repeat.json`). Metal uses the release's input seed 12345 and frame indices 0 through 99 to select successive speckle realisations. The fourth ping (zero-based index 3) reproduces all complex samples of the Gazebo capture byte for byte in each condition. CUDA uses its production `randomizeSpeckleNoise` setting and seeds CURAND with `time(NULL)` in the device wrapper. Before starting the next CUDA call, the driver waits for the WSL wall clock to advance past the preceding call's end second. The recorded start and end seconds bound the seed used by each call. The `seed 12345` line in the replay log records the common input field. CUDA selects its actual seed from the clock when randomization is enabled. The collector checks disjoint seed intervals and SHA-256 uniqueness of all 100 paired central-beam returns. The same ping index on CUDA and Metal identifies different speckle realisations.

## Result files

Under `results/<condition>/`, each backend has a losslessly compressed NumPy archive, a run metadata JSON, a ping timing CSV, and the backend execution log. The retained quantities support both a centreline comparison and a whole-frame mean-power image. `verification.json` lists the measured archive bytes, input fingerprints and CUDA seed-interval results. `PUBLIC-FILES.txt` lists the delivered files. `SHA256SUMS` hashes every listed file except itself.

| NumPy key | Units | Shape and meaning |
|---|---|---|
| `central_complex` | model pressure | complex64 in ping, central beam, range order, with the exact real and imaginary samples for each ping |
| `mean_power` | model pressure squared | float64 in beam, range order, arithmetic mean of squared complex magnitudes across pings |
| `reference_frame` | model pressure | complex64 in beam, range order for one complete frame |
| `reference_frame_index` | ping index | 3 for GPUs, 0 for CPU |
| `central_beam_ids`, `frame_indices` | zero-based indices | ordered indices used in the arrays |
| `range_m`, `bearing_rad` | metres, radians | captured range axis and receive bearing centres |

Use `10*log10(mean_power)` for mean-power dB. Unscaled simulator levels and measured integer device codes have separate amplitude references. The full frame array stores the indicated reference ping; the complete sequence for both central beams and the full-frame aggregate store the quantities used in the comparison. Ping times are backend-internal measurements from this capture exercise. The run included GPU initialisation and shared machine activity.

## Build, replay and verify

Use Python 3.11 or later with NumPy, Git, CMake, a C++17 compiler, OpenCV core and Cargo. Set `SRC` to a clean POSIM checkout at the recorded revision, and run from this directory. Each output directory may contain files from the other backends.

```sh
git -C "$SRC" rev-parse HEAD
cmake -S driver -B replay-build -DPOSIM_SOURCE="$SRC" -DCMAKE_BUILD_TYPE=Release
cmake --build replay-build --parallel 2
python3 run.py cpu ../simulation/captures/hf-0deg/diagnostic rerun/hf-0deg \
  --binary replay-build/oculus_replay --host 'Apple M3 Max, macOS arm64'
WGPU_BACKEND=metal python3 run.py wgpu ../simulation/captures/hf-0deg/diagnostic rerun/hf-0deg \
  --binary replay-build/oculus_replay --host 'Apple M3 Max, macOS arm64'
```

For the NVIDIA machine add `-DREPLAY_CUDA=ON -DCUDAToolkit_ROOT=/usr/local/cuda-13.2 -DCMAKE_CUDA_ARCHITECTURES=75` when configuring. Run `python3 run.py cuda` with the same argument order. Change the case name for the other conditions. `verify.py` validates the published 12 archives against the delivered scene files and checks the three backend input fingerprints per condition. The collector checks hardware identity for this evidence set and compares Metal's reference frame with the Apple M3 Max capture.

```sh
python3 verify.py
```

The macOS build compiled the production C++ sources and reused the Apple static archive from a donor with the same full Rust crate Git tree, including Cargo.toml and Cargo.lock. On the Dell the tested CUDA implementation is compiled directly from the pinned C++ and CUDA sources using NVCC 13.2 for SM 7.5. Its binary additionally links an existing WGPU static library for the shared backend factory. The Dell WGPU library's donor differs from the experiment revision in its own Cargo package version, with identical shader, Rust source and dependency versions. The CUDA logs record the actual NVIDIA device selected. Input and output hashes, native controls and platform-specific build logs are in the run metadata and `receipts/`.
