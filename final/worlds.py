"""Save the final SDFs and bind each world to the exact mixed-material solver inputs."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    dest=HERE/'worlds'
    dest.mkdir(exist_ok=True)
    records=[]
    for case in ('hf-0deg','lf-15deg','lf-30deg'):
        geom=ROOT/'report-cases/worlds'/f'{case}-calibrated.sdf'
        inp=ROOT/'selected/two-mode-replays/effective_lf_source'/case/'input'
        basic=ROOT/'report-cases/inputs'/case/'diagnostic'
        settings=dict(x.split() for x in (inp/'input.txt').read_text().splitlines())
        prior=dict(x.split() for x in (basic/'input.txt').read_text().splitlines())
        assert {k for k in prior if prior[k]!=settings[k]} <= {'source_level','gain_v120'}
        for f in ('depth.bin','normal.bin','ranges.bin','elevation.bin','receiver.bin','matrix.bin','window.bin'):
            assert digest(inp/f)==digest(basic/f)
        s=ET.parse(geom)
        for tag,field in [('sourceLevel','source_level'),('sensorGain','gain_v120')]:
            node,=s.findall('.//'+tag)
            node.text=settings[field]
        out=dest/f'{case}.sdf'
        s.write(out,encoding='utf-8',xml_declaration=True)
        for tag,field in [('sourceLevel','source_level'),('sensorGain','gain_v120')]:
            assert ET.parse(out).findtext('.//'+tag)==settings[field]
        records.append(dict(case=case,sdf=str(out.relative_to(ROOT)),sdf_sha256=digest(out),
                            geometry_capture_world=str(geom.relative_to(ROOT)),
                            material_map=str((inp/'reflectivity.bin').relative_to(ROOT)),
                            material_values=[float(x) for x in np.unique(np.fromfile(inp/'reflectivity.bin','<f4'))],
                            dispatch_sha256={f.name:digest(f) for f in sorted(inp.iterdir())}))
    (dest/'index.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__': main()
