"""Recreate the two Oculus comparisons from the adjacent source and result directories."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

CASES = {"hf-0deg": "HF · 2.1 MHz · 0°", "lf-15deg": "LF · 1.2 MHz · 15°"}
BACKENDS = {"wgpu": "WGPU / Metal", "cuda": "CUDA / Quadro", "cpu": "Simplified CPU"}
COLORS = {"wgpu": "#0072B2", "cuda": "#B45000", "cpu": "#16735C"}
GATES = {"rod": (.35, .72), "wall": (1.40, 1.85)}
GRID = {"": "Nominal paper grid", "-acq": "Instrument sample counts"}

def db(power):
    with np.errstate(divide="ignore"):
        return 10 * np.log10(power)

def gated_peak(r, y, bounds):
    keep = (r >= bounds[0]) & (r <= bounds[1]) & np.isfinite(y)
    if not keep.any():
        return (float("nan"),) * 3
    peak = y[keep].max()
    bins = r[keep & (y == peak)]
    return bins[0], bins[-1], peak

def save_csv(path, header, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def process(root, out, recorded):
    out.mkdir(parents=True, exist_ok=True)
    peaks, profiles, differences, annotated = [], [], [], []
    refs = {m["case"]: m["native_gated_peaks"] for m in json.loads((root/"measurements"/"reference-crosscheck.json").read_text())}
    for suffix, grid in GRID.items():
        fig, axes = plt.subplots(3, 2, sharex=True, figsize=(10, 7), layout="constrained")
        imagefig, images = plt.subplots(3, 2, sharex="col", sharey=True, figsize=(10, 7), layout="constrained")
        for col, (case, title) in enumerate(CASES.items()):
            axes[0, col].set_title(title)
            images[0, col].set_title(title)
            traces = np.genfromtxt(root/"measurements"/(case+".csv"), delimiter=",", names=True)
            r = traces["range_m"]
            axes[0,col].fill_between(r, traces["stroke_low"], traces["stroke_high"], color="#A44500", alpha=.65, label="Published experimental trace")
            axes[0,col].plot(r, traces["measured_relative_level"], color="#A44500", lw=.6)
            ref = refs[case]
            for feature in ("rod","tank_wall"):
                item = ref[feature]
                axes[0,col].annotate("Rod" if feature=="rod" else "Far wall", (item["range_m"],item["relative_level"]),
                                     xytext=(0,9),textcoords="offset points",ha="center",fontsize=8)
            if case=="lf-15deg":
                axes[0,col].annotate("Other return",(.670,43.2),xytext=(15,3),textcoords="offset points",fontsize=8)
            collected = {}
            def record(label, rr, yy, units, displayed=None):
                stationary = {}
                for feature, gate in GATES.items():
                    stationary[feature] = gated_peak(rr, yy, gate)
                contrast = stationary["wall"][2] - stationary["rod"][2]
                for feature, (lo, hi, level) in stationary.items():
                    peaks.append((case,grid,label,feature,lo,hi,level,units,contrast))
                values = yy if displayed is None else displayed
                profiles.extend((case,grid,label,float(x),float(y),float(v),units) for x,y,v in zip(rr,values,yy))
                collected[label] = stationary
            record("Published raster",r,traces["stroke_high"],"published relative level",traces["measured_relative_level"])
            if recorded and not suffix:
                device=np.genfromtxt(recorded/(case+"-range-profile.csv"),delimiter=",",names=True)
                record("Oculus first 100",device["range_m"],device["lower_bearing_mean_code"],"mean instrument code")
            for row,(backend,label) in enumerate(BACKENDS.items()):
                with np.load(root/"backends"/"results"/(case+suffix)/(backend+".npz"), allow_pickle=False) as d:
                    r = d["range_m"].astype(float)
                    beam = int(d["central_beam_ids"][0])
                    power = d["mean_power"]
                    central = np.abs(d["central_complex"][:,0].astype(np.complex128)) ** 2
                    np.testing.assert_allclose(power[beam],central.mean(axis=0),rtol=1e-5,atol=0)
                    y = db(power[beam])
                    record(label,r,y,"dB re 1 simulator pressure unit")
                    ax = axes[2 if backend=="cpu" else 1,col]
                    if backend=="cpu":
                        good=np.isfinite(y)
                        ax.scatter(r[good],y[good],s=4,color=COLORS[backend],label="Nonzero CPU bins")
                    else:
                        ax.plot(r,y,lw=.85,color=COLORS[backend],alpha=.9,label=label)
                    bearing=np.rad2deg(d["bearing_rad"].astype(float))
                    rel = db(power) - db(power.max())
                    img=images[row,col].pcolormesh(bearing,r,np.maximum(rel,-50).T,vmin=-50,vmax=0,shading="auto",cmap="magma",rasterized=True)
                    if col==0: images[row,col].set_ylabel(label+"\nRange (m)")
                    for feature in GATES:
                        lo,hi,_=collected["Published raster"][feature]
                        model_lo,model_hi,_=collected[label][feature]
                        differences.append((case,grid,label,feature,model_lo-hi,model_hi-lo))
                        native = ref["tank_wall" if feature=="wall" else "rod"]
                        annotated.append((case,grid,label,feature,native["range_m"],native["relative_level"],model_lo,model_hi,
                                          collected[label][feature][2],model_lo-native["range_m"],model_hi-native["range_m"]))
            for ax in axes[:,col]:
                ax.set_xlim(0,2)
                for left,right in GATES.values(): ax.axvspan(left,right,color="#99A8B7",alpha=.12,zorder=-2)
                ax.grid(axis="y",lw=.4,alpha=.45)
                ax.legend(loc="lower right" if ax is axes[0,col] else "upper right",fontsize=8,framealpha=.88)
            axes[-1,col].set_xlabel("Range (m)")
            images[-1,col].set_xlabel("Bearing (degrees)")
        axes[0,0].set_ylabel("Published relative level")
        axes[1,0].set_ylabel("GPU level (simulator dB)")
        axes[2,0].set_ylabel("CPU level (simulator dB)")
        for row in range(3):
            low=min(a.get_ylim()[0] for a in axes[row]); high=max(a.get_ylim()[1] for a in axes[row])
            if row == 0: high += 0.16 * (high-low)
            for a in axes[row]: a.set_ylim(low, high)
        fig.suptitle("Oculus M1200d and POSIM v1.2.0  |  "+grid+"\nCenter beam · shaded bands mark the rod and far-wall search windows",fontsize=14)
        imagefig.suptitle("Simulated tank echoes  |  "+grid+"\nEach image uses its own 50 dB display range",fontsize=14)
        imagefig.colorbar(img,ax=images.ravel().tolist(),label="dB relative to each image maximum",shrink=.8)
        tag = "instrument-grid" if suffix else "paper-grid"
        fig.savefig(out/("oculus-profiles-"+tag+".png"),dpi=175)
        imagefig.savefig(out/("oculus-images-"+tag+".png"),dpi=175)
        plt.close(fig); plt.close(imagefig)
    save_csv(out/"annotated-returns.csv",["case","grid","backend","annotated_feature","published_native_range_m","published_relative_level","sim_min_range_m","sim_max_range_m","sim_level_db","sim_minus_published_min_m","sim_minus_published_max_m"],annotated)
    save_csv(out/"peaks.csv",["case","grid","source","feature","peak_left_m","peak_right_m","peak_level","unit","wall_minus_rod"],peaks)
    save_csv(out/"profiles.csv",["case","grid","source","range_m","centerline_level","peak_search_level","unit"],profiles)
    save_csv(out/"range-differences.csv",["case","grid","backend","feature","model_minus_published_min_m","model_minus_published_max_m"],differences)

if __name__=="__main__":
    here=Path(__file__).resolve().parent
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=here.parent)
    parser.add_argument("--output",type=Path,default=here/"results")
    parser.add_argument("--recorded-dir",type=Path,help="Optional directory with locally decoded private bag profiles")
    args=parser.parse_args()
    process(args.root,args.output,args.recorded_dir)
