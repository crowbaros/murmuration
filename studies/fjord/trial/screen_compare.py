"""Compare two completed screen visits offline, in the order supplied."""

import argparse
import csv
import json
import math
import subprocess
from itertools import pairwise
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
from separation import InvalidPair

PRESSURE = (
    ("CPU wait (%)", "cpu_some_pct", 4),
    ("Memory wait (%)", "memory_some_pct", 4),
    ("I/O wait (%)", "io_some_pct", 4),
)


class Mismatch(ValueError):
    """A comparison the operator can correct, without naming local files."""


def gap_option(parser):
    def threshold(text):
        value = float(text)
        if not math.isfinite(value) or value < 0:
            raise argparse.ArgumentTypeError("choose a finite, nonnegative gap in ms")
        return value

    parser.add_argument(
        "--gap-ms",
        type=threshold,
        help="measure how long screen times differ by more than this many ms",
    )

    parser.add_argument(
        "--between",
        type=int,
        nargs=2,
        metavar=("A", "B"),
        help="measure the gap between two numbered screens in a visit",
    )


def gap_table(gaps):
    """Share the same numbers between a series of visits and a comparison."""
    holds = [row["gaps"] for row in gaps]
    threshold = str(holds[0]["threshold_ms"]).removesuffix(".0")
    title = f"World gap above {threshold} ms"
    note = (
        "Start times count from the first common presentation. Ties use the first hold.\n"
        "Unchanged is the longest time above the threshold without a new picture."
    )
    rows = [
        [
            f"{h['apart_pct']:.3f}",
            str(h["holds"]),
            str(h["over_16ms"]),
            f"{h['longest_ms']:.3f}",
            "—" if h["longest_start_s"] is None else f"{h['longest_start_s']:.6f}",
            f"{h['longest_picture_ms']:.3f}",
        ]
        for h in holds
    ]
    return title, note, rows


class Columns:
    def __init__(self, title):
        self.lines = [title]
        self.line("", "First", "Second")

    def line(self, label, x, y):
        self.lines.append(f"{label:<30} {x:>16} {y:>16}")

    def numbers(self, data, fields):
        for label, key, digits in fields:
            self.line(
                label,
                *(f"{r[key]:.{digits}f}" if key in r else "unavailable" for r in data),
            )

    def holds(self, gaps):
        title, note, rows = gap_table(gaps)
        self.lines.extend(["\n" + title, note])
        labels = (
            "Time apart (%)",
            "Holds",
            "Holds over 16 ms",
            "Longest hold (ms)",
            "Starts at (s)",
            "Unchanged (ms)",
        )
        for label, values in zip(labels, zip(*rows, strict=True), strict=True):
            self.line(label, *values)


def read_visit(root, pair):
    folder = root / "readings" if (root / "readings").is_dir() else root
    meta = json.loads((folder / "visit.json").read_text())
    if (meta["binary"], meta["pack"]) != pair:
        raise Mismatch("Each visit must use this player and pack.")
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


def delays(track, budget, hitches):
    """How long the pictures waited and how far the world moved in a hitch."""
    allowance = 1.25 * budget
    late = []
    missed = []
    for index, ((start, _), (end, _)) in enumerate(pairwise(track), 1):
        duration = (end - start) / 1e6
        if duration > allowance:
            late.append(duration - allowance)
        if duration > 2 * budget:
            missed.append((index, duration))
    for hit, (i, duration) in zip(hitches, missed, strict=True):
        if hit["interval_ms"] != duration or float(hit["world_s"]) != track[i][1]:
            raise ValueError("Hitch and presented picture disagree")
        hit["step_ms"] = (track[i][1] - track[i - 1][1]) * 1000
        hit["next_ms"] = (
            (track[i + 1][1] - track[i][1]) * 1000 if i + 1 < len(track) else None
        )
    return {
        "allowance_ms": allowance,
        "over_125_ms": math.fsum(late),
        "excess_ms": math.fsum(dt - 2 * budget for _, dt in missed),
    }


def measure(folder, meta, *, hitches=None, gap_ms=None, timelines=None, between=None):
    # Recompute from submissions, presentation feedback and numerical samples.
    gaps, movements, tracks, log = [], [], [], []
    if gap_ms is not None and len(meta["modes"]) < 2:
        raise Mismatch("Choose at least two screens to measure a world gap.")
    try:
        screens = list(
            panels(
                folder,
                meta,
                log,
                movements,
                gaps,
                gap_ms=gap_ms,
                timelines=tracks,
                between=between,
            )
        )
    except InvalidPair as error:
        raise Mismatch(str(error)) from None
    for row, motion, track in zip(screens, movements, tracks, strict=True):
        verify_window(row, meta["seconds"])
        for key in ("world_s_per_s", "uneven_steps", "error_p99_ms"):
            row[key] = motion[key]
        budget = 1000 / min(row["hz"], row["cap"])
        hits = (hit for hit in log if hit["panel"] == row["panel"])
        row.update(delays(track, budget, hits))
    if timelines is not None:
        timelines.extend(tracks)
    if hitches is not None:
        hitches.extend(log)
    try:
        costs = process_usage(folder / "process.csv", meta["warmup"], meta["seconds"])
    except (OSError, KeyError, ValueError, TypeError, csv.Error):
        costs = {}
    battery = {}
    if "discharge" in meta and "unavailable" not in meta["discharge"]:
        battery = battery_row("", meta)
    return screens, gaps, costs, battery


