"""Identify return surfaces by removing just the rod from a second Gazebo capture."""
from pathlib import Path
import math,json,sys
import xml.etree.ElementTree as ET
import numpy as np

scene, reference, sdf, destination=map(Path,sys.argv[1:])
def fields(path):
    return dict(row.split() for row in (path/'input.txt').read_text().splitlines())
one, two = fields(scene),fields(reference)
assert {k:v for k,v in one.items() if k!='stamp_ns'} == {k:v for k,v in two.items() if k!='stamp_ns'}
shape=int(one['rays']),int(one['columns'])
full=np.fromfile(scene/'depth.bin','<f4').reshape(shape)
wall=np.fromfile(reference/'depth.bin','<f4').reshape(shape)
assert np.isfinite(full).all() and np.isfinite(wall).all()
# All rays are above the tank floor and below the open surface up to their hit.
doc=ET.parse(sdf).getroot().find('world')
sensor=np.array(list(map(float,doc.find("model[@name='oculus']/pose").text.split())))[:3]
rod=np.array(list(map(float,doc.find("model[@name='aluminum_6061_rod']/pose").text.split())))[:3]
radius=float(doc.find("model[@name='aluminum_6061_rod']//cylinder/radius").text)
length=float(doc.find("model[@name='aluminum_6061_rod']//cylinder/length").text)
rod_center_distance=float(np.linalg.norm(sensor-rod))
bound=math.hypot(radius,length/2)
height_excursion=float(wall.max())*math.sin(float(one['v_fov'])/2)
assert sensor[2]-height_excursion>0 and sensor[2]+height_excursion<1.2192
# An exact scene-with/without difference is independently classified by a sphere
# enclosing the finite rod. Retain the far-zone wall rays without threshold fitting.
changed=(full!=wall)
sphere=(np.abs(full-rod_center_distance)<=bound+.002)
assert np.any(changed) and np.any(~changed)
np.testing.assert_array_equal(changed,sphere)
assert np.min(wall[changed]-full[changed])>.35
np.testing.assert_array_equal(full[~changed],wall[~changed])
m=np.where(changed,1,2).astype('uint8')
m.tofile(scene/'material-id.u8')
info={'axes':['elevation','azimuth'],'shape':shape,'type':'uint8','ids':{'0':'no return','1':'aluminum rod','2':'tank wall'},'rod_pixels':int(changed.sum()),'tank_pixels':int((~changed).sum()),
 'unchanged_wall_depths_identical':True,'same_mask_from_independent_rod_bounding_sphere':True,'geometric_rod_center_to_sensor_m':rod_center_distance,
 'geometric_rod_bounding_radius_m':bound,'max_axisymmetric_rod_tolerance_m':.002,
 'rod_depth_min_max_m':[float(full[changed].min()),float(full[changed].max())], 'tank_depth_min_max_m':[float(full[~changed].min()),float(full[~changed].max())],
 'wall_only_min_clearance_behind_rod_m':float((wall[changed]-full[changed]).min()),'ray_hit_height_bound_m':[sensor[2]-height_excursion,sensor[2]+height_excursion]}
destination.write_text(json.dumps(info,indent=2)+'\n')
print(info['rod_pixels'],info['tank_pixels'])
