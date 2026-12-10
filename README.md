# POSIM 1.2.0 WGPU and CUDA compared with Oculus M1200d

The [fixed-source parameter sweep](fixed-source-sweep/README.md) compares alternative rod and wall reflectivities and receiver gains. It retains the source levels and geometry from the original calculation below.

## Original calibration

One calibrated parameter set was applied to both GPU backends and all three 50 cm tank scenes. Across the six echo peaks the WGPU and CUDA mean levels differ by at most 1.78 dB. At the LF 30° orientation excluded from fitting, the WGPU rod/wall level errors are -7.07 / +1.53 dB and the CUDA errors are -6.25 / +1.48 dB. Both backends reproduce the approximate range of the two echoes; their largest experimental level discrepancy is the LF 30° rod. [Figure 4, vector PDF](paper/figures/figure-4.pdf) · [PNG](paper/figures/figure-4.png) · [Unrounded peak results](final/peaks.csv)

## Calibration parameters

| Quantity | HF | LF |
| --- | ---: | ---: |
| Source level, effective (dB) | 170.00 | 170.75 |
| Common receive gain | 0.151499 | 0.151499 |
| Aluminum rod reflectivity | 0.0000514741 | 0.0000514741 |
| Tank wall reflectivity | 0.001 | 0.001 |

The HF broadside rod and wall ranges set the axial sensor and rod offsets. At 0° the sensor X is −0.438905 m and the rod center is 0.558253 m ahead of it. The 7-inch rod rotates about one fixed end. With this geometry fixed, four echo levels (HF 0° and LF 15°, first 100 pings) set the rod-to-wall reflectivity ratio, common gain and effective LF-to-HF source offset. We held the wall at 0.001 and HF source at 170 dB to fix the arbitrary amplitude scale. The default pressure law includes `10^(sourceLevel/20) × sensorGain × sqrt(reflectivity)`. These data cannot identify the absolute transmit level, gain and both coefficients independently.

With the source fixed at 170 dB in both modes, the best equal-weight training RMS error among the searched settings was 2.87 dB. Allowing a common LF offset for both targets lowered it to 2.84 dB. Both settings were run in the production Metal kernel. The second setting is used throughout the final WGPU/CUDA figure. The instrument output is in digital intensity codes, and the LF offset has no independent transmit-power calibration. [Fit and search results](selected/two-mode-fits.json) · [Mixed-material kernel check](selected/two-mode-replay-check.json) · [Final SDF worlds, material map hashes and geometry](final/worlds/index.json)

## Echoes on separate pings

Figure 4 shows two cases. Its calibration panel uses HF 0° measured and Metal pings 0–99, the block used to establish the parameters. Its validation panel shows the LF 30° acquisition with measured and Metal pings 100–199. The table below uses pings 100–199 for both columns and also includes LF 15°. [Exact figure input and ping indices](final/figure-4-profiles.csv)

| Condition | Echo | Oculus (m, dB) | WGPU (m, dB) | CUDA (m, dB) |
| --- | --- | ---: | ---: | ---: |
| HF 0° · fit repeat | Rod | 0.5072, 38.66 | 0.5087, 39.85 | 0.5087, 40.94 |
| HF 0° · fit repeat | Wall | 1.6155, 42.63 | 1.6140, 38.97 | 1.6140, 39.06 |
| LF 15° · fit repeat | Rod | 0.5312, 45.83 | 0.5337, 41.66 | 0.5337, 43.44 |
| LF 15° · fit repeat | Wall | 1.6285, 43.95 | 1.6210, 46.31 | 1.6160, 46.08 |
| LF 30° · transfer | Rod | 0.5661, 47.57 | 0.5536, 40.50 | 0.5536, 41.32 |
| LF 30° · transfer | Wall | 1.6235, 44.79 | 1.6210, 46.31 | 1.6160, 46.27 |

