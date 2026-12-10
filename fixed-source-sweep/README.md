# Fixed-source Oculus calibration sensitivity

The LF 30° rod return improves when the calibration places more weight on the rod at LF 15°. The rod remains weaker than measured in the selected replay. All values are relative to one instrument intensity code. Error is simulator minus measurement.

| Candidate | Rod reflectivity | Wall reflectivity | Receive gain | HF 0° error, rod / wall (dB) | LF 15° error (dB) | LF 30° error (dB) | LF 30° RMS (dB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 0.00005147 | 0.00100000 | 0.1514991 | -0.21 / -3.22 | -2.78 / +2.52 | -7.07 / +1.53 | 5.11 |
| Equal weights | 0.00006304 | 0.00094085 | 0.1626252 | +1.28 / -2.87 | -1.28 / +2.87 | -5.57 / +1.88 | 4.16 |
| LF weighted 3:1 | 0.00007766 | 0.00071845 | 0.1577342 | +1.92 / -4.31 | -0.64 / +1.44 | -4.93 / +0.44 | 3.50 |
| Refined, HF limit | 0.00007750 | 0.00083622 | 0.1699905 | +2.56 / -3.00 | +0.00 / +2.75 | -4.29 / +1.75 | 3.28 |
| LF-only control | 0.00009568 | 0.00054863 | 0.1529904 | +2.56 / -5.75 | +0.00 / -0.00 | -4.29 / -1.00 | 3.12 |

## Selected configuration on both GPUs

| Backend | Target | Oculus range (m) | Simulated range (m) | Oculus level (dB) | Simulated level (dB) | Range error (mm) | Level error (dB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| WGPU | rod | 0.5661 | 0.5536 | 47.57 | 43.28 | -12.47 | -4.29 |
| WGPU | wall | 1.6235 | 1.6210 | 44.79 | 46.54 | -2.49 | +1.75 |
| CUDA | rod | 0.5661 | 0.5536 | 47.57 | 44.91 | -12.47 | -2.65 |
| CUDA | wall | 1.6235 | 1.6160 | 44.79 | 46.68 | -7.48 | +1.89 |

## How the parameters were chosen

1. Keep the previous release dispatches' source levels exactly as stored (HF 170 dB, LF 170.74726867675781 dB), including in the CUDA runs. Keep the geometry, echo gates, frequency, attenuation, range bins and seed policy. Only the material map values and common receive gain change. The sonar subtree at the release head b0c0a73d is byte-identical to the replay build at e0ef55a2 (Git tree 3a6e6a05a319c5e292d5d75c6c3eac89ccddb037).
2. The original HF 0° rod level changed from 38.19 dB in the first 100 recorded pings to 42.95 dB in pings 1000–1099. The cause is unknown. To sample the record evenly, pool measured magnitudes from six alternating 100-ping blocks (600 pings) in each of HF 0° and LF 15°. Reserve the other five complete blocks (500 pings) as a same-acquisition repeat. Keep the original LF 30° evaluation block of pings 100–199 for direct comparison. Beam 127 and all gates stay fixed. This reanalysis uses a previously examined tank acquisition. None of its LF 30° measurements enter the selected parameter calculation.
3. For every trial, coherently add the two material-specific complex pressures before taking magnitude, averaging the pings and finding the native-grid peak. A pressure contribution scales as gain × √reflectivity. Increasing gain while scaling down both reflectivities can give exactly the same predictions. We choose one representative triple by minimizing squared changes from the original in gain dB and in the two reflectivity dB values. The resulting material numbers are effective calibration coefficients.
4. First fit both calibration cases equally (B), then three times as much weight on LF (C), then LF alone (D, sensitivity only). Increasing LF weight reduces LF rod error but shifts the HF wall farther below its observed level. Among these trials B met both HF error limits. Refine the two effective material scales to minimize LF 15° calibration RMS with each HF 0° calibration error limited to ±3 dB, retaining the HF peak registration within one simulation bin. This working limit was chosen for the sweep. Refined R gives LF 15° rod/wall errors of 0.00 / +2.75 dB. Selection used Metal and calibration records only. One setting applies to both modes and both backends.
5. Compare on the unchanged LF 30° block. On Metal the two-target RMS changed from 5.11 to 3.28 dB. On CUDA it changed from 4.54 to 2.30 dB. The selected CUDA rod/wall errors are -2.65 / +1.89 dB. CUDA speckle is independently seeded. For sampling uncertainty, [4,000 whole-ping bootstrap replicates](lf30-sampling.csv) give the change in the simulated peaks, pairing frame indices for Metal and independently resampling the two CUDA runs. Each bootstrap draw reselects the gate peak. The intervals describe simulated sampling only.

## Sensitivity to calibration data and the known validation records

The RMS on the four Metal calibration peaks changed from 2.48 dB (A) to 2.40 dB (R), and from 3.00 to 2.24 dB on the five unused calibration-acquisition blocks. On the *original* first 100 calibration pings, RMS increased from 2.84 to 3.46 dB, and the R HF rod error was +5.62 dB. Repeating the constrained search using those original calibration pings gives an LF 30° rod error of −6.91 dB, compared with −7.07 dB for A.

A separate cross-mode calculation fits the rod and wall to HF 0° alone, using the same 600 measured pings and the frozen source levels. The archived Metal complex responses then predict LF 15° rod/wall errors of -2.56 / +5.75 dB and LF 30° errors of -6.86 / +4.75 dB. The original LF source setting had already been established using LF measurements. The selected R result instead tests transfer to another angle within LF, since LF 15° contributed to R.

As a separate diagnostic, the same model can reproduce both known LF 30° Metal peak levels to rounding if both levels are used as targets. That sets the HF rod and wall errors to +6.86 and −4.75 dB. When all six peaks help choose parameters, the minimum worst absolute error found in the searched ratio range is 3.43 dB. Both calculations use LF 30° in the objective. [Diagnostic settings and unrounded results](diagnostics.json). The LF 30° rod range error with R remains −12.47 mm on both backends. Changing the material and gain scales improved the selected echo levels while the rod peak stayed in the same range bin.

## Reproduction

The versioned parent directories contain the instrument-code arrays, worlds, native grids, material labels, archived individual-material Metal responses, baseline runs and original driver sources. Run these commands from this directory using Python 3.11+, NumPy and Matplotlib:

```sh
python3 sweep.py fit
python3 refine.py
python3 sweep.py score
python3 diagnostics.py
python3 verify_runs.py
python3 worlds.py
python3 report.py
python3 plot.py
```

[Analysis protocol](protocol.md) · [Settings](selection.json) · [Candidate table](summary.csv) · [Native replay peak positions and levels](verified-peaks.csv) · [Sensitivity plot](sensitivity.png) · [SDF worlds and material-map index](worlds/index.json) · [Calibrated ray inputs and recorded Metal samples](metal) · [CUDA results](cuda) · [Baseline scenes and instrument profiles](../README.md).

The SDFs retain the captured geometry and set the receive gain. Use each paired per-ray material map for the rod and wall coefficients. Standalone stock SDF loading uses a single material coefficient.

To reproduce the new Metal runs with the native driver, use `python3 sweep.py metal --candidate R --executable /absolute/path/to/oculus_replay`; use B, C and D for the other runs. A uses the parent archive. The new Metal replays use 200 frames per candidate/scene and matched the complex-basis prediction at every native peak bin. The largest level discrepancy was below 0.000002 dB. CUDA R uses 100 independently seeded pings at each angle. CUDA B was run at LF 30° only.
