"""Decode the three 50 cm acquisitions selected in the 2021 experiment report."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

CASES = {
    'hf-0deg': ('fe2dc2f7332fb4e919a3e036d8dbdf30249db6d839c9e5c354230514115b8d03', (.45,.56)),
    'lf-15deg': ('9cfad0a81239ccef3fab86db146c3ef20f19e5493a00e3a09c9157638bfe0266', (.45,.56)),
    'lf-30deg': ('3b11e992d2816afe055f76e7e9b7dfb0d319f6251164fdbd94d1ba629fa99403', (.50,.62)),
}
WALL = (1.54,1.68)
BACKGROUND = (.80,1.20)


def save(path, rows):
    with path.open('w',newline='') as f:
        writer = csv.DictWriter(f,rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def summarize(case, path, out):
    if path.suffix == '.npz':
        with np.load(path,allow_pickle=False) as record:
            digest = str(record['source_sha256'])
            assert digest == CASES[case][0] and str(record['case']) == case
            score(case, digest, record['range_m'], record['bearings_rad'], float(record['frequency_hz']),
                  int(record['beam']), record['center_codes'], out)
        return
    from rosbags.rosbag1 import Reader
    from rosbags.typesys import Stores, get_typestore, get_types_from_msg
    expected, _ = CASES[case]
    with path.open('rb') as f:
        digest = hashlib.file_digest(f,'sha256').hexdigest()
    if digest != expected:
        raise ValueError('Acquisition hash differs from the original')
    store=get_typestore(Stores.ROS1_NOETIC)
    rows=[]
    with Reader(path) as reader:
        conn,=[c for c in reader.connections if c.msgtype=='acoustic_msgs/msg/SonarImage']
        store.register(get_types_from_msg(conn.msgdef.data,conn.msgtype))
        for _,_,raw in reader.messages(connections=[conn]):
            msg=store.deserialize_ros1(raw,conn.msgtype)
            if not rows:
                axis=msg.ranges.copy()
                bearings=msg.azimuth_angles.copy()
                freq=msg.frequency
                beam=int(np.flatnonzero(bearings<=0)[-1])
            if (not np.array_equal(msg.ranges,axis) or not np.array_equal(msg.azimuth_angles,bearings)
                    or msg.data_size!=1 or msg.is_bigendian or msg.frequency!=freq or beam!=127):
                raise ValueError('Sonar encoding, frequency or native grid changed')
            rows.append(msg.intensities.reshape(len(axis),len(bearings))[:,beam].copy())
    values=np.stack(rows)
    out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/f'{case}-center.npz',case=case,source_sha256=digest,range_m=axis,
                        bearings_rad=bearings,frequency_hz=freq,beam=beam,center_codes=values)
    score(case,digest,axis,bearings,freq,beam,values,out)


def score(case,digest,axis,bearings,freq,beam,values,out):
    assert values.dtype == np.uint8 and values.shape[1] == len(axis)
    assert beam == 127 and len(bearings) == 256 and np.all(np.diff(axis)>0)
    rod=CASES[case][1]
    groups=len(values)//100
    means=values[:groups*100].reshape(groups,100,-1).mean(axis=1)
    out.mkdir(parents=True,exist_ok=True)
    all_peaks=[]
    for g,mean in enumerate(means):
        bg=float(np.median(mean[(axis>=BACKGROUND[0]) & (axis<=BACKGROUND[1])]))
        for target, (lo,hi) in [('rod',rod),('wall',WALL)]:
            selected=np.flatnonzero((axis>=lo)&(axis<=hi))
            i=selected[np.argmax(mean[selected])]
            all_peaks.append(dict(case=case,first_ping=100*g,last_ping=100*g+99,target=target,
                                  gate_min_m=lo,gate_max_m=hi,peak_range_m=float(axis[i]),
                                  peak_code=float(mean[i]),peak_db=float(20*np.log10(mean[i])),
                                  background_code=bg,peak_to_background_db=float(20*np.log10(mean[i]/bg))))
    save(out/f'{case}-peaks.csv',all_peaks[:2])
    save(out/f'{case}-repeatability.csv',all_peaks)
    save(out/f'{case}-profile.csv',[dict(range_m=float(r),mean_code_0_99=float(means[0,i]),
         mean_code_100_199=float(means[1,i]),min_block_mean=float(means[:,i].min()),
         max_block_mean=float(means[:,i].max())) for i,r in enumerate(axis)])
    meta=dict(case=case,source_sha256=digest,recorded_messages=len(values),range_bins=len(axis),
              bearings=len(bearings),beam=beam,beam_deg=float(np.rad2deg(bearings[beam])),
              frequency_hz=freq,complete_100_ping_groups=groups,background_m=BACKGROUND)
    (out/f'{case}-record.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=CASES)
    parser.add_argument('record',type=Path,help='Original ROS bag or the public center-beam NPZ')
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    summarize(args.case,args.record,args.output)
