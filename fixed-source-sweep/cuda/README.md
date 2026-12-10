# Fixed-source CUDA replay

The selected candidate R was run on all three frozen scenes. The earlier integer-weight candidate B was already running on LF +30° when R became final. Its single recorded case is preserved as a secondary result. The LF +30° comparison uses Oculus pings 100–199, beam 127/256. That orientation was excluded from the calibration.

Each case used 100 fresh CUDA pings on the same Quadro RTX 3000 Max-Q, driver 596.36, CUDA 13.2 and Ubuntu 26.04.1 under WSL2. The contract is POSIM revision `e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba`. The production CUDA executable had SHA-256 `a89e43e7e532fd0f68419668941f8e21531616f97b0ef2cbb45e1906fe22e675`. Each run checked the adapter and executable, and the queue admitted work only when no competing CUDA compute client was present. The test harness reads the nine files in the sibling `metal/{R,B}/<case>/input` directory. The verification matches each input to the production Metal receipt, checks the effective gain and the material map, and compares each serialized source-level line with its original dispatch.

Each `samples.npz` holds both center beams across 100 pings, all beams at frame 3, mean power on the whole image, and native range and bearing axes. In `pings.csv`, the wall-clock bounds surrounding each call document distinct CUDA seeds. Randomized CUDA draws its seed from the current Unix second. Replay draws new speckle.

[Selected R peaks](R/gate-peaks.csv) and [secondary B peaks](B/gate-peaks.csv) use the maximum of the mean linear magnitude over the predeclared rod and wall intervals. Peak level is 20 log10 of that maximum, in relative code-amplitude units. Bootstrap bounds resample complete pings 2,000 times, selecting the peak within the same gate on every draw. Signed LF +30° errors are CUDA minus Oculus, so a negative range error places the simulated peak closer to the sensor. The two calibration scenes report raw CUDA ranges and levels.

## Reproduce

From this directory, use the [retained driver and build instructions](../../report-cuda/README.md), Python 3.11+ and NumPy. Run each case in a separate output directory. Use `.45 .56` for the near gate of HF 0° and LF +15°, or `.50 .62` for LF +30°. The far gate is `1.54 1.68` throughout.

```sh
python3 scripts/run.py lf-30deg ../metal/R/lf-30deg/input rerun/R/lf-30deg \
  --executable "$CUDA_REPLAY" --near .50 .62 --far 1.54 1.68
python3 scripts/verify.py --candidate R
python3 scripts/verify.py --candidate B
sha256sum -c SHA256SUMS
```

Run `scripts/verify.py` against the archived results with the original `fixed-source-sweep`, `report-cases`, `frequency-check` and `selected` directory layout. See each candidate's `verification.json` for its input, output and measured-profile SHA-256 values.
