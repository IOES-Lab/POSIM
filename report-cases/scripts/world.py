"""Generate a family of static worlds with the left endcap center as the fixed yaw pivot."""
import argparse, json, math
from pathlib import Path
import xml.etree.ElementTree as ET
p=argparse.ArgumentParser()
p.add_argument('name');p.add_argument('mode', choices=['hf','lf']);p.add_argument('angle_deg',type=float)
p.add_argument('sensor_x',type=float);p.add_argument('hf0_center_distance',type=float)
p.add_argument('--gain',type=float,default=1.);p.add_argument('--wall-only',action='store_true')
a=p.parse_args();base=Path(__file__).resolve().parents[1]
ET.register_namespace('gz','http://gazebosim.org')
t=ET.parse(base/'provenance'/f'{a.mode}-grid-template.sdf')
w=t.find('world')
sensor=w.find("model[@name='oculus']/pose")
sensor.text=f'{a.sensor_x:.10f} 0 0.6 0 0 0'
rod=w.find("model[@name='aluminum_6061_rod']")
r=float(rod.find('.//cylinder/length').text)*.5
theta=math.radians(a.angle_deg)
front_reference=a.sensor_x+a.hf0_center_distance
x=front_reference+r*math.sin(theta)
y=r*(1-math.cos(theta))
rod.find('pose').text=f'{x:.10f} {y:.10f} 0.6 {math.pi/2} 0 {theta}'
# Positive Y end is the hinge. Local +Y vector after yaw is (-sin,cos).
assert abs((x-r*math.sin(theta))-front_reference)<1e-12
assert abs((y+r*math.cos(theta))-r)<1e-12
if a.wall_only:w.remove(rod)
t.find('.//spec/sensorGain').text=format(a.gain,'.17g')
assert float(t.find('.//sourceLevel').text)==170.
t.write(base/'worlds'/f'{a.name}.sdf',encoding='utf-8',xml_declaration=True)