The experimental and Metal curves use pings 100–199, disjoint from fitting. Each CUDA curve uses 100 distinct wall-clock speckle seeds. The LF 30° condition was excluded from parameter fitting and comes from the same tank. The lower center beam is index 127 in the 256 stored bearings. Levels are 20 log10 of mean linear magnitude in each native range bin, with unit amplitude corresponding to one instrument code on the fitted scale. No curve receives a separate display normalization. [Every plotted sample](final/profiles.csv) · [Calibration and evaluation ping blocks](report-measurements) · [Backend sampling differences and intervals](final/backend-difference.csv)

At LF 30° the signed rod/wall range errors are -12.5 / -2.5 mm for WGPU and -12.5 / -7.5 mm for CUDA. The measured peaks in the three scenes rise 6.0–11.0 dB above the median 0.80–1.20 m tank background. The same contrasts reach 57.7–66.6 dB in the first-hit simulation. Reflections from the rig, multipath and receiver noise are absent from the model. The tank comparison tests ranges and relative levels of selected echoes. It cannot isolate the causal effects of frequency or rod orientation. [Complete range curves with the background interval](final/echo-profiles.pdf)

## Numerical verification

The final mixed-material WGPU pressure at every beam and range bin of frame 3 was compared with an independent complex128 calculation. The maximum relative complex L2 error across 384,768 cells in three frames was 2.3e-05, within the default-model release criterion of 0.0002. CUDA and Metal received byte-identical inputs for each scene. They draw different speckle realizations, so their comparison uses mean profiles and peak sampling intervals. The largest difference occurs on the LF 15° rod. CUDA is 1.78 dB higher there; a whole-ping bootstrap on the paired conditions gives a pointwise 95% interval of +0.56 to +2.99 dB. Five other peak intervals include zero. These intervals describe Monte Carlo sampling for this run and do not include physical measurement uncertainty. The per-backend CUDA acquisition table compares against the first measurement block. The final plots and peak table use the separate block at pings 100–199. [Three FP64 checks](final/verification.json) · [CUDA inputs, seeds and hardware](final-cuda/verification.json)

## Files and reproduction

- [Final worlds](final/worlds), [mesh](report-cases/assets), [frozen solver inputs and Metal runs](selected/two-mode-replays/effective_lf_source), [CUDA runs](final-cuda) and [instrument inputs and decoding scripts](report-measurements). The stock sensor assigns one coefficient to all surfaces. To reproduce different rod and wall materials, use the matching per-ray coefficient map from the frozen input with the [experiment's material-map loader](report-cases/scripts/material-override.diff). The release compute code is unchanged.
- The measurement NPZ files contain lossless numerical codes for every recorded center-beam ping. These are sufficient to reproduce the published profiles. The owners retain the original camera-bearing recordings.
- The core also keeps the initial HF-only fit and fixed-source sensitivity in `report-cases`, `report-cuda` and `selected`. Their source, geometry controls and frozen inputs establish the sequence of the analysis. [Optional full Metal streams for the earlier HF-only control](https://codeload.github.com/IOES-Lab/POSIM/zip/4f4079ae5c90a09a9e967502c3899d6ca391d848). The original Figure 4 uses the data in `final` and `final-cuda`.
- [All six manuscript figures, their data and captions](paper/README.md) · [Core file digests](SHA256SUMS).

Use Python 3.11+, NumPy and matplotlib from the extracted archive:

```sh
shasum -a 256 -c SHA256SUMS
for scene in hf-0deg lf-15deg lf-30deg; do
  python3 report-measurements/measure_selected.py "$scene" "report-measurements/$scene-center.npz" report-measurements
done
python3 selected/fit_both.py
python3 selected/score.py --joint-fit
python3 final/verify.py
python3 final/worlds.py
python3 final/backend_difference.py
python3 final-cuda/scripts/verify.py
python3 paper/draw.py
python3 paper/verification_figure.py
```

The same arrays regenerate both the paper figure and the individual range-bin values. Re-running the actual GPU kernels uses the [Mac instructions](report-cases/README.md) and [CUDA instructions](final-cuda/README.md).
