"""Generate the two static, nominal Oculus tank reconstructions with no mesh downloads."""
from pathlib import Path
from math import cos, sin, pi, radians
import struct
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
asset = root / 'assets' / 'oculus_case2_assets'
asset.mkdir(parents=True, exist_ok=True)
(root/'worlds').mkdir(exist_ok=True)
r = 92 * .0254 / 2
height = 48 * .0254
# Dedicated solid geometry with inward-facing triangles so the sonar sees the inside wall.
triangles = []
for k in range(360):
    c, s = cos(2*pi*k/360), sin(2*pi*k/360)
    c2, s2 = cos(2*pi*(k+1)/360), sin(2*pi*(k+1)/360)
    a,b = (r*c,r*s,0.), (r*c2,r*s2,0.)
    at,bt = (*a[:2],height),(*b[:2],height)
    normal = (-cos(2*pi*(k+.5)/360),-sin(2*pi*(k+.5)/360),0.)
    triangles.extend([(normal,a,at,bt),(normal,a,bt,b),((0.,0.,1.),(0.,0.,0.),a,b)])
with (asset/'tank.stl').open('wb') as f:
    f.write(b'Oculus nominal 92-inch tank, 48-inch water depth'.ljust(80,b' '))
    f.write(struct.pack('<I',len(triangles)))
    for n,a,b,c in triangles:
        f.write(struct.pack('<12fH',*n,*a,*b,*c,0))

def solid(name,pose,geometry):
    return f'<model name="{name}"><static>true</static><pose>{pose}</pose><link name="body"><visual name="visual"><geometry>{geometry}</geometry></visual><collision name="collision"><geometry>{geometry}</geometry></collision></link></model>'

for name,freq,angle,hfov,vfov in [('hf-0deg',2100000,0,60,12),('lf-15deg',1200000,15,130,20)]:
    tank = solid('circular_tank','0 0 0 0 0 0','<mesh><uri>model://oculus_case2_assets/tank.stl</uri></mesh>')
    rod = solid('aluminum_6061_rod',f'0 0 0.6 {pi/2} 0 {radians(angle)}',
                '<cylinder><radius>0.0508</radius><length>0.1778</length></cylinder>')
    doc=f'''<?xml version="1.0"?>
<sdf version="1.10" xmlns:gz="http://gazebosim.org">
<world name="oculus_tank"><gravity>0 0 0</gravity>
<physics name="fixed" type="ignored"><max_step_size>0.001</max_step_size><real_time_factor>1</real_time_factor></physics>
<plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
<plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
<plugin filename="multibeam_sonar_system" name="custom::MultibeamSonarSystem"/>
{tank}
{rod}
<model name="oculus"><static>true</static><pose>-0.50 0 0.6 0 0 0</pose><link name="sonar_link">
<sensor name="multibeam_sonar" type="custom" gz:type="multibeam_sonar">
<always_on>true</always_on><update_rate>5</update_rate><topic>/sensor/multibeam_sonar</topic><visualize>false</visualize>
<gz:multibeam_sonar>
<ray degrees="false"><scan><horizontal><beams>512</beams><min_angle>{-radians(hfov/2)}</min_angle><max_angle>{radians(hfov/2)}</max_angle></horizontal>
<vertical><rays>102</rays><min_angle>{-radians(vfov/2)}</min_angle><max_angle>{radians(vfov/2)}</max_angle></vertical></scan><range><min>0.1</min><max>2.0</max></range></ray>
<spec><verticalFOV>{vfov}</verticalFOV><sonarFreq>{freq}</sonarFreq><bandwidth>265500</bandwidth><soundSpeed>1500</soundSpeed><sourceLevel>170</sourceLevel><maxDistance>2.0</maxDistance><raySkips>1</raySkips><sensorGain>1</sensorGain><randomizeSpeckleNoise>true</randomizeSpeckleNoise><writeLog>false</writeLog><debugFlag>false</debugFlag>
<sonarImageRawTopicName>sonar_image_raw</sonarImageRawTopicName><sonarImageTopicName>sonar_image</sonarImageTopicName><pointCloudTopicName>geometry/points</pointCloudTopicName><frameName>oculus/sonar</frameName></spec>
</gz:multibeam_sonar><frame_id>oculus/sonar</frame_id></sensor></link></model>
<model name="render_trigger"><static>true</static><pose>0 0 3 0 -1.57079633 0</pose><link name="link"><sensor name="camera" type="camera"><always_on>true</always_on><update_rate>5</update_rate><topic>/oculus_diag_visibility</topic><camera><horizontal_fov>1</horizontal_fov><image><width>32</width><height>32</height><format>R8G8B8</format></image><clip><near>0.1</near><far>2</far></clip></camera></sensor></link></model>
</world></sdf>'''
    ET.register_namespace("gz","http://gazebosim.org")
    tree=ET.ElementTree(ET.fromstring(doc));ET.indent(tree,space="  ")
    tree.write(root/'worlds'/f'{name}.sdf',encoding="utf-8",xml_declaration=True)
