"""Recompute the AC table and check the two-output submission trace offline."""

import csv
from collections import defaultdict
from itertools import pairwise
from math import fsum, isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
METERS = {
    "integrated-package": "Integrated · package",
    "discrete-package": "Discrete · package",
    "discrete-gpu": "Discrete · GPU",
}
VISITS = {
    "static": "Static",
    "eco-scheduled": "Eco · scheduled",
    "balanced-off": "Balanced · off",
    "balanced-scheduled": "Balanced · scheduled",
    "eco-off": "Eco · off",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def readings(name):
    with (HERE / name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def energy_table():
    minutes = defaultdict(list)
    for row in readings("minutes.csv"):
        minutes[row["meter"], row["visit"]].append(row)
    require(set(minutes) == {(m, v) for m in METERS for v in VISITS}, "meter/visit set")
    for meter, label in METERS.items():
        for visit, setting in VISITS.items():
            rows = minutes[meter, visit]
            require([int(r["minute"]) for r in rows] == list(range(1, 21)), "minute sequence")
            for i, row in enumerate(rows):
                partial = meter.endswith("package") and visit == "static" and i == 0
                count = 46 if partial else 60
                require(int(row["intervals"]) == count, "interval count")
                require(abs(float(row["seconds"]) - count) < 0.01, "seconds")
                peak = float(row["peak_w"])
                require(isfinite(peak), "peak")
                require(0 < float(row["joules"]) / float(row["seconds"]) <= peak + 1e-6, "energy")
            seconds = fsum(float(r["seconds"]) for r in rows)
            joules = fsum(float(r["joules"]) for r in rows)
            watts = joules / seconds
            high = max(float(r["peak_w"]) for r in rows)
            if visit == "static":
                baseline = watts
                added = "— | —"
            else:
                extra = watts - baseline
                added = f"{extra:.2f} | {extra * seconds / 3600:.2f}"
            yield (
                f"| {label} | {setting} | {watts:.2f} | {high:.2f} | "
                f"{joules / 3600:.2f} | {added} |"
            )


def check_blanking():
    # One queue submission can serve both windows. Retain both present times.
    rows = readings("blanking.csv")
    require([int(r["submission"]) for r in rows] == list(range(1, 748)), "submission sequence")
    require(rows[105]["second_panel_ms"] and rows[221]["second_panel_ms"], "second panel")
    require(all(r["first_panel_ms"] and not r["second_panel_ms"] for r in rows[106:221]), "single panel interval")
    calls = []
    for row in rows:
        panels = (row["first_panel_ms"], row["second_panel_ms"])
        times = sorted(float(t) for t in panels if t)
        require(times and all(0 < t <= float(row["diagnostic_ms"]) for t in times), "diagnostic interval")
        calls.extend((t, int(row["submission"])) for t in times)
    require(len(calls) == 769 and calls == sorted(calls), "present calls")
    gaps = [(b - a, left, right) for (a, left), (b, right) in pairwise(calls)]
    elapsed, before, after = max(gaps)
    require((before, after) == (553, 554), "blanking gap submissions")
    require(round(elapsed, 2) == 2841.59, "blanking gap")
    for field in ("first_panel_ms", "second_panel_ms"):
        require(any(r[field] for r in rows[:before]), "pre-gap panel")
        require(any(r[field] for r in rows[after - 1 :]), "post-gap panel")


if __name__ == "__main__":
    require("\n".join(energy_table()) in (HERE / "README.md").read_text(), "README energy table")
    check_blanking()
    print("Checked three meters across five windows and 747 Wayland submissions.")
