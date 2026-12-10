# Oculus M1200d tank calibration for POSIM 1.2.0

The 2021 UW Applied Physics Laboratory report selected three observations at a nominal 50 cm. We used the 2.10 MHz broadside observation to fit two ranges and two echo levels. We kept the resulting geometry offsets, material coefficients, source level and receiver gain for the 1.20 MHz observations at 15° and 30°. The aluminum rod rotated about its fixed end. The simulations locate the selected LF features within 2.5–12.5 mm of the observed peaks. They underestimate the rod level and overestimate the wall level at both LF angles. [Case selection by report slide](selected/protocol.md) · [Choi (2025), Section 3](https://doi.org/10.3390/s25051516)

## Calibrated geometry and levels

At HF 0°, the initial nominal world put the near rod return 58.3 mm too close and the wall return 61.1 mm too far from the sonar. We adjusted the modeled sensor position and rod position relative to the fixed tank wall. In the fitted world the sensor is at X = −0.438905 m and the rod center is 0.558253 m forward of it at 0°. In both LF worlds the same rod endpoint stays at (0.119348, 0.0889, 0.60) m in tank coordinates. These are effective registration offsets for this simulator. Actual mounting offsets were not measured.

We fixed source level at 170 dB and the wall coefficient at 0.001. WGPU HF frames 0–99 set the rod coefficient to 0.00001389021 and common receiver gain to 0.21019979. This fitted the 38.191 and 42.012 dB HF peaks. The default stock sensor assigns one reflectivity to all hits. The experimental material map distinguishes the rod from the wall and supplies the unchanged production kernel. Each calibrated SDF, its material map and the capture instrumentation are bundled together. [HF settings frozen before the new LF simulations](report-cases/parameter-lock.json) · [Native worlds and material map](report-cases/README.md)

| Acquisition | Echo | Oculus (m, dB) | WGPU (m, dB) | CUDA (m, dB) |
| --- | --- | ---: | ---: | ---: |
| HF 0° | Rod | 0.5101, 38.19 | 0.5087, 37.01 | 0.5087, 38.33 |
| HF 0° | Wall | 1.6155, 42.01 | 1.6140, 41.81 | 1.6140, 41.23 |
| LF 15° | Rod | 0.5312, 45.69 | 0.5337, 38.07 | 0.5337, 38.87 |
| LF 15° | Wall | 1.6285, 43.71 | 1.6210, 48.41 | 1.6160, 48.67 |
| LF 30° | Rod | 0.5661, 47.57 | 0.5536, 36.91 | 0.5536, 38.66 |
| LF 30° | Wall | 1.6235, 44.79 | 1.6210, 48.41 | 1.6160, 48.46 |


The table uses the lower middle beam (127 out of 256), averaging linear magnitudes before applying 20 log10. Oculus uses the first 100 recorded pings. WGPU uses frames 100–199, a fresh set of speckle realizations after HF fitting. CUDA uses 100 distinct wall-clock seeds per condition. The instrument reports 8-bit intensity codes. All levels here use the fitted display-amplitude scale. The recorded data do not supply an absolute pressure calibration. [Full profiles](selected/profiles.csv) · [Peak locations, levels and contrast](selected/peaks.csv) · [CUDA sampling intervals](report-cuda/gate-summary.csv)

## What the comparison supports

The HF repeat checks whether fresh pings reproduce the fit. At LF 15°, WGPU and CUDA underestimate the marked rod by 7.62 and 6.82 dB and overestimate the wall by 4.70 and 4.96 dB. At LF 30° the corresponding errors are −10.66 and −8.91 dB for the rod and +3.62 and +3.67 dB for the wall. Both implementations predict the same LF rod bins. Their wall peaks differ by one LF bin between the two 100-ping estimates. The absolute LF range errors include binning and uncertainty in assigning a peak in the unlined tank.

Across the three cases, measured echoes rise 5.7–11.0 dB above the median 0.80–1.20 m tank background. The corresponding simulated contrasts span 53.5–69.0 dB. The first-hit simulation omits the rig, multipath, tank reverberation and device noise. This limits comparisons of intensities, the background and target extent. The change from HF 0° to either LF acquisition changes both mode and angle. The report specifically found the LF data too noisy to isolate incidence-angle response. It supplies no acceptance margin. [Original protocol and exclusions](selected/protocol.md) · [Full-range plot with background interval](selected/echo-profiles.pdf)

### Can the same settings fit both modes?

For a separate descriptive fit we allowed both HF 0° and LF 15° rod and wall levels into the objective, with equal weight to those four levels. The wall coefficient stayed at 0.001, the geometry remained registered on HF, and a common gain and a common rod coefficient were fitted. The search only accepted HF peaks within one native simulator bin. With source fixed at 170 dB, the fitted gain was 0.15816 and rod coefficient 0.000051474. Training RMS error was 2.87 dB. Allowing a separate *effective* LF source level (170.75 dB) produced a gain of 0.15150, nearly the same rod coefficient and RMS error of 2.84 dB. On the excluded LF 30° recording with fresh WGPU speckle, the second fit still underestimates the rod by 7.07 dB and overestimates the wall by 1.53 dB.

A common source or receive change shifts both echoes together. The default model's pressure contains `10^(sourceLevel/20) × sensorGain × sqrt(reflectivity)`. These records determine only combinations of the three factors. The LF source in the secondary fit is an effective scale on recorder codes. Each candidate was run with mixed materials through the production Metal kernel for all three conditions and both 100-ping subsets. [Fit objective and full results](selected/two-mode-fits.json) · [Actual kernel checks](selected/two-mode-replay-check.json)

## Implementation verification

An independent double-precision calculation reconstructed the default-model complex pressure at every cell in frame 3. Relative L2 errors were 2.43×10⁻⁵ for HF 0°, 1.30×10⁻⁵ for LF 15° and 1.30×10⁻⁵ for LF 30°, below the implementation criterion of 2×10⁻⁴. The native macOS plugin and a separate Metal replay also produced identical inputs and identical frame-3 complex samples in all 384,768 cells. Recomputed logged ROS intensities agreed within 0.00000461 dB. These checks establish numerical consistency for the specified inputs. The strength of experimental agreement is reported separately above. [Reference implementation and error](selected/reference-check.json) · [Native frame verification](report-cases/proofs/native-verification.json)

CUDA used a Quadro RTX 3000 Max-Q under Ubuntu on WSL 2. WGPU used Apple M3 Max Metal on native macOS. The simplified CPU model also ran on the same nine input files for each condition. It returned identical central-beam samples on four successive pings. It has a different amplitude law, so its output is available on its own scale. [CPU results](selected/cpu/peaks.csv) · [Six figures and platform details](paper/README.md)

## Data and reproduction

The archive contains every center-beam instrument sample used in the calculations, native axes, original recording hashes, SDF worlds and mesh, frozen solver inputs, model outputs and plotting code. The original recordings also contain a camera stream and remain with the data owners. The report and editable source artwork remain with their authors. The 12 additional lossless Metal files supply all 200 pings × 256 beams in each scene. [Full-frame download](https://codeload.github.com/IOES-Lab/POSIM/zip/4f4079ae5c90a09a9e967502c3899d6ca391d848) · [Full-frame file browser](https://github.com/IOES-Lab/POSIM/tree/4f4079ae5c90a09a9e967502c3899d6ca391d848) · [Core manifest](SHA256SUMS)

From the extracted core archive use Python 3.11+, NumPy and matplotlib. To regenerate the measured profiles and figure inputs from the supplied arrays, run:

```sh
shasum -a 256 -c SHA256SUMS
for scene in hf-0deg lf-15deg lf-30deg; do
  python3 report-measurements/measure_selected.py "$scene" "report-measurements/$scene-center.npz" report-measurements
done
python3 selected/score.py
python3 selected/fit_both.py
python3 selected/verify_pressure.py
python3 paper/draw.py
python3 paper/verification_figure.py
```

[Run the Metal, native Gazebo and material-basis checks](report-cases/README.md) · [Run the CUDA kernel](report-cuda/README.md) · [Re-decode an original instrument recording](report-measurements/README.md). To regenerate both two-mode candidate runs on the reported Metal host, pass the compiled replay executable to `python3 selected/check_two_mode_replays.py`. The corresponding deterministic CPU command is `python3 selected/cpu/replay_cpu.py /path/to/oculus_replay`.
