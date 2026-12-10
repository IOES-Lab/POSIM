"""Pack frozen native dispatch inputs, then run the production Metal replay driver."""
import hashlib,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PIN = "e0ef55a24a9ddd1c1d3a51b34102baf6fc6d4eba"
FIELDS = ("input.txt", "depth.bin", "normal.bin", "reflectivity.bin", "ranges.bin",
          "receiver.bin", "window.bin", "elevation.bin", "matrix.bin")
WALL_REFLECTIVITY = 0.001
TRAIN = 100
TOTAL = 200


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
        selected = re.search(r"selected adapter: (.+)", result.stdout)
        assert selected and "using only Backends(METAL)" in result.stdout and f"completed_pings {count}" in result.stdout
        adapter = selected.group(1).strip()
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
    return {"adapter":adapter,"backend":"WGPU Metal","source_revision":PIN,
            "executable_sha256":digest(exe),"samples_sha256":digest(out/"samples.npz"),
            "frames":count,"unique_central_complex_results":count,"seed":int(s["seed"])}


