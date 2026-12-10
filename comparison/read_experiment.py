"""Decode centerline pings from either original ROS 1 Oculus recording."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from rosbags.rosbag1 import Reader
from rosbags.typesys import Stores, get_types_from_msg, get_typestore

PUBLICATION_INPUTS = {
    "hf-0deg": (392471562, "03c5ecb4d582216b879b6e0e5fd8cecf8d7e1b2fe7f02530a581d8c633c7a036"),
    "lf-15deg": (318416196, "341dddf6f5e555237969142363bfab0a33dcf98bc63585970c126426cae6a096"),
}


def check_file(source, case):
    expected_size, expected_content_hash = PUBLICATION_INPUTS[case]
    if source.stat().st_size != expected_size:
        raise ValueError("Source recording size differs from the archive inventory.")
    sha = hashlib.sha256()
    content_hash = hashlib.sha256()
    with source.open("rb") as stream:
        while block := stream.read(4 * 1024 * 1024):
            sha.update(block)
            content_hash.update(hashlib.sha256(block).digest())
    if content_hash.hexdigest() != expected_content_hash:
        raise ValueError("Source recording failed its Dropbox content hash.")
    return {"sha256": sha.hexdigest(), "size_bytes": expected_size, "dropbox_content_hash": expected_content_hash}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("case", choices=PUBLICATION_INPUTS)
    cli.add_argument("bag", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    digest = check_file(args.bag, args.case)
    args.output.mkdir(parents=True, exist_ok=True)
    store = get_typestore(Stores.ROS1_NOETIC)
    codes, indices, elapsed_s = [], [], []
    with Reader(args.bag) as reader:
        selected = [c for c in reader.connections if c.msgtype == "acoustic_msgs/msg/SonarImage"]
        if len(selected) != 1:
            raise ValueError("Expected one sonar topic")
        connection = selected[0]
        store.register(get_types_from_msg(connection.msgdef.data, connection.msgtype))
        count = 0
        previous_ns = None
        for _, timestamp, payload in reader.messages(connections=selected):
            msg = store.deserialize_ros1(payload, connection.msgtype)
            bearing = np.asarray(msg.azimuth_angles)
            ranges = np.asarray(msg.ranges)
            if (msg.data_size != 1 or msg.is_bigendian or len(msg.intensities) != len(bearing) * len(ranges)
                    or len(msg.elevation_angles) != 0):
                raise ValueError("Unexpected sonar serialization.")
            settings = list(map(float, [msg.frequency, msg.sound_speed, msg.azimuth_beamwidth, msg.elevation_beamwidth]))
            if count == 0:
                first_ns = timestamp
                ref_bearing, ref_range, ref_settings = bearing.copy(), ranges.copy(), settings
                if not (np.all(np.diff(bearing) > 0) and np.all(np.diff(ranges) > 0)):
                    raise ValueError("Invalid polar coordinate arrays.")
                middle = np.array([np.flatnonzero(bearing < 0)[-1], np.flatnonzero(bearing > 0)[0]])
            if not (np.array_equal(ref_bearing, bearing) and np.array_equal(ref_range, ranges) and settings == ref_settings):
                raise ValueError(f"Acquisition settings changed at ping {count}")
            if previous_ns is not None and timestamp <= previous_ns:
                raise ValueError("Non-increasing sonar record time.")
            previous_ns = timestamp
            if count < 100:
                grid = np.asarray(msg.intensities).reshape(len(ranges),len(bearing))
                codes.append(grid[:,middle].T.copy())
                elapsed_s.append(float(timestamp-first_ns)/1e9)
                indices.append(count)
            count += 1
        if count != connection.msgcount or len(codes) != 100:
            raise ValueError("Message count disagrees with the bag index.")
    codes = np.stack(codes)
    mean = codes.mean(axis=0, dtype=np.float64)
    np.savez_compressed(args.output / f"{args.case}-100-pings.npz", range_m=ref_range,
                        all_bearings_rad=ref_bearing, selected_beam_indices=middle,
                        ping_indices=indices, elapsed_s=elapsed_s, intensity_code=codes)
    with (args.output / f"{args.case}-range-profile.csv").open("w",newline="") as out:
        w = csv.writer(out)
        w.writerow(["range_m","lower_bearing_mean_code","upper_bearing_mean_code"])
        w.writerows(zip(ref_range,mean[0],mean[1]))
    metadata = dict(case=args.case,source=digest,ros_type=connection.msgtype,connection_md5=connection.digest,
                    all_sonar_messages_decoded=count,selected_ping_indices=[0,99],
                    duration_selected_s=elapsed_s[-1],total_duration_s=(previous_ns-first_ns)/1e9,
                    frequency_hz=ref_settings[0],sound_speed_field=ref_settings[1],
                    beamwidth_deg=np.rad2deg(ref_settings[2:]).tolist(),
                    n_beams=len(ref_bearing),n_ranges=len(ref_range),range_extent_m=ref_range[[0,-1]].tolist(),
                    bearing_extent_deg=np.rad2deg(ref_bearing[[0,-1]].astype(float)).tolist(),
                    selected_bearings_deg=np.rad2deg(ref_bearing[middle].astype(float)).tolist(),
                    selected_beams=middle.tolist(),data_size_bytes=1,packing="range-major, beam-fast",
                    units="instrument intensity code (uint8)",summary="arithmetic mean of the first 100 pings; each center beam retained separately")
    (args.output / f"{args.case}-record.json").write_text(json.dumps(metadata,indent=2)+"\n")
    print(json.dumps(metadata))


if __name__ == "__main__":
    main()
