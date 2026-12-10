"""Write the public calculation record and compact candidate tables."""
from pathlib import Path
import csv
import json
import numpy as np
from sweep import HERE, CASES, TARGETS, write_csv, replay

peaks=list(csv.DictReader((HERE/'verified-peaks.csv').read_text().splitlines()))
s=json.loads((HERE/'selection.json').read_text())
diag=json.loads((HERE/'diagnostics.json').read_text())
def pair(k,backend,split,case):
    sel=[r for r in peaks if (r['candidate'],r['backend'],r['split'],r['case'])==(k,backend,split,case)]
    if not sel:return None
    return np.array([float(next(r for r in sel if r['target']==t)['error_db']) for t in TARGETS])
def rms(a):return float(np.sqrt(np.mean(a**2)))
def signed(v): return f'{v[0]:+.2f} / {v[1]:+.2f}'
rows=[]
for k,p in s['parameters'].items():
    v=[pair(k,'WGPU','calibration',c) for c in CASES[:2]]
    repeat=[pair(k,'WGPU','repeat',c) for c in CASES[:2]]
    old=[pair(k,'WGPU','original_calibration',c) for c in CASES[:2]]
    w=pair(k,'WGPU','validation',CASES[2])
    cu=pair(k,'CUDA','validation',CASES[2])
    rows.append(dict(candidate=k,**p,hf_cal_rod_db=v[0][0],hf_cal_wall_db=v[0][1],lf15_cal_rod_db=v[1][0],lf15_cal_wall_db=v[1][1],
                     calibration_rms_db=rms(np.concatenate(v)),repeat_rms_db=rms(np.concatenate(repeat)),original_calibration_rms_db=rms(np.concatenate(old)),
                     lf30_wgpu_rod_db=w[0],lf30_wgpu_wall_db=w[1],lf30_wgpu_rms_db=rms(w),
                     lf30_cuda_rod_db='' if cu is None else cu[0],lf30_cuda_wall_db='' if cu is None else cu[1],
                     lf30_cuda_rms_db='' if cu is None else rms(cu)))
write_csv(HERE/'summary.csv',rows)
head="""# Fixed-source Oculus calibration sensitivity

The LF 30° rod return improves when the calibration places more weight on the rod at LF 15°. The rod remains weaker than measured in the selected replay. All values are relative to one instrument intensity code. Error is simulator minus measurement.

| Candidate | Rod reflectivity | Wall reflectivity | Receive gain | HF 0° error, rod / wall (dB) | LF 15° error (dB) | LF 30° error (dB) | LF 30° RMS (dB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
"""
labels={'A':'Original','B':'Equal weights','C':'LF weighted 3:1','D':'LF-only control','R':'Refined, HF limit'}
for k in ('A','B','C','R','D'):
    p=s['parameters'][k]
    a,b=[pair(k,'WGPU','calibration',c) for c in CASES[:2]]
    v=pair(k,'WGPU','validation',CASES[2])
    head+=f"| {labels[k]} | {p['rod_reflectivity']:.8f} | {p['wall_reflectivity']:.8f} | {p['sensor_gain']:.7f} | {signed(a)} | {signed(b)} | {signed(v)} | {rms(v):.2f} |\n"
cu=pair('R','CUDA','validation',CASES[2]); cu_a=pair('A','CUDA','validation',CASES[2])
validation_rows=[r for r in peaks if r['candidate']=='R' and r['split']=='validation']
head+="\n## Selected configuration on both GPUs\n\n"
head+="| Backend | Target | Oculus range (m) | Simulated range (m) | Oculus level (dB) | Simulated level (dB) | Range error (mm) | Level error (dB) |\n| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |\n"
for row in validation_rows:
    h=row
    head+=f"| {h['backend']} | {h['target']} | {float(h['measured_m']):.4f} | {float(h['simulated_m']):.4f} | {float(h['measured_db']):.2f} | {float(h['simulated_db']):.2f} | {float(h['range_error_mm']):+.2f} | {float(h['error_db']):+.2f} |\n"
head+=f"""
## How the parameters were chosen

1. Keep the previous release dispatches' source levels exactly as stored (HF 170 dB, LF 170.74726867675781 dB), including in the CUDA runs. Keep the geometry, echo gates, frequency, attenuation, range bins and seed policy. Only the material map values and common receive gain change. The sonar subtree at the release head b0c0a73d is byte-identical to the replay build at e0ef55a2 (Git tree 3a6e6a05a319c5e292d5d75c6c3eac89ccddb037).
2. The original HF 0° rod level changed from 38.19 dB in the first 100 recorded pings to 42.95 dB in pings 1000–1099. The cause is unknown. To sample the record evenly, pool measured magnitudes from six alternating 100-ping blocks (600 pings) in each of HF 0° and LF 15°. Reserve the other five complete blocks (500 pings) as a same-acquisition repeat. Keep the original LF 30° evaluation block of pings 100–199 for direct comparison. Beam 127 and all gates stay fixed. This reanalysis uses a previously examined tank acquisition. None of its LF 30° measurements enter the selected parameter calculation.
3. For every trial, coherently add the two material-specific complex pressures before taking magnitude, averaging the pings and finding the native-grid peak. A pressure contribution scales as gain × √reflectivity. Increasing gain while scaling down both reflectivities can give exactly the same predictions. We choose one representative triple by minimizing squared changes from the original in gain dB and in the two reflectivity dB values. The resulting material numbers are effective calibration coefficients.
4. First fit both calibration cases equally (B), then three times as much weight on LF (C), then LF alone (D, sensitivity only). Increasing LF weight reduces LF rod error but shifts the HF wall farther below its observed level. Among these trials B met both HF error limits. Refine the two effective material scales to minimize LF 15° calibration RMS with each HF 0° calibration error limited to ±3 dB, retaining the HF peak registration within one simulation bin. This working limit was chosen for the sweep. Refined R gives LF 15° rod/wall errors of 0.00 / +2.75 dB. Selection used Metal and calibration records only. One setting applies to both modes and both backends.
5. Compare on the unchanged LF 30° block. On Metal the two-target RMS changed from 5.11 to 3.28 dB. On CUDA it changed from {rms(cu_a):.2f} to {rms(cu):.2f} dB. The selected CUDA rod/wall errors are {signed(cu)} dB. CUDA speckle is independently seeded. For sampling uncertainty, [4,000 whole-ping bootstrap replicates](lf30-sampling.csv) give the change in the simulated peaks, pairing frame indices for Metal and independently resampling the two CUDA runs. Each bootstrap draw reselects the gate peak. The intervals describe simulated sampling only.

## Sensitivity to calibration data and the known validation records

The RMS on the four Metal calibration peaks changed from 2.48 dB (A) to 2.40 dB (R), and from 3.00 to 2.24 dB on the five unused calibration-acquisition blocks. On the *original* first 100 calibration pings, RMS increased from 2.84 to 3.46 dB, and the R HF rod error was +5.62 dB. Repeating the constrained search using those original calibration pings gives an LF 30° rod error of −6.91 dB, compared with −7.07 dB for A.

A separate cross-mode calculation fits the rod and wall to HF 0° alone, using the same 600 measured pings and the frozen source levels. The archived Metal complex responses then predict LF 15° rod/wall errors of {signed(diag['hf_only']['errors_db'][2:4])} dB and LF 30° errors of {signed(diag['hf_only']['errors_db'][4:])} dB. The original LF source setting had already been established using LF measurements. The selected R result instead tests transfer to another angle within LF, since LF 15° contributed to R.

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
"""
(HERE/'README.md').write_text(head)
