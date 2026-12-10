"""Save the raw native measurement, on its original range/beam axes."""
import json
from pathlib import Path
import sys
import time

import numpy as np
import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from marine_acoustic_msgs.msg import ProjectedSonarImage, SonarImageData

out = Path(sys.argv[1])
kind = sys.argv[2]
rclpy.init()
node = rclpy.create_node('oculus_release_measurement')
nmsg = 0
done = False
def receive(msg):
    global nmsg, done
    stamp = msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec
    i = nmsg
    nmsg += 1
    if kind == 'diagnostic':
        if not (out/'input.txt').exists():
            return
        params=dict(l.split() for l in (out/'input.txt').read_text().splitlines())
        if stamp != int(params['stamp_ns']):
            return
    if kind == 'stock' and i >= 8:
        return
    assert msg.image.dtype == SonarImageData.DTYPE_FLOAT32
    beams=msg.image.beam_count
    data=np.frombuffer(bytes(msg.image.data),dtype='>f4' if msg.image.is_bigendian else '<f4').reshape(len(msg.ranges),beams).T
    assert data.shape[0] in (256, 512) and np.isfinite(data).any()
    filename = 'published-db' if kind=='diagnostic' else f'published-{i:02d}'
    np.save(out/(filename+'.npy'),data.astype('<f4'), allow_pickle=False)
    if not (out/'axes.json').exists():
        (out/'axes.json').write_text(json.dumps({'frame_id':msg.header.frame_id,'ranges_m':list(msg.ranges),'beam_directions_xyz':[[v.x,v.y,v.z] for v in msg.beam_directions],'shape':data.shape,'layout':'beam,range','intensity_unit':'20 log10 modulus of simulated complex pressure'},indent=1)+'\n')
    with (out/'messages.jsonl').open('a') as stream:
        stream.write(json.dumps(dict(stamp_ns=stamp,arrival=i,filename=filename+'.npy'))+'\n')
    done = kind == 'diagnostic' or i==7

node.create_subscription(ProjectedSonarImage,'/sensor/multibeam_sonar/sonar_image_raw', receive,QoSProfile(depth=16,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.VOLATILE))
(out/'subscriber.ready').touch()
deadline=time.monotonic()+105
while not done and time.monotonic()<deadline:
    rclpy.spin_once(node,timeout_sec=.3)
node.destroy_node();rclpy.shutdown()
print(f'{nmsg} raw messages received, success={done}')
sys.exit(0 if done else 1)
