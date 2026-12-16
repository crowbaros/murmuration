import argparse
import csv
import json
import math
import sys
from itertools import pairwise
from pathlib import Path
from statistics import fmean

from report import rows
from separation import overlap, presented_tracks

STEP = 10
WIDTH_NS = STEP * 1_000_000_000


def intervals(tracks, power, seconds, rates):
    if len(tracks) != 2 or not all(tracks):
        raise ValueError("Expected two active panels")
    if len(rates) != 2 or any(not math.isfinite(rate) or rate <= 0 for rate in rates):
        raise ValueError("Expected two positive presentation rates")
    if seconds <= 0 or seconds % STEP:
        raise ValueError("Expected a duration in whole ten-second intervals")
    count = int(seconds // STEP)
    watts = [[] for _ in range(count)]
    for offset, reading in power:
        if not 0 <= offset < seconds or not math.isfinite(reading) or reading < 0:
            raise ValueError("Invalid board reading")
        watts[int(offset // STEP)].append(reading)
    if not all(watts):
        raise ValueError("Missing board readings for a ten-second interval")

    start = max(t[0][0] for t in tracks)

    def index(time):
        return max(0, min(count - 1, (time - start) // WIDTH_NS))

    common = [0] * count
    same = [0] * count
    for duration, a, b in overlap(*tracks):
        at = max(a[0], b[0])
        end = at + duration
        match = round(abs(a[1] - b[1]) * 1000, 7) == 0
        while at < end:
            i = index(at)
            limit = min(end, start + (i + 1) * WIDTH_NS) if i + 1 < count else end
            common[i] += limit - at
            if match:
                same[i] += limit - at
            at = limit
    if not all(common):
        raise ValueError("Missing common presentation time in a ten-second interval")

    gaps = [[0, 0] for _ in range(count)]
    late = [0] * count
    peak = [None] * count
    for panel, frames in enumerate(tracks):
        limit = (1000 / rates[panel]) * 1.25
        for (earlier, _), (later, _) in pairwise(frames):
            i = index(later)
            delta = (later - earlier) / 1e6
            gaps[i][panel] += 1
            late[i] += delta > limit
            if peak[i] is None or peak[i] < delta:
                peak[i] = delta
    return [
        {
            "begin_s": i * STEP,
            "end_s": (i + 1) * STEP,
            "samples": len(watts[i]),
            "mean_w": fmean(watts[i]),
            "common_ns": common[i],
            "same_ns": same[i],
            "different_pct": 100 * (common[i] - same[i]) / common[i],
            "left_intervals": gaps[i][0],
            "right_intervals": gaps[i][1],
            "outside": late[i],
            "peak_ms": peak[i],
        }
        for i in range(count)
    ]


def trace(root):
    summary = json.loads((root / "summary.json").read_bytes())
    warmup, seconds = summary["warmup"], summary["seconds"]
    pair = summary["layouts"]["pair"]
    modes = [item["mode"] for item in pair["panels"]]
    folder = root / "pair"
    tracks = presented_tracks(folder, modes, warmup, seconds)
    readings = (
        (float(row["seconds"]) - warmup, float(row["watts"]))
        for row in rows(folder / "sensors.csv")
        if warmup <= float(row["seconds"]) < warmup + seconds
    )
    rates = [min(pair["cap"], mode["current_mode"]["refresh"] / 1000) for mode in modes]
    return intervals(tracks, readings, seconds, rates)


def main():
    parser = argparse.ArgumentParser(
        description="Read a paired visit in ten-second intervals."
    )
    parser.add_argument("trial", type=Path)
    values = trace(parser.parse_args().trial)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(values[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(values)


if __name__ == "__main__":
    main()