def compare(player, pack, first, second, *, gap_ms=None, between=None):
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
        measure(a, left, gap_ms=gap_ms, between=between),
        measure(b, right, gap_ms=gap_ms, between=between),
        strict=True,
    )
    title = changes[0] if changes else "Repeat"
    table = Columns(
        f"{title} · {setup['display']} · {setup['gpu']} GPU · "
        f"{left['seconds']} s after {left['warmup']} s warmup"
    )
    for key in original:
        table.line(key, original[key], other[key])
    table.numbers(
        [s[0] for s in screens],
        [("Steering birds", "steering", 0), ("Cap (fps)", "cap", 0)],
    )
    for i, rows in enumerate(zip(*screens, strict=True), 1):
        s = rows[0]
        table.lines.append(
            f"\nScreen {i} · {s['width']} × {s['height']} · "
            f"{s['hz']:g} Hz · scale {s['scale']:g}"
        )
        table.numbers(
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
                ("Beyond 1.25× (ms)", "over_125_ms", 2),
                ("Beyond 2× (ms)", "excess_ms", 2),
                ("Discarded", "discarded", 0),
                ("Medium detail frames", "medium", 0),
                ("Low detail frames", "low", 0),
                ("Longest target (ms)", "target_max_ms", 2),
                ("World s per second", "world_s_per_s", 5),
                ("Uneven steps", "uneven_steps", 0),
                ("World step error p99 (ms)", "error_p99_ms", 3),
            ],
        )
    table.lines.append("\nWhole visit")
    if gaps[0]:
        if between is not None:
            a, b = between
            table.lines.append(f"\nWorld gap between screens {a} and {b}")
            table.numbers(
                [g[0] for g in gaps],
                [
                    ("Common time (s)", "duration_s", 3),
                    (f"Screen {a} ahead (%)", "first_ahead_pct", 3),
                    (f"Screen {b} ahead (%)", "second_ahead_pct", 3),
                ],
            )
        table.numbers(
            [g[0] for g in gaps],
            [
                ("Same picture time (%)", "same_pct", 3),
                ("Mean world gap (ms)", "mean_ms", 3),
                ("World time gap p99 (ms)", "p99_ms", 3),
                ("Largest world gap (ms)", "maximum_ms", 3),
            ],
        )
        if gap_ms is not None:
            table.holds([g[0] for g in gaps])
        if gap_ms is not None or between is not None:
            table.lines.append("\nPlayer")
    table.numbers(
        costs,
        [("CPU (mean cores)", "average_cores", 4), ("Peak RSS (MiB)", "peak_mib", 2)],
    )
    if any("cpu_some_pct" in r for r in costs):
        table.lines.append("\nSystem pressure · at least one task waiting")
        table.numbers(costs, PRESSURE)
    methods = {r["methods"] for r in batteries if r}
    if len(methods) > 1:
        table.lines.append("Battery estimates omitted because sensor methods differ.")
    elif methods:
        table.lines.append(f"\nSystem battery · {methods.pop()}")
        table.numbers(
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
        table.lines.append("System battery readings unavailable.")
    table.lines.append(
        "\nAllowance is 1.25× the requested interval. Hitches exceed 2×."
    )
    table.lines.append("Beyond sums only the time past each threshold.")
    table.lines.append("Uneven steps advance less than 0.5 or more than 1.5 frames.")
    table.lines.append("Step error compares world and presentation intervals.")
    return "\n".join(table.lines)


def read_crossing(folder, pair):
    from return_crossing import CAP, SECONDS, WARMUP, checked_modes
    from windows import review

    trial = json.loads((folder / "summary.json").read_bytes())
    if (trial["binary"], trial["pack"]) != pair:
        raise Mismatch("Both crossings must use this player and pack.")
    modes = checked_modes(trial)
    if len(modes) != 2:
        raise Mismatch("Choose two visits with a pair of screens.")
    if "current" in trial:
        if trial["current"] not in ("physical", "virtual") or "extra" in trial:
            raise Mismatch("Unexpected desktop or playback settings.")
    elif trial["extra"] != ["--adaptive"]:
        raise Mismatch("Use the adaptive crossing flight.")
    # Read the raw presentation timestamps again. JSON turns the integer
    # feedback flags into string keys in the original report.
    panels = review(
        folder / "windows.csv", modes, CAP, WARMUP, SECONDS, folder / "feedback.csv"
    )
    if json.loads(json.dumps(panels, allow_nan=False)) != trial["panels"]:
        raise Mismatch("The crossing summary and presentation logs disagree.")
    return trial


def compare_crossings(player, pack, first, second, *, gap_ms=None):
    from return_crossing import BIRD, CAP, SECONDS, WARMUP, analyse

    player, pack = player.resolve(), pack.resolve()
    pair = sha(player), sha(pack)
    if any(
        (first / name).samefile(second / name)
        for name in ("windows.csv", "feedback.csv")
    ):
        raise Mismatch("Choose two separate crossings.")
    trials = [read_crossing(folder, pair) for folder in (first, second)]
    display = trials[0].get("current")
    if trials[1].get("current") != display:
        raise Mismatch("Use the same kind of desktop for both crossings.")
    # Only the supplied player can run. Ignore any earlier crossing.json
    # and reconstruct the centre directly from the two measured flights.
    results = [
        analyse(
            SimpleNamespace(binary=player, pack=pack, output=folder),
            trial,
            gap_ms=gap_ms,
        )
        for folder, trial in zip((first, second), trials, strict=True)
    ]
    if pair != (sha(player), sha(pack)):
        raise Mismatch("The player or pack changed during replay.")
    table = Columns(
        f"Bird {BIRD} · {display or 'private virtual'} · {CAP} fps cap · "
        f"{SECONDS} s after {WARMUP} s warmup"
    )
    table.numbers(
        [r["separation"] for r in results],
        [
            ("Same picture time (%)", "same_pct", 3),
            ("Mean world gap (ms)", "mean_ms", 3),
            ("World gap p99 (ms)", "p99_ms", 3),
            ("Largest world gap (ms)", "maximum_ms", 3),
        ],
    )
    if gap_ms is not None:
        table.holds([r["separation"] for r in results])
    for i, side in enumerate(("Left", "Right")):
        table.lines.append(f"\n{side} panel")
        readings = []
        for trial, result in zip(trials, results, strict=True):
            p = trial["panels"][i]["presentation"]
            readings.append(
                {
                    **p,
                    **p["interval_ms"],
                    **result["motion"][i],
                    "hz": trial["refresh"][i],
                    "allowance_ms": 1.25 * p["budget_ms"],
                    "hitches": len(p["hitches"]),
                }
            )
        table.numbers(
            readings,
            [
                ("Refresh (Hz)", "hz", 3),
                ("Presented (fps)", "average_fps", 3),
                ("Allowance (ms)", "allowance_ms", 3),
                ("Within allowance (%)", "within_125_pct", 3),
                ("Outside allowance", "over_125", 0),
                ("Median (ms)", "median", 3),
                ("p95 (ms)", "p95", 3),
                ("p99 (ms)", "p99", 3),
                ("Longest (ms)", "maximum", 3),
                ("Hitches", "hitches", 0),
                ("Discarded", "discarded", 0),
                ("World s per second", "world_s_per_s", 5),
                ("Uneven steps", "uneven_steps", 0),
            ],
        )
    for name, label in [("right", "Out to the right"), ("left", "Back to the left")]:
        table.lines.append(f"\n{label}")
        rows = [r.get("crossings", {}).get(name, {}) for r in results]
        table.line("Centre", *(r.get("centre", "unavailable") for r in rows))
        table.numbers(
            rows,
            [
                ("Split (ms)", "interval_ms", 3),
                ("Widest split (px)", "gap_px", 3),
                ("World gap there (ms)", "world_gap_ms", 3),
                ("Step across join (px)", "step_px", 3),
            ],
        )
    for title, result in zip(("First", "Second"), results, strict=True):
        if "unreplayable" in result:
            table.lines.append(
                f"\n{title} projection unavailable. {result['unreplayable']}."
            )
    table.lines.append("\nAllowance is 1.25× the frame budget. Hitches exceed 2×.")
    table.lines.append("Centres are reconstructed. Check physical scanout separately.")
    return "\n".join(table.lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("player", "pack", "first", "second"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--crossings",
        action="store_true",
        help="compare two crossings and survey bird 1026 with the supplied player",
    )
    gap_option(parser)
    args = parser.parse_args()
    try:
        source = (args.player, args.pack, args.first, args.second)
        if args.crossings:
            if args.between is not None:
                raise Mismatch("A crossing already uses exactly two screens.")
            print(compare_crossings(*source, gap_ms=args.gap_ms))
        else:
            print(compare(*source, gap_ms=args.gap_ms, between=args.between))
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
        subprocess.SubprocessError,
    ):
        raise SystemExit(
            "Check the visit folders for incomplete or inconsistent readings."
        ) from None
