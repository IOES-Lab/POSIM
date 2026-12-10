"""Extract only the orange experimental trace of Choi (2025), Figs. 7 and 9.

Inputs are the unmodified publisher PNGs. Coordinates are in source pixels.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
# Pixel centers of the axes at range 0 and 2 m, then relative level 0 and maximum.
# The rectangle excludes the orange example stroke in the lower-right legend.
CASES = [
    ("hf-0deg", 7, "4864c9544c49e5d7e67bd2102848b0fd0524820b03c693cb4dd8e6f54bcf3681",
     (138.4, 2534.2, 670.8, 93.9, 40), (2110, 492)),
    ("lf-15deg", 9, "bf3718fd13900c7386bdf04078cf1046d7245c2933fdd6eec2e32aee698bff05",
     (196.5, 3186.7, 808.0, 122.3, 50), (2670, 602)),
]
GATES = {"rod": (0.45, 0.56), "tank_wall": (1.54, 1.68)}


def extract(name, number, expected_sha, axes, legend):
    source = ROOT / f"figure{number}.png"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == expected_sha
    image = Image.open(source).convert("RGB")
    r, g, b = np.asarray(image, dtype=np.int16).transpose(2, 0, 1)
    # The original orange is MATLAB [217,83,25]. Remove blue, black and red annotations,
    # retaining antialiased orange pixels. The grays in the inset carry no trace data.
    mask = (r - g > 50) & (g - b > 18) & (g - b > 0.2 * (r - b)) & (r > 140)
    mask[legend[1]:, legend[0]:] = False
    left, right, bottom, top, maximum = axes
    plot_top, plot_bottom = int(np.ceil(top)), int(np.floor(bottom))
    rows = []
    overlay = image.copy()
    draw = ImageDraw.Draw(overlay)
    for x in range(int(np.ceil(left)), int(np.floor(right)) + 1):
        hits = np.flatnonzero(mask[plot_top:plot_bottom + 1, x]) + plot_top
        if not hits.size:
            continue
        lower, upper = (bottom - hits.max()) * maximum / (bottom - top), (bottom - hits.min()) * maximum / (bottom - top)
        center = np.median(hits)
        level = (bottom - center) * maximum / (bottom - top)
        distance = 2 * (x - left) / (right - left)
        rows.append((distance, level, lower, upper))
        draw.ellipse((x - 1, center - 1, x + 1, center + 1), fill="#008649")
    data = np.array(rows)
    assert np.all(np.diff(data[:, 0]) > 0) and np.isfinite(data).all()
    assert np.all(data[:, 2] <= data[:, 1]) and np.all(data[:, 1] <= data[:, 3])
    assert data[0, 0] < .005 and data[-1, 0] > 1.99
    with (ROOT / f"{name}.csv").open("w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["range_m", "measured_relative_level", "stroke_low", "stroke_high"])
        w.writerows(tuple(f"{v:.7f}" for v in row) for row in data)
    overlay.thumbnail((1350, 800))
    overlay.save(ROOT / f"trace-check-{number}.png")
    peaks = []
    for label, (near, far) in GATES.items():
        region = data[(data[:, 0] >= near) & (data[:, 0] <= far)]
        crest = region[region[:, 3] == region[:, 3].max()]
        median_peak = region[np.argmax(region[:, 1])]
        peaks.append((name, label, near, far, median_peak[0], median_peak[1], crest[0, 0], crest[-1, 0], crest[0, 3]))
    report = dict(figure=number, case=name, source_sha256=expected_sha, axis_source_pixel_centers=list(axes[:4]),
                range_m_per_pixel=2 / (right - left), relative_level_per_pixel=maximum / (bottom - top),
                supported_columns=len(rows), first_range_m=data[0, 0], last_range_m=data[-1, 0],
                maximum_gap_m=float(np.diff(data[:, 0]).max()),
                median_half_stroke_height=float(np.median(data[:, 3] - data[:, 2]) / 2))
    return report, peaks


if __name__ == "__main__":
    outcomes = []
    with (ROOT / "gated-raster-peaks.csv").open("w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["case", "feature", "gate_start_m", "gate_end_m", "centerline_peak_range_m",
                    "centerline_peak_level", "highest_ink_left_m", "highest_ink_right_m", "highest_ink_level"])
        for case in CASES:
            report, peaks = extract(*case)
            outcomes.append(report)
            for name, label, *values in peaks:
                w.writerow([name, label] + [f"{v:.7f}" for v in values])
    (ROOT / "digitization.json").write_text(json.dumps(outcomes, indent=2) + "\n")
