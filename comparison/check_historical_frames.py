"""Check the three indices in the archived plotting script against the editable figure."""
import argparse
import json
from pathlib import Path

import numpy as np
from rosbags.rosbag1 import Reader
from rosbags.typesys import Stores, get_types_from_msg, get_typestore
from read_experiment import check_file

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("case")
    cli.add_argument("bag",type=Path)
    cli.add_argument("master",type=Path)
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    digest=check_file(args.bag,args.case)
    with np.load(args.master,allow_pickle=False) as master:
        x,y=master["x"],master["y"]
    selections = {
        "historical_matlab_one_based": [99,599,1099],
        "alternate_zero_based": [100,600,1100],
        "first_100": list(range(100)),
    }
    store=get_typestore(Stores.ROS1_NOETIC)
    frames={}
    with Reader(args.bag) as reader:
        con,=[c for c in reader.connections if c.msgtype=="acoustic_msgs/msg/SonarImage"]
        store.register(get_types_from_msg(con.msgdef.data,con.msgtype))
        wanted=set(i for indices in selections.values() for i in indices)
        for i,(_,_,payload) in enumerate(reader.messages(connections=[con])):
            if i in wanted:
                msg=store.deserialize_ros1(payload,con.msgtype)
                bearing=msg.azimuth_angles[127]
                rr=msg.ranges.astype(float)*np.cos(float(bearing))
                frames[i]=msg.intensities.reshape(len(rr),len(msg.azimuth_angles))[:,127].copy()
            if i==max(wanted):
                break
    result={}
    for name,indices in selections.items():
        code=np.array([frames[i] for i in indices]).mean(axis=0)
        with np.errstate(divide="ignore"):
            delta=20*np.log10(code) - 5 - y
        result[name]=dict(n=len(indices),bins=len(y),compared_bins=int(np.isfinite(delta).sum()),
                          within_1e_minus_8=int(np.sum(abs(delta)<1e-8)),
                          max_abs_level_error=float(np.max(abs(delta))),
                          rms_level_error=float(np.sqrt(np.mean(delta**2))))
    record=dict(case=args.case,source_sha256=digest["sha256"],
                beam_index=127,max_abs_projected_range_error_m=float(np.max(abs(rr-x))),selections=result)
    args.output.write_text(json.dumps(record,indent=2)+"\n")
    print(json.dumps(record))
if __name__=="__main__":
    main()
