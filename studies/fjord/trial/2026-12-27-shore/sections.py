"""Compare equal stretches around six scheduled moments and the rest of the visit."""

import argparse
import json
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

from inlet_report import table
from report import cadence
from windows import measured_panels, presented_frames

CENTRES = {
    "passage": 57,
    "feather": 243,
    "stillness": 457,
    "great-crow": 682,
    "last-bird": 816,
    "inversion": 1154,
}


def section(second):
    for name, at in CENTRES.items():
        if at - 15 <= second < at + 15:
            return name
    return "between"


def classify(folder):
    info = json.loads((folder / "visit.json").read_text())
    (window,), _, feedback = measured_panels(
        folder / "windows.csv",
        info["modes"],
        info["warmup"],
        info["seconds"],
        folder / "feedback.csv",
    )
    samples = defaultdict(list)
    for (_, before, *_), (row, after, *_) in pairwise(
        presented_frames(window, feedback)
    ):
        label = section(float(row["world_s"]) - 165900)
        interval = int(row["frame"]), (after - before) / 1e6
        samples[label].append(interval)
        if label != "between":
            samples["six"].append(interval)
    for name in (*CENTRES, "six", "between"):
        data = cadence(samples[name], 60)
        yield {
            "visit": folder.name,
            "section": name,
            "start_s": CENTRES[name] - 15 if name in CENTRES else "",
            "end_s": CENTRES[name] + 15 if name in CENTRES else "",
            "intervals": data["intervals"],
            **{k + "_ms": v for k, v in data["interval_ms"].items()},
            "over_125": data["over_125"],
            "within_125_pct": round(data["within_125_pct"], 4),
            "hitches": len(data["hitches"]),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    results = [
        row for name in ("scheduled", "natural") for row in classify(opts.raw / name)
    ]
    table(opts.output, results)
