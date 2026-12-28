"""Rebuild the eight sustained visits in run order using only the numerical logs."""

import argparse
import csv
import json
import sys
from itertools import pairwise
from pathlib import Path

from report import cadence
from screen_compare import measure, read_visit
from screen_report import at_target
from windows import measured_panels, presented_frames

EDITION = (
    Path(__file__).resolve().parents[2] / "native/evidence/pair/2026-12-28-guide.json"
)
ORDER = ["right1", "left1", "left2", "right2", "right3", "left3", "left4", "right4"]


def conditions(root, name, pair):
    folder, meta, settings = read_visit(root / name, pair)
    rates = (60, 120) if name.startswith("right") else (120, 60)
    seconds = 1200 if name.endswith("4") else 300
    if (
        settings
        != {
            "Profile": "Balanced",
            "Power": "unknown",
            "Camera": "fixed",
            "Spectacles": "off",
        }
        or meta["declared"]["display"] != "virtual"
        or meta["declared"]["gpu"] != "discrete"
        or meta["seconds"] != seconds
        or meta["modes"]
        != [
            {
                "current_mode": {"width": 1920, "height": 1080, "refresh": hz * 1000},
                "scale": 1,
            }
            for hz in rates
        ]
    ):
        raise ValueError(f"Different conditions for {name}")

    return folder, meta


def result(root, name, pair):
    folder, meta = conditions(root, name, pair)
    screens, [gap], _, _ = measure(folder, meta, gap_ms=8)
    left, right = screens
    return {
        "visit": name,
        "seconds": meta["seconds"],
        "left_hz": int(left["hz"]),
        "right_hz": int(right["hz"]),
        "both_at_target": int(all(map(at_target, screens))),
        "left_within_pct": left["within_125_pct"],
        "right_within_pct": right["within_125_pct"],
        "intervals": sum(s["presented"] - 1 for s in screens),
        "late": sum(s["over_125"] for s in screens),
        "hitches": sum(s["hitches"] for s in screens),
        "longest_interval_ms": max(s["maximum_ms"] for s in screens),
        "same_pct": round(gap["same_pct"], 4),
        "mean_gap_ms": round(gap["mean_ms"], 5),
        "p99_gap_ms": round(gap["p99_ms"], 5),
        "max_gap_ms": round(gap["maximum_ms"], 5),
        "over_8_ms_pct": round(gap["gaps"]["apart_pct"], 4),
        "longest_hold_ms": round(gap["gaps"]["longest_ms"], 5),
        "unchanged_ms": round(gap["gaps"]["longest_picture_ms"], 5),
    }


def minutes(root, name, pair):
    """Count each interval once, in the minute of the later submission."""
    folder, meta = conditions(root, name, pair)
    windows, _, feedback = measured_panels(
        folder / "windows.csv",
        meta["modes"],
        meta["warmup"],
        meta["seconds"],
        folder / "feedback.csv",
    )
    cap = int(meta["flight"][meta["flight"].index("--fps") + 1])
    for side, window in zip(("left", "right"), windows, strict=True):
        start = float(window[0]["elapsed_ms"])
        buckets = [[] for _ in range(meta["seconds"] // 60)]
        for first, second in pairwise(presented_frames(window, feedback)):
            row, end, _, _ = second
            index = int((float(row["elapsed_ms"]) - start) // 60_000)
            buckets[index].append((int(row["frame"]), (end - first[1]) / 1e6))
        for minute, times in enumerate(buckets, 1):
            timing = cadence(times, cap)
            yield {
                "visit": name,
                "screen": side,
                "minute": minute,
                "intervals": timing["intervals"],
                "late": timing["over_125"],
                "hitches": len(timing["hitches"]),
                "longest_interval_ms": round(max(v for _, v in times), 5),
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Unpacked readings")
    parser.add_argument(
        "--minutes", action="store_true", help="Pacing within the two long visits"
    )
    args = parser.parse_args()
    pins = json.loads(EDITION.read_bytes())
    pair = pins["fjord"], pins["Fjord.pack"]
    if args.minutes:
        rows = [row for name in ORDER[-2:] for row in minutes(args.root, name, pair)]
    else:
        rows = [result(args.root, name, pair) for name in ORDER]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
