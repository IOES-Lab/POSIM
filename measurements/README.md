# Published Oculus M1200d centerline measurements

These two CSVs reproduce the orange “Experiment” curves in Figures 7 and 9 of Woen-Sug Choi (2025), *Ray-Based Physical Modeling and Simulation of Multibeam Sonar for Underwater Robotics in ROS-Gazebo Framework*. The plots show echo level along the center beam of a physical Blueprint Oculus M1200d in a water tank. The horizontal aluminum rod was placed at a nominal 0.50 m. Figure 7 is the 2.1 MHz, 0° calibration case. Figure 9 is the 1.2 MHz, 15° validation case. [Paper, Sections 3.1–3.3](https://doi.org/10.3390/s25051516)

The paper describes a 92-inch-diameter tank with 48 inches of water and a 4-inch-diameter, 7-inch-long aluminum 6061 rod. The historical simulation used a source level of 170 dB, rod reflectivity of 0.1 and tank reflectivity of 0.2. Section 3.2 reports averaging 100 of 1,100 experiment images. The paper does not identify the selected frame indices. The figures label their ordinate `EchoLevel - min(EchoLevel)`. The relative level column preserves this scale as printed. The paper gives no hydrophone reference or instrument transfer function for converting the axis to calibrated received pressure. [Paper](https://doi.org/10.3390/s25051516)

## Files and reproduction

| File | Contents |
| --- | --- |
| `figure7.png`, `figure9.png` | Original publisher figures, unchanged. [Figure 7](https://mdpi-res.com/sensors/sensors-25-01516/article_deploy/html/images/sensors-25-01516-g007.png) · [Figure 9](https://mdpi-res.com/sensors/sensors-25-01516/article_deploy/html/images/sensors-25-01516-g009.png) |
| `hf-0deg.csv`, `lf-15deg.csv` | Orange trace by image column. `range_m` is the plotted distance in meters. `measured_relative_level` is the median height of orange pixels. `stroke_low` and `stroke_high` are the lowest and highest orange pixels in that column, in relative axis units. |
| `gated-raster-peaks.csv` | Within two fixed range gates, the peak of the median trace and the extent of the highest visible orange ink. This records the effect of the thick stroke at sharp peaks. |
| `trace-check-7.png`, `trace-check-9.png` | Visual checks. Small green marks over the orange source curves show the extracted median. |
| `digitization.json`, `digitize_paper.py` | Axes, input SHA-256, pixel scale, coverage, stroke statistics and the extraction program. |

Run with Python 3, NumPy and Pillow from this directory.

```sh
python3 digitize_paper.py
```

The article PDF embeds raster charts. The extraction uses the larger publisher PNGs (2,608 × 847 and 3,237 × 1,032). It maps labeled tick centers to the 0–2 m horizontal axis and the 0–40 or 0–50 vertical axis, selects pixels by the experiment line’s orange hue, and excludes the legend. It retains every supported image column. No value is inserted at a missing column. The blue line belongs to the historical simulator. Red rings and labels mark the rod and wall. The extraction uses neither color.

## Reading the peaks

The gates below span the annotated rod and wall in both figures. The centerline peak can underestimate a sharp tip because an entire near-vertical segment can occupy one image column. The highest visible ink gives a second way to read the tip. The width of the ink depends on line thickness, resampling, slope and occlusion. It describes graphics precision. Measurement repeatability requires the original pings.

| Case | Source columns | Horizontal scale | Largest gap | Median half-height of stroke |
| --- | ---: | ---: | ---: | ---: |
| HF, 0° | 2,390 | 0.835 mm/pixel | 0.835 mm | 1.28 relative units |
| LF, 15° | 2,974 | 0.669 mm/pixel | 4.682 mm | 0.98 relative units |

| Case and gate | Range occupied by highest orange ink | Highest visible ink | Maximum of median trace |
| --- | ---: | ---: | ---: |
| HF rod, 0.45–0.56 m | 0.5056–0.5081 m | 37.84 | 32.64 |
| HF wall, 1.54–1.68 m | 1.6133–1.6158 m | 37.22 | 34.76 |
| LF rod, 0.45–0.56 m | 0.5301–0.5327 m | 40.76 | 39.67 |
| LF wall, 1.54–1.68 m | 1.6277–1.6310 m | 39.23 | 38.43 |

The CSV rows sample a published drawing. The number of rows depends on image resolution and carries no information about the number of independent native range bins or pings. Use the reported rod and wall gates to distinguish the target returns from other tank echoes.

Publisher Figures 7 and 9 are © 2025 Woen-Sug Choi, distributed by MDPI under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The CSVs and green overlays are adaptations of those figures created for this comparison. [Article and license](https://www.mdpi.com/1424-8220/25/5/1516)

## Independent check against archived figure samples

`reference-crosscheck.json` records summary statistics from archived MATLAB figure data for the same two experimental conditions. Each archive figure stores both the measured fan and its centerline. In all 703 HF and 400 LF range bins, the centerline coordinate equals the forward-projected coordinate of beam 128 of 256 (one-based) and its level equals that beam’s scatter color minus 5. The historical plotting script averages encoded intensities before taking `20 log10(abs(intensity))`. It applies the −5 offset to the measured centerline. Absolute received pressure remains uncalibrated.

Resampling the archived lines onto the published image columns placed 2,330/2,390 HF values and 2,946/2,974 LF values directly on orange pixels. Allowing a three-pixel distance gives 2,376/2,390 and 2,964/2,974. The archived sample peaks below use the same gates as the public raster peak table. The difference in peak height between the tables illustrates the effect of reading the median of a thick stroke on a steep segment.

| Archive condition | Native rod range and relative level | Native wall range and relative level |
| --- | --- | --- |
| HF, 0° | 0.50723 m, 37.839 | 1.61546 m, 37.099 |
| LF, 15° | 0.53119 m, 40.666 | 1.62849 m, 39.154 |

Undoing the measured display transform gives values on a one-third encoded-count grid in both files. Multiplication by three recovers integers to within 2.3 × 10⁻¹³ counts over every native sample. Multiplication by 100 leaves a residual of one-third of a count in each case. Consequently a simple average of exactly 100 raw integer counts cannot by itself produce those archived values under the verified display transform. Frame identities require a separate comparison to the recordings. When reporting the averaging count, distinguish the article’s stated method from the native figure values.

The PNGs and public CSVs reproduce the main extraction independently. The optional `check_reference_figures.py` uses NumPy, Pillow and SciPy to check separately held MATLAB sources of the SHA-256 hashes recorded in `reference-crosscheck.json`. It outputs peak and match statistics without writing the full native curves.

```sh
python3 check_reference_figures.py --hf /path/to/high-frequency.fig --lf /path/to/low-frequency.fig
```
