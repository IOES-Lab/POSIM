"""Optional private-source check. Publish only the summary produced on stdout."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.io import loadmat
from scipy.ndimage import distance_transform_edt

from digitize_paper import CASES, GATES, ROOT


def descendants(node):
    if hasattr(node, "type"):
        yield node
        for child in np.atleast_1d(node.children):
            yield from descendants(child)


def check(path, settings, samples):
    name, figure, _, axes, legend = settings
    root = loadmat(path, squeeze_me=True, struct_as_record=False,
                   variable_names=["hgS_070000"])["hgS_070000"]
    nodes = list(descendants(root))
    lines = [n.properties for n in nodes if n.type == "graph2d.lineseries"
             and n.properties.YData.size == samples]
    assert len(lines) == 1
    x, y = lines[0].XData, lines[0].YData
    fans = [n.properties for n in nodes if n.type == "specgraph.scattergroup"
            and n.properties.CData.size == 256 * samples]
    assert fans
    # Coordinates inside each range record are ordered by the 256 azimuth beams.
    range_error = max(float(abs(fan.YData.reshape(samples, 256)[:, 127] - x).max()) for fan in fans)
    level_error = max(float(abs(fan.CData.reshape(samples, 256)[:, 127] - 5 - y).max()) for fan in fans)
    assert range_error == 0 and level_error == 0
    amplitude = 10 ** ((y + 5) / 20)
    denominator_errors = [float(abs(n * amplitude - np.rint(n * amplitude)).max()) for n in [1, 2, 3, 100]]

    trace = np.genfromtxt(ROOT / f"{name}.csv", delimiter=",", names=True)
    public_x = trace["range_m"]
    master_y = np.interp(public_x, x, y)
    left, right, bottom, top, maximum = axes
    red, green, blue = np.asarray(Image.open(ROOT / f"figure{figure}.png").convert("RGB"),
                                  dtype=np.int16).transpose(2, 0, 1)
    orange = (red - green > 50) & (green - blue > 18) & (green - blue > .2 * (red - blue)) & (red > 140)
    orange[legend[1]:, legend[0]:] = False
    distance = distance_transform_edt(~orange)
    columns = np.rint(public_x * (right - left) / 2 + left).astype(int)
    rows = np.rint(bottom - master_y * (bottom - top) / maximum).astype(int)
    px = distance[rows, columns]
    public_y = trace["measured_relative_level"]
    peaks = {}
    for feature, (near, far) in GATES.items():
        mask = (x >= near) & (x <= far)
        idx = int(np.argmax(np.where(mask, y, -np.inf)))
        peaks[feature] = dict(gate_m=[near, far], range_m=float(x[idx]), relative_level=float(y[idx]))
    return dict(case=name, figure=figure, source_type="archival MATLAB figure", source_bytes=path.stat().st_size,
                source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), native_range_samples=samples,
                native_position_axis="forward coordinate of measured scatter", measurement_beams=256,
                center_beam_zero_based=127, relative_level_minus_measured_fan_color=-5,
                max_forward_coordinate_residual_m=range_error, max_fan_level_residual=level_error,
                encoded_grid_max_abs_integer_residual_by_multiplier=dict(zip([1, 2, 3, 100], denominator_errors)),
                three_times_recovered_amplitude_uint16le_sha256=hashlib.sha256(
                    np.rint(3 * amplitude).astype("<u2").tobytes()).hexdigest(),
                supported_image_columns=len(trace), columns_on_orange_ink=int(np.sum(px == 0)),
                columns_within_3_pixels_of_orange_ink=int(np.sum(px <= 3)),
                relative_level_correlation_with_median_trace=float(np.corrcoef(public_y, master_y)[0, 1]),
                rmse_to_median_trace_relative_units=float(np.mean((public_y - master_y) ** 2) ** .5),
                native_gated_peaks=peaks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hf", type=Path, required=True)
    parser.add_argument("--lf", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps([check(args.hf, CASES[0], 703), check(args.lf, CASES[1], 400)], indent=2))
