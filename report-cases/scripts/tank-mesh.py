"""Regenerate the triangulated circular tank used by the endpoint-pivot worlds."""
from pathlib import Path
from math import cos, sin, pi
import struct

root = Path(__file__).resolve().parents[1]
asset = root / 'assets' / 'oculus_case2_assets'
asset.mkdir(parents=True, exist_ok=True)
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

