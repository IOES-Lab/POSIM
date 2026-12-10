# Selected Oculus recordings

These three 50 cm recordings correspond to the cases selected by the 2021 tank report. The measurement script verifies the whole original recording by SHA-256, decodes every sonar message, checks the native axes and averages the unsigned instrument codes on the lower center beam. The profile includes disjoint 100-ping groups. Each peaks table reports positions, code units, display level and contrast to the median of the 0.80–1.20 m tank background. Full-profile and repeatability CSVs retain the remaining information needed to verify the estimator. The raw bags include a camera connection and remain with the data owners. [Measurement definitions](../selected/protocol.md)

Use Python 3.11 or later with NumPy and rosbags. From the bundle root, run:

```sh
python3 report-measurements/measure_selected.py hf-0deg /path/to/NPS_Case2_H_D50-A0-HF.bag reconstructed
python3 report-measurements/measure_selected.py lf-15deg /path/to/NPS_Case2_H_D50-A15-LF.bag reconstructed
python3 report-measurements/measure_selected.py lf-30deg /path/to/NPS_Case2_H_D50-A30-LF.bag reconstructed
```

Each `*-center.npz` contains the lossless uint8 instrument codes from beam 127 for every recorded ping, the two native axes, carrier, case ID and source-bag hash. Use this file in place of the bag in the commands above to regenerate all published measurement tables with NumPy alone.
