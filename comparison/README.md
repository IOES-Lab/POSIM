# Oculus tank comparison at POSIM v1.2.0

The nominal comparison uses Figure 7 (2.1 MHz, 0°) and Figure 9 (1.2 MHz, 15°) of [Choi, Sensors (2025)](https://doi.org/10.3390/s25051516) and the default models at [release candidate e0ef55a2](https://github.com/IOES-Lab/POSIM/tree/e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba). The paper identifies the instrument as a Blueprint Oculus M1200d. The historical model used HF for calibration and LF for validation. This release used the same scene construction and propagation constants for both. Nothing was tuned to the measured peaks.

Extract the GitHub evidence archive and open its root folder. It contains four sibling directories: `measurements`, `simulation`, `backends` and `comparison`. Run these commands from that folder in Python 3 with NumPy, Pillow and matplotlib installed. Recreating the native captures or running the GPU kernels also requires the hardware and dependencies listed in the simulation and backends READMEs.

```sh
(cd measurements && shasum -a 256 -c SHA256SUMS && python3 digitize_paper.py)
(cd simulation && shasum -a 256 -c SHA256SUMS)
(cd backends && shasum -a 256 -c SHA256SUMS)
python3 comparison/compare_profiles.py
```

## Distance and level

`results/annotated-returns.csv` compares each simulated peak with the published rod or far-wall feature. On the 512-beam grid, the HF rod maximum is 55–58 mm nearer and its far wall 63 mm farther than in the experiment. The LF rod maximum is 82 mm nearer and its far wall 49–55 mm farther. The world places the rod center at 0.50 m; its front face is approximately 0.449 m. The paper does not resolve the range reference for rod placement or the measured transducer phase center. In the hardware-grid variants, matching the sample counts and spacing does not remove these offsets. These four worlds reconstruct the documented experiment; the SDF and model limitations are listed in the simulation README.

`results/peaks.csv` reports the strongest value in each of two predefined gates, 0.35–0.72 m and 1.40–1.85 m. `results/range-differences.csv` gives model minus public raster peak with its horizontal ink extent. In LF, a stronger experimental echo lies near 0.67 m in the wide rod gate. The published rod annotation is near 0.531 m. The return near 0.67 m is reported separately and its propagation path is unknown. The high edge of the published orange ink is used to read narrow peaks in the public raster. `profiles.csv` also retains the median traced height; sharp spikes appear lower with that estimator. HF has an annotated rod at 0.50723 m (37.84 relative units) and wall at 1.61546 m (37.10). LF has an annotated rod at 0.53119 m (40.67) and wall at 1.62849 m (39.15). These native coordinates were independently checked against the editable author figures and source recordings. Full-precision comparison data and the source match statistics are included.

The archived figures agree with beam 127 (zero-based) at range times the cosine of beam angle, with level equal to 20 log10 of the mean uint8 intensity minus 5 display units. In both complete recordings (1,197 pings each), one-based sonar pings 100, 600 and 1,100 reproduce every stored centerline sample (703 HF and 400 LF) within 1.5 × 10⁻¹⁴ relative units. The first 100 pings give a different curve. The article describes averaging 100 images out of 1,100. This check identifies the two plotted curves only. `bag-checks.json` records hashes, metadata and residuals. The original ROS bags and editable MATLAB figures are held by the data owner; the paper figures and their digitized profiles are distributed under the paper's CC BY 4.0 license.

For the simulator, take the lower of the two center beams and average linear power before applying 10 log10. WGPU/Metal and CUDA use 100 distinct pings per condition. The simplified CPU model is deterministic and uses one ping. Exact zero power is minus infinity. Spectra, full-frame power and one full complex reference frame are in the backend results. Brightness in the image panels spans 50 dB from each panel's own peak. The physical receiver's pressure calibration and gain chain were unavailable. Compare peak positions and within-profile contrast; the experimental plotting transform and simulator pressure use different amplitude references. The CPU output is sparse, and a uniform gain changes both peaks equally. It cannot repair a wall-to-rod contrast mismatch.

The published figures are © 2025 Woen-Sug Choi, distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Measurements and the top panels of the profile figures adapt Figures 7 and 9. The simulator profiles and images are new results at the linked commit.
