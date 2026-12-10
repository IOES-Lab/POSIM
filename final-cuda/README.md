# Two-frequency Oculus calibration on CUDA and Metal

The fit used the HF 0° and LF +15° tank records. LF +30° tests transfer to another rod orientation. All three cases use rod reflectivity 0.00005147408791946, wall reflectivity 0.001 and a common amplitude gain of 0.1514990644. The modeled source level is 170 dB for HF and 170.74726335 dB for LF. This LF adjustment is an effective fitted offset. The original instrument's transmit level and receive gain were not separately measured. Each backend receives the float32 values serialized in the same dispatch.

[Gate summary](gate-summary.csv) compares Oculus pings 0–99, 100 independent CUDA pings and Metal pings 100–199 on receiver 127 of 256. At each range bin, average the complex magnitudes or recorded Oculus codes in linear units. Within each predefined gate, select the largest mean and report 20 log10 of that amplitude. Signed differences indicate CUDA minus Metal or simulator minus Oculus, as labeled. The 95% percentile bounds come from 2,000 independent unpaired whole-ping resamples of each backend's 100 pings. Each draw reselects the peak bin. The bounds quantify simulated speckle variation at fixed geometry. The simulator levels share the fitted scale of the experimental echo codes.

The CUDA device was an NVIDIA Quadro RTX 3000 Max-Q (SM 7.5), driver 596.36, CUDA 13.2.86, Ubuntu 26.04.1 on WSL2. The Metal runs used an Apple M3 Max. Both kernels come from POSIM revision `e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba`. The CUDA executable SHA-256 is `a89e43e7e532fd0f68419668941f8e21531616f97b0ef2cbb45e1906fe22e675`. The NVIDIA GPU had no other active compute process at admission. The three CUDA runs executed sequentially with non-overlapping wall-clock seed bounds. Each case directory contains raw center complex samples, one full complex frame at index 3, whole-image mean power, the full center mean-amplitude profile, and per-ping timestamps and internal compute times.

## Reproduce

The paired Metal results and each case's nine input files are under `../selected/two-mode-replays/effective_lf_source`. Build the retained [CUDA driver](../report-cuda/README.md) at the specified revision. Python 3.11+ and NumPy are required. From this directory, run the following with the compiled executable's absolute path.

```sh
inputs=../selected/two-mode-replays/effective_lf_source
python3 scripts/run.py hf-0deg "$inputs/hf-0deg/input" rerun/hf-0deg \
  --executable "$CUDA_REPLAY" --near .45 .56 --far 1.54 1.68
sleep 1
python3 scripts/run.py lf-15deg "$inputs/lf-15deg/input" rerun/lf-15deg \
  --executable "$CUDA_REPLAY" --near .45 .56 --far 1.54 1.68
sleep 1
python3 scripts/run.py lf-30deg "$inputs/lf-30deg/input" rerun/lf-30deg \
  --executable "$CUDA_REPLAY" --near .50 .62 --far 1.54 1.68
python3 scripts/verify.py --results rerun --write
```

For the recorded sample run `sha256sum -c SHA256SUMS` and `python3 scripts/verify.py`. The latter independently checks recorded inputs on both operating systems, finite output data, native grids, seeded frame uniqueness, gate metrics and the per-case numeric files. CUDA uses the current second to draw speckle on a fresh run.
