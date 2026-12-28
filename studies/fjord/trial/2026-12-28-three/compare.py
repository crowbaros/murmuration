"""Rebuild the three-screen visit tables from numerical logs alone."""

import argparse
import csv
from itertools import pairwise
from pathlib import Path
from statistics import median

from inlet_report import table

from flight import PAIRS, check, settings


def visit_order():
    for n in (1, 2):
        yield f"setup-{n:02}", n, "check"
    for n in range(1, len(PAIRS) * 2 + 1):
        yield f"visit-{n:02}", n, "five"


def alternating(track, calls, row):
    """Contrast a long hold followed by a short one with the two calls to present."""
    panel = row["panel"]
    period = 1000 / min(row["hz"], row["cap"])
    lower, upper = 0.75 * period, 1.25 * period
    intervals = []
    for (a, start), (b, end) in pairwise(track):
        elapsed = calls[panel, end] - calls[panel, start]
        intervals.append(((b - a) / 1e6, elapsed))
    if (
        len(intervals) != row["presented"] - 1
        or sum(shown > upper for shown, _ in intervals) != row["over_125"]
    ):
        raise ValueError("The presentation intervals disagree")
    changes = [
        (a, b, first, second)
        for (a, first), (b, second) in pairwise(intervals)
        if a > upper and b < lower
    ]
    medians = {}
    for key, values in zip(
        ("long_ms", "short_ms", "first_call_ms", "second_call_ms"),
        zip(*changes, strict=True) if changes else ((),) * 4,
        strict=True,
    ):
        medians[key] = round(median(values), 6) if values else None
    return {
        "panel": panel + 1,
        "intervals": len(intervals),
        "short": sum(a < lower for a, _ in intervals),
        "long": row["over_125"],
        "long_then_short": len(changes),
        "both_calls_in_range": sum(
            lower <= first <= upper and lower <= second <= upper
            for _, _, first, second in changes
        ),
        **medians,
    }


def compare(readings, output):
    with Path(__file__).with_name("builds.csv").open() as f:
        players = {
            r["schedule"]: (r["player_sha256"], r["pack_sha256"])
            for r in csv.DictReader(f)
        }
    if (
        set(players) != {"reference", "grouped"}
        or len({p[1] for p in players.values()}) != 1
    ):
        raise ValueError("Expected two players using one pack")
    screens, joins, resources, hitches, alternations = [], [], [], [], []
    for name, number, length in visit_order():
        variant, camera, modes = settings(number)
        late, timelines = [], []
        _, _, panels, distances, costs = check(
            readings / name,
            players[variant],
            number,
            length,
            hitches=late,
            timelines=timelines,
        )
        if not costs:
            raise ValueError(f"Missing process readings for {name}")
        info = {"visit": name, "schedule": variant, "camera": camera}
        resources.append(dict(info, **costs))
        with (readings / name / "windows.csv").open() as f:
            calls = {
                (int(row["panel"]), float(row["world_s"])): float(row["elapsed_ms"])
                for row in csv.DictReader(f)
            }
        for track, row in zip(timelines, panels, strict=True):
            alternations.append(dict(info, **alternating(track, calls, row)))
        for r in [*panels, *late]:
            r.pop("visit")
            r["panel"] += 1
        screens.extend(dict(info, **row) for row in panels)
        hitches.extend(dict(info, **row) for row in late)
        for side, d in distances.items():
            fractions = d.pop("gaps")
            d.pop("visit", None)
            d.pop("panels", None)
            fractions.pop("longest_picture")
            joins.append(dict(info, where=side, **d, **fractions))
        for row, (_, _, hz, _) in zip(panels, modes, strict=True):
            capped = min(hz, 60)
            if variant == "grouped" and capped == 60:
                capped = 59.94
            if row["target_min_ms"] != round(1000 / capped, 5):
                raise ValueError(f"Unexpected shortest target for {name}")
        print(name, variant, camera, "verified")
    output.mkdir()
    for label, data in (
        ("panels", screens),
        ("gaps", joins),
        ("resources", resources),
        ("holds", alternations),
        ("hitches", hitches),
    ):
        table(output / f"{label}.csv", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("readings", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compare(args.readings, args.output)
