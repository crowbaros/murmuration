"""Keep successive equal target reports together. Never infer unsampled frames."""

import argparse
import math
import re
from itertools import groupby
from pathlib import Path

from inlet_report import describe, table
from report import rows

REPORT = re.compile(
    r"^panel=(\d+) frame=(\d+) time=([\d.]+) .*?target_ms=([\d.]+) ",
    re.MULTILINE,
)


def targets(folder):
    meta = describe(folder)
    samples = {}
    log = (folder / "runtime.log").read_text()
    for panel, frame, at, period in REPORT.findall(log):
        key = int(panel), int(frame)
        if key in samples:
            raise ValueError("Duplicate target report")
        samples[key] = float(at), float(period)

    panels = [[] for _ in meta["modes"]]
    for row in rows(folder / "windows.csv"):
        frame = int(row["frame"])
        if frame != 1 and frame % 60:
            continue
        panel = int(row["panel"])
        at, target = samples.pop((panel, frame))
        if abs(at - float(row["world_s"])) > 0.0000051 or not math.isfinite(target):
            raise ValueError("Target report does not match a submitted picture")
        panels[panel].append((row, target))
    if samples:
        raise ValueError("Unmatched target reports")

    start = max(float(p[0][0]["elapsed_ms"]) for p in panels) + meta["warmup"] * 1000
    end = start + meta["seconds"] * 1000

    def group(sample):
        row, target = sample
        stamp = float(row["elapsed_ms"])
        phase = "warmup" if stamp < start else "measured" if stamp < end else "after"
        return phase, target

    for panel, data in enumerate(panels):
        if sorted({t for _, t in data}) != meta["targets_ms"][panel]:
            raise ValueError("Different targets in the visit summary")
        for (phase, target), run in groupby(data, key=group):
            frames = [row for row, _ in run]
            yield {
                "visit": folder.name,
                "panel": panel,
                "phase": phase,
                "target_ms": target,
                "reports": len(frames),
                "first_frame": frames[0]["frame"],
                "last_frame": frames[-1]["frame"],
                "first_world_s": frames[0]["world_s"],
                "last_world_s": frames[-1]["world_s"],
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("visits", type=Path, nargs="+")
    args = parser.parse_args()
    visits = sorted(args.visits, key=lambda v: v.name)
    table(args.output, [row for path in visits for row in targets(path)])
