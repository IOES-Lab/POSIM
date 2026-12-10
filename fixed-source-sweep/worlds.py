"""Bind the unchanged capture geometry and selected source levels to each trial."""
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from sweep import HERE, ROOT, CASES, DISPATCH, replay

worlds = HERE/'worlds'
rows=[]
for key in ('B','C','D','R'):
    for case in CASES:
        original = ROOT/'final/worlds'/f'{case}.sdf'
        inp = HERE/'metal'/key/case/'input'
        old = replay.read_settings(DISPATCH/case/'input')
        new = replay.read_settings(inp)
        assert old['source_level'] == new['source_level']
        xml=original.read_text()
        before=f"<sensorGain>{old['gain_v120']}</sensorGain>"
        assert xml.count(before)==1
        path=worlds/key/f'{case}.sdf'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(xml.replace(before,f"<sensorGain>{new['gain_v120']}</sensorGain>"))
        assert ET.parse(path).findtext('.//sourceLevel')==old['source_level']
        rows.append(dict(candidate=key,case=case,world=str(path.relative_to(HERE)),world_sha256=replay.digest(path),
                         frozen_input=str(inp.relative_to(HERE)),material_map_sha256=replay.digest(inp/'reflectivity.bin'),
                         material_values=np.unique(np.fromfile(inp/'reflectivity.bin','<f4')).tolist()))
replay.write_json(worlds/'index.json',rows)
