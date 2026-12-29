"""Measure the same six half minutes and the intervening flight at each cap."""

import argparse
import json
import math
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

from inlet import VIEWS
from inlet_report import table
from report import cadence
from windows import measured_panels, presented_frames

CENTRES = {
    name: round(VIEWS[shot])
    for name, shot in (
        ("passage", "passage"),
        ("feather", "feather"),
        ("stillness", "stillness"),
        ("great-crow", "great"),
        ("last-bird", "departure"),
        ("inversion", "inversion"),
    )
}


def section(second):
    for name, at in CENTRES.items():
        if at - 15 <= second < at + 15:
            return name
    return "between"


def summarize(samples, fps):
    data = cadence(samples, fps)
    budget = data["budget_ms"]

    def excess(limit):
        return round(math.fsum(max(0, dt - limit * budget) for _, dt in samples), 5)

    return {
        "intervals": data["intervals"],
        **{k + "_ms": v for k, v in data["interval_ms"].items()},
        "over_125": data["over_125"],
        "within_125_pct": round(data["within_125_pct"], 4),
        "over_125_ms": excess(1.25),
        "hitches": len(data["hitches"]),
        "over_200_ms": excess(2),
    }


def classify(folder):
    info = json.loads((folder / "visit.json").read_text())
    flight = info["flight"]
    cap = int(flight[flight.index("--fps") + 1])
    (mode,) = info["modes"]
    hz = mode["current_mode"]["refresh"] / 1000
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
        samples["all"].append(interval)
    for name in (*CENTRES, "six", "between", "all"):
        yield {
            "visit": folder.name,
            "section": name,
            "start_s": CENTRES[name] - 15 if name in CENTRES else "",
            "end_s": CENTRES[name] + 15 if name in CENTRES else "",
            "fps_target": min(hz, cap),
            **summarize(samples[name], min(hz, cap)),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    visits = ("balanced-scheduled", "balanced-natural", "eco-natural", "eco-scheduled")
    table(opts.output, [row for name in visits for row in classify(opts.raw / name)])
