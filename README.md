# Complete Metal frames for the three 50 cm tank scenes

These are lossless complex64 simulation results from the Apple M3 Max. Each case contains 200 pings from the POSIM 1.2.0 production WGPU kernel, using the report-selected rod orientations and a common HF-calibrated parameter set. The HF array has 256 × 703 cells per frame and each LF array has 256 × 400. Each NPZ contains fifty frames, in acquisition order. Each manifest gives the shape, hashes and checks against an independent run.

The main [PR evidence comment](https://github.com/IOES-Lab/POSIM/pull/86#issuecomment-7589626951) links the measured numeric inputs, SDFs, Metal and CUDA center-beam data, aggregate results, scripts and figures. This optional archive provides the additional Metal frames for readers who need every cell.

Verify file integrity with `shasum -a 256 -c SHA256SUMS`. To read the first complex sample at beam 127 from a chunk in Python, use `numpy.load(path)["complex_spectrum"][0, 127, 0]`.
