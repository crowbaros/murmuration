"""Recompute picture separation and ten-second sections from the paired visits."""

import argparse
from pathlib import Path

from inlet_report import describe, process_usage, table
from report import rows
from separation import presented_tracks, visible_gaps
from visit_trace import intervals


def measure(folder):
    info = describe(folder)
    modes = info["modes"]
    warmup, seconds = info["warmup"], info["seconds"]
    hz = [m["current_mode"]["refresh"] / 1000 for m in modes]
    cap = int(info["flight"][info["flight"].index("--fps") + 1])
    targets = [min(h, cap) for h in hz]
    tracks = presented_tracks(folder, modes, warmup, seconds)
    gaps = visible_gaps(*tracks, threshold_ms=8)
    holds = {
        "visit": folder.name,
        "seconds": seconds,
        "above_8_ms_pct": round(gaps["apart_pct"], 6),
        "holds_above_8_ms": gaps["holds"],
        "lasting_over_16_ms": gaps["over_16ms"],
        "longest_hold_ms": round(gaps["longest_ms"], 6),
        "longest_start_s": gaps["longest_start_s"],
        "longest_unchanged_ms": round(gaps["longest_picture_ms"], 6),
    }
    power = (
        (float(row["seconds"]) - warmup, float(row["watts"]))
        for row in rows(folder / "sensors.csv")
        if warmup <= float(row["seconds"]) < warmup + seconds
    )
    process = folder / "process.csv"
    process_usage(process, warmup, seconds)
    samples = list(rows(process))[warmup:]
    sections = []
    for section in intervals(tracks, power, seconds, targets):
        start, end = samples[section["begin_s"]], samples[section["end_s"]]
        elapsed = float(end["elapsed_s"]) - float(start["elapsed_s"])
        record = {"visit": folder.name, **section}
        for kind in ("cpu", "memory", "io"):
            key = f"{kind}_some_us"
            delay = int(end[key]) - int(start[key])
            record[f"{kind}_some_pct"] = round(100 * delay / (elapsed * 1e6), 4)
        sections.append(record)
    return holds, sections


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("visits", type=Path, nargs="+")
    args = parser.parse_args()
    results = [measure(f) for f in sorted(args.visits, key=lambda f: f.name)]
    args.output.mkdir()
    table(args.output / "holds.csv", [holds for holds, _ in results])
    table(args.output / "sections.csv", [row for _, part in results for row in part])
