"""Check every frozen buffer against the published sensor frame and independent stock ping."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument('captures',type=Path)
parser.add_argument('output',type=Path)
args=parser.parse_args()
results={}
for case,beams,samples in [('hf-0deg',512,709),('lf-15deg',512,709),('hf-0deg-acq',256,703),('lf-15deg-acq',256,400)]:
    diagnostic=args.captures/case/'diagnostic'
    stock=args.captures/case/'stock'
    params=dict(line.split() for line in (diagnostic/'input.txt').read_text().splitlines())
    assert (int(params['beams']),int(params['rays']),int(params['frequencies'])) == (beams,102,samples)
    assert (params['backend'],params['physical'],params['frame_index'],params['seed'],params['stride']) == ('wgpu','0','3','12345','1')
    assert 'selected adapter:' in (diagnostic/'server.log').read_text()
    assert 'selected adapter:' in (stock/'server.log').read_text()
    data={}
    for key,shape in {'depth':(102,beams),'normal':(102,beams,3),'reflectivity':(102,beams),
                      'matrix':(beams,beams),'ranges':(samples,), 'window':(samples,),
                      'receiver':(beams,), 'elevation':(102,)}.items():
        data[key] = np.fromfile(diagnostic/f'{key}.bin','<f4').reshape(shape)
        assert np.isfinite(data[key]).all(),key
    np.testing.assert_array_equal(data['reflectivity'],np.full((102,beams),0.001,dtype='<f4'))
    assert 0.40 < data['depth'].min() < .47 and 1.63 < data['depth'].max() < 1.72
    raw=np.fromfile(diagnostic/'dispatch-cf32.bin','<c8').reshape(beams,samples)
    db=np.load(diagnostic/'published-db.npy',allow_pickle=False)
    axes=json.loads((diagnostic/'axes.json').read_text())
    np.testing.assert_array_equal(data['ranges'],np.asarray(axes['ranges_m'],'<f4'))
    assert np.isfinite(raw).all() and np.isfinite(db).all()
    delta=float(np.abs(20*np.log10(np.abs(raw.astype(np.complex128)))-db).max())
    assert delta<.00002
    # Identify the equal frame without relying on the simulator's scheduler stamp.
    stock_receipts=[json.loads(line) for line in (stock/'messages.jsonl').read_text().splitlines()]
    assert len(stock_receipts)==8
    same=[r for r in stock_receipts if np.array_equal(np.load(stock/r['filename'],allow_pickle=False), db)]
    assert len(same)==1 and same[0]['arrival']==3
    assert json.loads((stock/'axes.json').read_text()) == axes
    central=[beams//2-1,beams//2]
    x,y=np.asarray(axes['beam_directions_xyz'])[central,:2].T
    profile_peaks={}
    for name,start,stop in [('rod',.35,.70),('far_wall',1.45,1.82)]:
        keep=(data['ranges']>=start)&(data['ranges']<=stop)
        index=np.flatnonzero(keep)[np.argmax(db[central,:][:,keep],axis=1)]
        profile_peaks[name]=[{'range_m':float(data['ranges'][j]),'level_db':float(db[i,j])}
                            for i,j in zip(central,index)]
    results[case]={
        'counts':{'geometry_rows':102, 'receivers':beams,'range_samples':samples, 'valid_geometry_pixels':int(np.isfinite(data['depth']).sum())},
        'closest_center_beams_zero_based':central, 'center_azimuth_deg':np.rad2deg(np.arctan2(y,x)).tolist(),
        'range_start_end_m':data['ranges'][[0,-1]].tolist(),'range_step_m':float(data['ranges'][1]),
        'depth_min_max_m':[float(data['depth'].min()),float(data['depth'].max())],
        'central_row_center_beam_depth_m':data['depth'][51,central].tolist(),
        'unadjusted_center_beam_peak_in_search_windows_one_ping':profile_peaks,
        'published_diagnostic_frame_index':3,'diagnostic_gazebo_time_ns':int(params['stamp_ns']),
        'stock_matching_ros_message':same[0], 'stock_frames_checked':len(stock_receipts),
        'published_db_max_abs_stock_vs_diagnostic':0.,'max_db_error_from_saved_complex_f64_evaluation':delta,
        'stock_and_diagnostic_axes_equal':True, 'published_frame_bytes_sha256': hashlib.sha256(db.astype('<f4').tobytes(order='C')).hexdigest()
    }
args.output.write_text(json.dumps(results,indent=2)+'\n')
