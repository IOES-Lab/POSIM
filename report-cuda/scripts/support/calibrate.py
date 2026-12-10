#!/usr/bin/env python3
"""Calibrate HF material contrast and gain, then run fixed HF and LF predictions."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PIN = "e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba"
GATES = {"rod": (0.45, 0.60), "wall": (1.54, 1.70)}
FIELDS = ("input.txt", "depth.bin", "normal.bin", "reflectivity.bin", "ranges.bin",
          "receiver.bin", "window.bin", "elevation.bin", "matrix.bin")
WALL_REFLECTIVITY = 0.001
TRAIN = 100
TOTAL = 900


def read_settings(directory):
    return dict(line.split() for line in (directory/"input.txt").read_text().splitlines())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False)+"\n")


def geometry(case, world):
    diag = world/"captures"/case/"diagnostic"
    s = read_settings(diag)
    maskfile = diag/"material-id.u8"
    mask = np.fromfile(maskfile, "u1").reshape(int(s["rays"]), int(s["beams"]))
    assert set(np.unique(mask)) <= {0,1,2} and np.any(mask==1) and np.any(mask==2)
    assert s["backend"]=="wgpu" and int(s["beams"])==256 and int(s["physical"])==0
    assert int(s["stride"])==1 and int(s["frame_index"])==3
    return diag, s, maskfile, mask


def materialize(case, world, dest, rod, wall, gain):
    source, settings, maskfile, mask = geometry(case, world)
    dest.mkdir(parents=True, exist_ok=True)
    written = np.zeros(mask.shape, dtype="<f4")
    written[mask==1] = rod
    written[mask==2] = wall
    for name in FIELDS:
        if name=="reflectivity.bin":
            written.tofile(dest/name)
        elif name=="input.txt":
            lines=(source/name).read_text().splitlines()
            assert sum(l.startswith("gain_v120 ") for l in lines)==1
            (dest/name).write_text("\n".join(f"gain_v120 {float(np.float32(gain)):.17g}"
                if l.startswith("gain_v120 ") else l for l in lines)+"\n")
        else:
            shutil.copyfile(source/name, dest/name)
            assert digest(source/name)==digest(dest/name)
    if read_settings(dest)["gain_v120"] != format(float(np.float32(gain)), ".17g"):
        raise RuntimeError("sensor gain mismatch")
    assert np.array_equal(np.fromfile(dest/"reflectivity.bin","<f4").reshape(mask.shape),written)
    return {"source_dispatch_sha256":{f:digest(source/f) for f in FIELDS},
            "actual_kernel_input_sha256":{f:digest(dest/f) for f in FIELDS},
            "material_id_sha256":digest(maskfile), "pixels":{"rod":int((mask==1).sum()),
            "wall":int((mask==2).sum()), "no_hit":int((mask==0).sum())},
            "rod_reflectivity":float(np.float32(rod)), "wall_reflectivity":float(np.float32(wall)),
            "sensor_gain":float(np.float32(gain))}


def replay(exe, diag, count, out, archive):
    if subprocess.check_output([exe,"--commit"],text=True).strip()!=PIN:
        raise ValueError("incorrect production source revision")
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="oculus-calibration-") as tmp:
        raw=Path(tmp)/"raw"
        env=dict(os.environ, WGPU_BACKEND="metal")
        result=subprocess.run([exe, "wgpu",diag,raw,str(count)],env=env,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (out/"kernel.log").write_text(result.stdout)
        result.check_returncode()
        assert "selected adapter: Apple M3 Max" in result.stdout and f"completed_pings {count}" in result.stdout
        s=read_settings(diag); nr=int(s["frequencies"]); nb=int(s["beams"])
        centers=np.fromfile(raw/"central.cf32","<c8").reshape(count,2,nr)
        reference=np.fromfile(raw/"reference-frame.cf32","<c8").reshape(nb,nr)
        power=np.fromfile(raw/"mean-power.f64","<f8").reshape(nb,nr)
        assert np.isfinite(centers).all() and np.isfinite(reference).all() and np.isfinite(power).all()
        np.testing.assert_array_equal(reference[nb//2-1:nb//2+1],centers[3])
        np.testing.assert_allclose(power[nb//2-1:nb//2+1],np.mean(np.abs(centers.astype(np.complex128))**2,axis=0),rtol=3e-14)
        assert len({hashlib.sha256(z.tobytes()).digest() for z in centers})==count
        angles=np.fromfile(diag/"receiver.bin","<f4")
        ranges=np.fromfile(diag/"ranges.bin","<f4")
        vals=dict(central_complex=centers,center_beam_ids=np.array([nb//2-1,nb//2],np.int32),
                  range_m=ranges,receiver_rad=angles,frame_indices=np.arange(count,dtype=np.int32))
        if archive:
            vals.update(mean_power_all_pings=power,full_reference_frame=reference,reference_frame_index=np.int32(3))
        np.savez_compressed(out/"samples.npz",**vals)
        shutil.copyfile(raw/"pings.csv",out/"pings.csv")
    return {"adapter":"Apple M3 Max","backend":"WGPU Metal","source_revision":PIN,
            "executable_sha256":digest(exe),"samples_sha256":digest(out/"samples.npz"),
            "frames":count,"unique_central_complex_results":count,"seed":int(s["seed"])}


def basis(opts):
    case="hf-15deg"
    native, _, _, mask=geometry(case,opts.world)
    result=opts.out/"training"
    for label, rod, wall in (("rod",WALL_REFLECTIVITY,0.),("wall",0.,WALL_REFLECTIVITY)):
        out=result/label
        with tempfile.TemporaryDirectory(prefix="oculus-basis-input-") as tmp:
            diag=Path(tmp)
            info=materialize(case,opts.world,diag,rod,wall,1.)
            info.update(replay(opts.executable,diag,TRAIN,out,False))
            write_json(out/"run.json",info)
    s=read_settings(native)
    refl=np.fromfile(native/"reflectivity.bin","<f4").reshape(mask.shape)
    assert np.all(refl[mask>0]==np.float32(WALL_REFLECTIVITY))
    parts=[]
    for name in ("rod","wall"):
        with np.load(result/name/"samples.npz") as z:
            parts.append(z["central_complex"][int(s["frame_index"])].astype(np.complex128))
    measured=np.fromfile(native/"dispatch-cf32.bin","<c8").reshape(int(s["beams"]),int(s["frequencies"]))[127:129].astype(np.complex128)
    predicted=(parts[0]+parts[1])*np.float32(float(s["gain_v120"]))
    rel=float(np.linalg.norm(predicted-measured)/np.linalg.norm(measured))
    assert rel<2e-5, f"masked sums disagree with original native complex result, relative L2 {rel}"
    write_json(result/"native-superposition.json",{"relative_l2_difference":rel,"native_frame":int(s["frame_index"]),"beams":[127,128],
                "native_pressure_file_sha256":digest(native/"dispatch-cf32.bin")})


def gate_peaks(profile,ranges):
    out={}
    for label,(lo,hi) in GATES.items():
        ids=np.flatnonzero((ranges>=lo)&(ranges<=hi))
        i=int(ids[np.argmax(profile[ids])])
        val=float(profile[i])
        out[label]={"index":i,"range_m":float(ranges[i]),"mean_amplitude":val,"db":20*math.log10(val)}
    return out


def fit(opts):
    with opts.hf_targets.open() as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==2
    measured={}
    for row in rows:
        key=row["target"]
        assert row["case"]=="hf-calibration" and int(row["first_ping"])==0 and int(row["last_ping"])==99
        assert (float(row["gate_min_m"]),float(row["gate_max_m"]))==GATES[key]
        measured[key]={"db":float(row["peak_db"]), "range_m":float(row["peak_range_m"]),
                       "peak_mean_code":float(row["peak_code"]), "tied_bins":int(row["tied_bins"]),
                       "last_tied_range_m":float(row["peak_tie_last_range_m"])}
        assert abs(measured[key]["db"]-20*math.log10(measured[key]["peak_mean_code"]))<1e-10
    assert set(measured)=={"rod","wall"}
    targets={key:float(measured[key]["db"]) for key in GATES}
    with np.load(opts.out/"training/rod/samples.npz") as z:
        A=z["central_complex"][:,0].astype(np.complex128)
        ranges=z["range_m"]
    with np.load(opts.out/"training/wall/samples.npz") as z:
        B=z["central_complex"][:,0].astype(np.complex128)
        np.testing.assert_array_equal(ranges,z["range_m"])
    def evaluate(log_ratio):
        peaks=gate_peaks(np.abs(B+math.exp(log_ratio)*A).mean(axis=0),ranges)
        return (peaks["rod"]["db"]-peaks["wall"]["db"])-(targets["rod"]-targets["wall"]),peaks
    # Scan for positive solutions; report ambiguous or unreachable contrast.
    grid=np.linspace(math.log(1e-5),math.log(1e3),161)
    vals=[evaluate(x)[0] for x in grid]
    roots=[(grid[i],grid[i+1]) for i in range(len(grid)-1) if vals[i]*vals[i+1]<=0]
    if len(roots)!=1:
        raise ValueError(f"expected one identifiable material contrast, found {len(roots)} roots")
    lo,hi=roots[0]
    sign=evaluate(lo)[0]
    for _ in range(60):
        mid=(lo+hi)/2
        if sign*evaluate(mid)[0]<=0: hi=mid
        else: lo=mid
    midpoint=(lo+hi)/2
    _, peaks=evaluate(midpoint)
    gain_db=sum(targets[k]-peaks[k]["db"] for k in GATES)/2.
    gain=10.**(gain_db/20.)
    rod=WALL_REFLECTIVITY*math.exp(2*midpoint)
    assert 0<rod<=1 and gain>0
    # The wall coefficient fixes the common scale. Check the remaining material direction locally.
    step=1e-3*math.log(10.)/20.
    contrast_slope=(evaluate(midpoint+step)[0]-evaluate(midpoint-step)[0])/(2e-3)
    assert abs(contrast_slope)>0.1, "rod material contrast is poorly identified by these gates"
    settings={"contrast_change_db_per_db_rod_pressure":contrast_slope, "training_case":"hf-15deg","training_frames":[0,99],"hf_targets":measured,
              "target_file_sha256":digest(opts.hf_targets),"wall_reflectivity_gauge":WALL_REFLECTIVITY,
              "sensor_gain":float(np.float32(gain)),"rod_reflectivity":float(np.float32(rod)),
              "rod_to_wall_pressure_ratio":math.exp(midpoint),"sensor_gain_db":gain_db,
              "uncalibrated_gain_rod_scaled_peaks":peaks,"range_gates_m":GATES,
              "scale":"relative display-code amplitude (20 log10); device pressure calibration is unknown"}
    write_json(opts.out/"calibration.json",settings)
    print(json.dumps(settings,indent=2))


def final_run(opts):
    settings=json.loads((opts.out/"calibration.json").read_text())
    for case in opts.cases:
        out=opts.out/"results"/case
        diag=opts.out/"inputs"/case/"diagnostic"
        info=materialize(case,opts.world,diag,settings["rod_reflectivity"],settings["wall_reflectivity_gauge"],settings["sensor_gain"])
        info.update(replay(opts.executable,diag,TOTAL,out,True))
        info["calibration_file_sha256"]=digest(opts.out/"calibration.json")
        write_json(out/"run.json",info)
        with np.load(out/"samples.npz") as z:
            center=z["central_complex"][:,0].astype(np.complex128)
            ranges=z["range_m"]
        profiles=np.mean(np.abs(center).reshape(TOTAL//100,100,-1),axis=1)
        blocks=[gate_peaks(p,ranges) for p in profiles]
        with (out/"mean-amplitude-profiles.csv").open("w",newline="") as stream:
            rows=csv.writer(stream)
            rows.writerow(["range_m",*[f"mean_magnitude_f{i}_to_{i+99}" for i in range(0,TOTAL,100)]])
            rows.writerows(np.column_stack((ranges,profiles.T)))
        metrics={"case":case,"primary_frames":[100,199],"training_frames":[0,99],
                 "peak_definition":"maximum of mean linear magnitude across 100 pings in native range window",
                 "independent_blocks":[[i,i+99] for i in range(100,TOTAL,100)],"blocks":blocks,"estimates":{}}
        for key in GATES:
            all_db=np.array([m[key]["db"] for m in blocks[1:]])
            all_range=np.array([m[key]["range_m"] for m in blocks[1:]])
            metrics["estimates"][key]={"primary":blocks[1][key],"new_block_db_std":float(all_db.std(ddof=1)),
                "new_block_db_range":[float(all_db.min()),float(all_db.max())],
                "new_block_range_m_minmax":[float(all_range.min()),float(all_range.max())]}
            if case=="hf-15deg":
                target=settings["hf_targets"][key]
                assert abs(blocks[0][key]["db"]-target["db"])<1e-3, "production HF calibration check failed"
                for name,peak in (("fit_check",blocks[0][key]),("primary",blocks[1][key])):
                    metrics["estimates"][key][name+"_error_db"]=peak["db"]-target["db"]
                    metrics["estimates"][key][name+"_error_m"]=peak["range_m"]-target["range_m"]
        write_json(out/"metrics.json",metrics)
        print(case,metrics["estimates"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["basis","fit","final"])
    p.add_argument("--world",type=Path,default=ROOT.parent/"worlds")
    p.add_argument("--out",type=Path,default=ROOT)
    p.add_argument("--executable",type=Path)
    p.add_argument("--hf-targets",type=Path,default=ROOT.parent/"measurements"/"hf-calibration-peaks.csv")
    p.add_argument("--cases",nargs="+",choices=["hf-15deg","lf-15deg"],default=["hf-15deg","lf-15deg"])
    opts=p.parse_args()
    if opts.action in ("basis","final"):
        if opts.executable is None: p.error("--executable is required for real hardware runs")
        opts.executable=opts.executable.resolve()
    {"basis":basis,"fit":fit,"final":final_run}[opts.action](opts)


if __name__=="__main__":
    main()
