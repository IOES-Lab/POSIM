"""Derive supplemental legacy-grid worlds from raw Oculus ROS-message axes.

The POSIM range axis starts at zero. Preserve the recorded sample count and
uniform spacing; do not shift the reconstruction to the first recorded bin.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
ET.register_namespace('gz', 'http://gazebosim.org')
# First/last centers and frequency from original ROS messages decoded by the coordinator.
for name, frequency_hz, count, first_m, last_m in [
    ('hf-0deg', 2098880.5, 703, 0.00142081, 1.9962442),
    ('lf-15deg', 1196808.5, 400, 0.00249388, 1.9926077),
]:
    spacing_m = (last_m - first_m)/(count - 1)
    # Invert RangeSampleCount at an interior point of the final interval.
    # A 0.001-cell margin avoids float rounding on the ceil boundary.
    max_range_m = spacing_m * (count-1 - .001)
    grid_bandwidth_hz = 1500 / (2*spacing_m)
    tree = ET.parse(root/'worlds'/f'{name}.sdf')
    for key, value in {
        'beams': 256, 'sonarFreq': frequency_hz, 'bandwidth': grid_bandwidth_hz,
        'maxDistance': max_range_m, 'range/max': max_range_m
    }.items():
        tree.find(f'.//{key}').text = str(value)
    tree.write(root/'worlds'/f'{name}-acq.sdf',encoding='utf-8',xml_declaration=True)
