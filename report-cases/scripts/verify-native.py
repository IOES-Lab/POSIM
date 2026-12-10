"""Verify the calibrated SDF, material, live ROS image and full complex solver frame."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import replay

base=Path(__file__).resolve().parents[1]
lock=json.loads((base/'parameter-lock.json').read_text())
proof={}
for case,rig in lock['rig'].items():
    sdf=base/'worlds'/f'{case}-calibrated.sdf'
    assert replay.digest(sdf)==lock['all_calibrated_sdf_sha256'][case]
    native=base/'captures'/f'{case}-calibrated'/'material'
    dispatch=base/'inputs'/case/'diagnostic'
    hashes={name:replay.digest(native/name) for name in replay.FIELDS}
    expected={name:replay.digest(dispatch/name) for name in replay.FIELDS}
    assert hashes==expected,(case,[name for name in hashes if hashes[name]!=expected[name]])
    fields=replay.read_settings(native)
    assert float(fields['gain_v120'])==lock['parameters']['sensor_gain']
    assert float(fields['source_level'])==170
    with np.load(base/'results'/case/'samples.npz') as data:
        frame=data['full_reference_frame']
        assert frame.dtype==np.complex64 and int(data['reference_frame_index'])==3
        assert frame.tobytes()==(native/'dispatch-cf32.bin').read_bytes()
    ros_db=np.load(native/'published-db.npy')
    with np.errstate(divide='ignore'):
        calculated=20*np.log10(np.abs(frame.astype('complex128')))
    np.testing.assert_array_equal(np.isfinite(ros_db),np.isfinite(calculated))
    valid=np.isfinite(calculated)
    error=float(np.max(np.abs(ros_db[valid]-calculated[valid])))
    assert error<2e-5
    scene=ET.parse(sdf)
    pose=np.fromstring(scene.find(".//model[@name='aluminum_6061_rod']/pose").text,sep=' ')
    assert np.isclose(np.rad2deg(pose[5]),rig['angle_deg'])
    length=float(scene.find(".//model[@name='aluminum_6061_rod']//cylinder/length").text)
    hinge=pose[:3]+length/2*np.array([-np.sin(pose[5]),np.cos(pose[5]),0])
    np.testing.assert_allclose(hinge,rig['pivot_xyz_m'],rtol=0,atol=1e-9)
    msg=json.loads((native/'messages.jsonl').read_text())
    assert msg['stamp_ns']==int(fields['stamp_ns'])
    proof[case]={'matching_dispatch_files':len(hashes),'input_sha256':hashes,'matching_full_complex_cells':int(frame.size),
                 'full_complex_frame3_sha256':replay.digest(native/'dispatch-cf32.bin'),
                 'ros_max_abs_db_residual':error,'ros_finite_cells':int(valid.sum()),
                 'same_positive_y_endcap_xyz_m':hinge.tolist(),'ros_stamp_ns':msg['stamp_ns']}
replay.write_json(base/'proofs/native-verification.json',proof)
print({k:(v['matching_full_complex_cells'],v['ros_max_abs_db_residual']) for k,v in proof.items()})
