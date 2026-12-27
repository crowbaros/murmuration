"""Compare two completed screen visits offline, in the order supplied."""

import argparse
import csv
import json
import math
from pathlib import Path
from types import SimpleNamespace

from builds import sha
from discharge import battery_row
from inlet_report import panels, process_usage
from screen_visit import (
    DISPLAYS,
    GPUS,
    LENGTHS,
    POWER,
    PROFILES,
    direction,
    verify_window,
)


class Mismatch(ValueError):
    """A comparison the operator can correct, without naming local files."""


def read_visit(root, pair):
    folder = root / "readings" if (root / "readings").is_dir() else root
    meta = json.loads((folder / "visit.json").read_text())
    if (meta["binary"], meta["pack"]) != pair:
        raise Mismatch("Both visits must use this player and pack.")
    labels = meta["declared"]
    flight = meta["flight"]
    choices = {
        "display": DISPLAYS,
        "gpu": GPUS,
        "power": POWER,
        "profile": PROFILES,
        "length": LENGTHS,
    }
    if any(labels[key] not in allowed for key, allowed in choices.items()):
        raise Mismatch("Unknown screen visit settings.")
    args = SimpleNamespace(
        profile=labels["profile"],
        length=labels["length"],
        locked="--locked" in flight,
        natural="--natural" in flight,
    )
    if (
        flight != direction(args)
        or (meta["warmup"], meta["seconds"]) != LENGTHS[args.length]
        or meta["captures_s"] != {}
        or meta["has_sensors"] is not False
        or ("discharge" in meta) != (labels["power"] == "battery")
    ):
        raise Mismatch("The launch and the recorded settings disagree.")
    modes = meta["modes"]
    if not 1 <= len(modes) <= 8:
        raise Mismatch("Missing or unexpected screens.")
    for mode, targets in zip(modes, meta["targets_ms"], strict=True):
        screen = mode["current_mode"]
        if (
            not all(
                type(screen[key]) is int and screen[key] > 0
                for key in ("width", "height", "refresh")
            )
            or not targets
            or not all(math.isfinite(v) and v > 0 for v in (mode["scale"], *targets))
        ):
            raise Mismatch("Invalid screen mode or cadence.")
    settings = {
        "Profile": args.profile.capitalize(),
        "Power": labels["power"],
        "Camera": "fixed" if args.locked else "moving",
        "Spectacles": "off" if args.natural else "scheduled",
    }
    return folder, meta, settings


def measure(folder, meta):
    # Recompute from submissions, presentation feedback and numerical samples.
    # The two visits normally have the same folder name. No files need moving.
    gaps, hitches = [], []
    screens = list(panels(folder, meta, hitches, [], gaps))
    for row in screens:
        verify_window(row, meta["seconds"])
        budget = 1000 / min(row["hz"], row["cap"])
        row["allowance_ms"] = 1.25 * budget
        row["excess_ms"] = math.fsum(
            hitch["interval_ms"] - 2 * budget
            for hitch in hitches
            if hitch["panel"] == row["panel"]
        )
    try:
        costs = process_usage(folder / "process.csv", meta["warmup"], meta["seconds"])
    except (OSError, KeyError, ValueError, TypeError, csv.Error):
        costs = {}
    battery = {}
    if "discharge" in meta and "unavailable" not in meta["discharge"]:
        battery = battery_row("", meta)
    return screens, gaps, costs, battery


def compare(player, pack, first, second):
    pair = sha(player), sha(pack)
    a, left, original = read_visit(first, pair)
    b, right, other = read_visit(second, pair)
    if (a / "windows.csv").samefile(b / "windows.csv"):
        raise Mismatch("Choose two separate visits.")
    setup = left["declared"]
    if (
        any(setup[k] != right["declared"][k] for k in ("display", "gpu", "length"))
        or left["modes"] != right["modes"]
    ):
        raise Mismatch("Match the display type, GPU class, modes and duration.")
    changes = [key for key in original if original[key] != other[key]]
    if len(changes) > 1:
        raise Mismatch("Change only one setting at a time or compare two repeats.")

    screens, gaps, costs, batteries = zip(
        measure(a, left), measure(b, right), strict=True
    )
    title = changes[0] if changes else "Repeat"
    lines = [
        (
            f"{title} · {setup['display']} · {setup['gpu']} GPU · "
            f"{left['seconds']} s after {left['warmup']} s warmup"
        ),
    ]

    def line(label, x, y):
        lines.append(f"{label:<30} {x:>16} {y:>16}")

    def numbers(data, fields):
        for label, key, digits in fields:
            line(
                label,
                *(f"{r[key]:.{digits}f}" if key in r else "unavailable" for r in data),
            )

    line("", "First", "Second")
    for key in original:
        line(key, original[key], other[key])
    numbers(
        [s[0] for s in screens],
        [("Steering birds", "steering", 0), ("Cap (fps)", "cap", 0)],
    )
    for i, rows in enumerate(zip(*screens, strict=True), 1):
        s = rows[0]
        lines.append(
            f"\nScreen {i} · {s['width']} × {s['height']} · "
            f"{s['hz']:g} Hz · scale {s['scale']:g}"
        )
        numbers(
            rows,
            [
                ("Presented (fps)", "fps", 3),
                ("Allowance (ms)", "allowance_ms", 2),
                ("Within allowance (%)", "within_125_pct", 4),
                ("Outside allowance", "over_125", 0),
                ("Median (ms)", "median_ms", 2),
                ("p95 (ms)", "p95_ms", 2),
                ("p99 (ms)", "p99_ms", 2),
                ("Longest (ms)", "maximum_ms", 2),
                ("Hitches", "hitches", 0),
                ("Beyond 2× (ms)", "excess_ms", 2),
                ("Discarded", "discarded", 0),
                ("Medium detail frames", "medium", 0),
                ("Low detail frames", "low", 0),
                ("Longest target (ms)", "target_max_ms", 2),
            ],
        )
    lines.append("\nWhole visit")
    if gaps[0]:
        numbers(
            [g[0] for g in gaps],
            [
                ("Same picture time (%)", "same_pct", 3),
                ("World time gap p99 (ms)", "p99_ms", 2),
            ],
        )
    numbers(
        costs,
        [("CPU (mean cores)", "average_cores", 4), ("Peak RSS (MiB)", "peak_mib", 2)],
    )
    methods = {r["methods"] for r in batteries if r}
    if len(methods) > 1:
        lines.append("Battery estimates omitted because sensor methods differ.")
    elif methods:
        lines.append(f"\nSystem battery · {methods.pop()}")
        numbers(
            batteries,
            [
                ("Desktop (W)", "baseline_w", 4),
                ("In flight (W)", "flight_w", 4),
                ("Above desktop (W)", "extra_w", 4),
                ("Flight energy (Wh)", "flight_wh", 5),
                ("Extra energy (Wh)", "extra_wh", 5),
            ],
        )
    else:
        lines.append("System battery readings unavailable.")
    lines.append("\nAllowance is 1.25× the requested interval. Hitches exceed 2×.")
    lines.append("Beyond 2× sums only the part of each hitch past that threshold.")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("player", "pack", "first", "second"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        print(compare(args.player, args.pack, args.first, args.second))
    except Mismatch as problem:
        raise SystemExit(str(problem)) from None
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        IndexError,
        OverflowError,
        csv.Error,
    ):
        raise SystemExit(
            "Check the visit folders for incomplete or inconsistent readings."
        ) from None
