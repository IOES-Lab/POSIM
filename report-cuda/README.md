# CUDA replay of the three Oculus tank comparisons

The three configurations represent the report's nominal 0.50 m fixture with the rod rotating about one end. The HF 0° calibration places the rod center 0.558253 m along the forward axis from the sensor before rotation. Both low-frequency cases and all CUDA runs reuse the geometry and coefficients fitted with WGPU Metal on macOS. The modeled source level is 170 dB in both modes, the common amplitude gain is 0.2101997882, rod reflectivity is 0.00001389021 and wall reflectivity is 0.001. The logged tank readings and these modeled levels share a fitted display-amplitude scale. The instrument's absolute acoustic calibration is unknown.

| Case | Carrier | Beams × elevation rays × output bins | Rod interval (m) |
|---|---:|---:|---:|
| HF 0° | 2,098,880.5 Hz | 256 × 102 × 703 | 0.45–0.56 |
| LF +15° | 1,196,808.5 Hz | 256 × 102 × 400 | 0.45–0.56 |
| LF +30° | 1,196,808.5 Hz | 256 × 102 × 400 | 0.50–0.62 |

The wall interval is 1.54–1.68 m throughout. Use beam 127 with zero-based numbering. For each native range bin, take the arithmetic mean of the 100 complex magnitudes. Report the largest mean in each interval and its range, converting the amplitude to dB with `20 log10`. Background is the median of the binned means over 0.80–1.20 m. All interval limits are inclusive. A peak in the rod interval denotes an echo associated with that range.

[Gate summary](gate-summary.csv) contains six peaks with range, amplitude, level above background and 95% Monte Carlo percentile intervals. The bootstrap resamples whole pings with replacement 2,000 times and selects the highest bin for each draw. These intervals describe simulated speckle variation for this geometry. Receiver calibration and fixture uncertainty require separate measurements. The per-case `mean-amplitude-profile.csv` files carry the complete unrounded lower-center profile.

## Machine and dispatch

The production CUDA backend ran sequentially on a Dell NVIDIA Quadro RTX 3000 with Max-Q Design, compute capability 7.5, NVIDIA driver 596.36, Ubuntu 26.04.1 LTS under WSL2, and CUDA 13.2.86. Before the run, the device reported 0% utilization and no active compute clients. Before each case the queue checked for competing compute clients, checked the transferred inputs, and ran the exact revision probe. The replay executable had SHA-256 `a89e43e7e532fd0f68419668941f8e21531616f97b0ef2cbb45e1906fe22e675`. The driver uses the production C++ and CUDA files from revision `e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba`.

The retained binary links a WGPU static archive to satisfy the shared backend factory. The archive's Rust source, shaders and dependency versions match the revision; its own Cargo package version differs. The CUDA kernels were compiled for SM 7.5 from the pinned production source. See the [original build log](receipts/cuda-build.log) and the [independent four-ping hardware control](receipts/cuda-device-control.json) for this binary.

The sibling [report-cases](../report-cases) directory contains the worlds, the nine files of each frozen dispatch, geometry/mask proofs, Metal results and the original HF-only fit. The CUDA replay reads the model inputs from those files. The receiver-bearing array accompanies the output as its beam-axis coordinates. Command-line backend selection directs the same recorded dispatch to CUDA. `verification.json` contains the nine file hashes computed independently on the CUDA host and matched to the macOS materialization receipt. The verifier also checks Metal data hashes, both range grids, both center beam IDs, reference-frame indexing and the CUDA aggregate against the 100 lossless center samples.

With randomized speckle enabled, the CUDA release seeds the generator from Unix time in seconds. The recorder brackets each call with the wall clock and starts its next call in a later second. `pings.csv` records both bounds. The three runs are also separated in wall time. Repetition produces a new random sample. `samples.npz` preserves both middle beams on all 100 pings (complex64), the whole complex array at frame index 3, the all-beam mean power over 100 pings (float64), and the native axes. Whole-image mean power and the center-beam mean amplitude serve different purposes.

## Reproduction

Build on a CUDA host with the specified POSIM checkout, OpenCV core, a C++17 toolchain, CMake, the CUDA toolkit, and the locked Rust crate dependencies. Python 3.11 or later and NumPy are needed for the recorder. From this directory:

```sh
cmake -S driver -B build-cuda -DCMAKE_BUILD_TYPE=Release -DREPLAY_CUDA=ON \
  -DCMAKE_CUDA_ARCHITECTURES=75 -DPOSIM_SOURCE="$POSIM_CHECKOUT"
cmake --build build-cuda --target oculus_replay -j4
./build-cuda/oculus_replay --commit
python3 scripts/run.py hf-0deg ../report-cases/inputs/hf-0deg/diagnostic rerun/hf-0deg \
  --executable "$PWD/build-cuda/oculus_replay" --near .45 .56 --far 1.54 1.68
sleep 1
python3 scripts/run.py lf-15deg ../report-cases/inputs/lf-15deg/diagnostic rerun/lf-15deg \
  --executable "$PWD/build-cuda/oculus_replay" --near .45 .56 --far 1.54 1.68
sleep 1
python3 scripts/run.py lf-30deg ../report-cases/inputs/lf-30deg/diagnostic rerun/lf-30deg \
  --executable "$PWD/build-cuda/oculus_replay" --near .50 .62 --far 1.54 1.68
python3 scripts/verify.py --results rerun
python3 scripts/summarize.py --results rerun --output rerun/gate-summary.csv
```

Allow a second boundary between successive runs so that their wall-clock seed intervals are disjoint. For the published results run `sha256sum -c SHA256SUMS` and `python3 scripts/verify.py` from this directory. The recorder checks that the device is a Quadro RTX 3000 for this specific hardware validation.
