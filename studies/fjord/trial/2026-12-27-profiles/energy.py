"""Compare the two desktop settings and the two other flock / cap combinations."""

import argparse
import json
import math
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
from statistics import fmean

from inlet_report import costs, describe, table
from report import cadence, rows
from windows import measured_panels, presented_frames

SETTINGS = {
    "eco": (1024, 30),
    "balanced": (2048, 60),
    "eco-2048": (2048, 30),
    "balanced-1024": (1024, 60),
}
COMPARISONS = [
    ("desktop", "eco", "balanced"),
    ("1024 birds", "eco", "balanced-1024"),
    ("2048 birds", "eco-2048", "balanced"),
    ("30 fps", "eco", "eco-2048"),
    ("60 fps", "balanced-1024", "balanced"),
]


def validate(meta, build, birds, fps, duration):
    mode = {
        "current_mode": {"width": 3840, "height": 2160, "refresh": 60000},
        "scale": 1,
        "transform": "normal",
        "rect": {"x": 0, "y": 0, "width": 3840, "height": 2160},
    }
    if (
        meta["binary"] != build["fjord"]
        or meta["pack"] != build["Fjord.pack"]
        or meta["modes"] != [mode]
        or meta["warmup"] != 60
        or meta["baseline_samples"] != 60
        or meta["seconds"] != duration
        or not meta["has_sensors"]
        or meta["captures_s"]
        or meta["flight"]
        != [
            "--flock",
            str(birds),
            "--seed",
            "9801",
            "--moment",
            "165840.0",
            "--span",
            "--adaptive",
            "--fps",
            str(fps),
            "--stats",
        ]
    ):
        raise ValueError("Unexpected build, flight, display or measurement window")


def groups(folder, meta):
    (window,), _, feedback = measured_panels(
        folder / "windows.csv",
        meta["modes"],
        60,
        meta["seconds"],
        folder / "feedback.csv",
    )
    start = float(next(rows(folder / "windows.csv"))["elapsed_ms"]) + 60000
    # Match the original measurement. Assign each interval to the minute
    # containing its SECOND submission, including intervals at a boundary.
    intervals = defaultdict(list)
    for (_, previous, *_), (row, now, *_) in pairwise(
        presented_frames(window, feedback)
    ):
        minute = int((float(row["elapsed_ms"]) - start) // 60000)
        intervals[minute].append((int(row["frame"]), (now - previous) / 1e6))
    count = meta["seconds"] // 60
    if set(intervals) != set(range(count)):
        raise ValueError("Missing or extra minute")
    return [intervals[i] for i in range(count)]


def delays(intervals, fps):
    # A single pause can occupy several seconds and count as just one
    # interval. Measure the part after the same allowance used in live.csv.
    budget = 1000 / fps
    duration = math.fsum(dt for _, dt in intervals)
    extra = math.fsum(max(0.0, dt - 1.25 * budget) for _, dt in intervals)
    return {
        "span_s": round(duration / 1000, 6),
        "excess_s": round(extra / 1000, 6),
        "excess_pct": round(100 * extra / duration, 5),
    }


def flushes(intervals, fps):
    # The player prints stats and flushes the timing file every 60 submissions
    # on the single panel. This is proximity, not evidence of a specific cause.
    after = [(f, d) for f, d in intervals if (f - 1) % 60 == 0]
    other = [(f, d) for f, d in intervals if (f - 1) % 60 != 0]
    result = {}
    for label, group in (("after", after), ("other", other)):
        timing = cadence(group, fps)
        result[label + "_intervals"] = len(group)
        result[label + "_hitches"] = len(timing["hitches"])
        result[label + "_p99_ms"] = timing["interval_ms"]["p99"]
        result[label + "_max_ms"] = timing["interval_ms"]["maximum"]
        result[label + "_excess_s"] = delays(group, fps)["excess_s"]
    return result


def minutes(folder, groups, fps):
    process = list(rows(folder / "process.csv"))
    sensors = list(rows(folder / "sensors.csv"))
    for i, intervals in enumerate(groups):
        timing = cadence(intervals, fps)
        a, b = 60 * (i + 1), 60 * (i + 2)
        elapsed = float(process[b]["elapsed_s"]) - float(process[a]["elapsed_s"])

        pressure = {}
        for kind in ("cpu", "io"):
            column = kind + "_some_us"
            delta = int(process[b][column]) - int(process[a][column])
            pressure[kind + "_some_pct"] = round(delta / (elapsed * 10000), 4)

        yield {
            "visit": folder.name,
            "start_s": i * 60,
            "intervals": timing["intervals"],
            "over_125": timing["over_125"],
            "within_125_pct": round(timing["within_125_pct"], 4),
            "hitches": len(timing["hitches"]),
            "after_flush": sum(
                (row["frame"] - 1) % 60 == 0 for row in timing["hitches"]
            ),
            "p99_ms": timing["interval_ms"]["p99"],
            "max_ms": timing["interval_ms"]["maximum"],
            **delays(intervals, fps),
            **pressure,
            "board_w": round(fmean(float(r["watts"]) for r in sensors[a:b]), 3),
            "peak_c": max(float(r["celsius"]) for r in sensors[a:b]),
        }


def power(folder, meta):
    # Reuse the full cadence and sensor completeness checks from the report.
    costs(folder, meta)
    baseline = [float(r["watts"]) for r in rows(folder / "ambient.csv")]
    active = [float(r["watts"]) for r in rows(folder / "sensors.csv")][60:]
    if not all(math.isfinite(w) and w >= 0 for w in baseline + active):
        raise ValueError("Invalid board power")
    load = fmean(active)
    return {
        "board_w": load,
        "ambient_w": fmean(baseline),
        "last30_w": fmean(baseline[-30:]),
        "extra_w": load - fmean(baseline),
        "extra_last30_w": load - fmean(baseline[-30:]),
    }


def compare(label, low, high, duration, readings):
    result = {"comparison": label, "first": low, "second": high, "seconds": duration}
    for key in ("board_w", "extra_w", "extra_last30_w"):
        a, b = readings[low][key], readings[high][key]
        change = b - a
        stem = key.removesuffix("_w")
        result[stem + "_w"] = round(change, 3)
        result[stem + "_wh"] = round(change * duration / 3600, 4)
        result[stem + "_pct"] = round(change / b * 100, 3) if b > 0 else None
    return result


def sampling(folder, meta):
    """Check whether each one-second reading actually arrived in its slot."""
    result = {"visit": folder.name}
    for name, field, count in [
        ("ambient", "seconds", meta["baseline_samples"]),
        ("sensors", "seconds", meta["seconds"] + meta["warmup"]),
        ("process", "elapsed_s", meta["seconds"] + meta["warmup"] + 1),
    ]:
        values = [float(r[field]) for r in rows(folder / (name + ".csv"))]
        if len(values) != count or not all(map(math.isfinite, values)):
            raise ValueError("Missing samples")
        result[name + "_out_of_slot"] = sum(
            not i <= x < i + 1 for i, x in enumerate(values)
        )
        result[name + "_max_lag_s"] = round(max(x - i for i, x in enumerate(values)), 5)
    return result


def run(raw, output, build, *, disk=False, interrupted=False):
    readings, periods, pairs, gaps = {}, [], [], []
    samples = []

    def analyse(name, setting, duration):
        birds, fps = SETTINGS[setting]
        folder = raw / name
        meta = describe(folder)
        validate(meta, build, birds, fps, duration)
        samples.append(sampling(folder, meta))
        batches = groups(folder, meta)
        if not interrupted:
            readings[name] = power(folder, meta)
            periods.extend(minutes(folder, batches, fps))
        intervals = [row for minute in batches for row in minute]
        gaps.append(
            {"visit": name, **delays(intervals, fps), **flushes(intervals, fps)}
        )

    if interrupted:
        for folder in sorted(raw.iterdir()):
            attempt, _, setting = folder.name.partition("-")
            if attempt not in ("first", "again"):
                raise ValueError("Unexpected name for an interrupted visit")
            duration = 1200 if setting.endswith("-long") else 300
            analyse(folder.name, setting.removesuffix("-long"), duration)
        if not gaps:
            raise ValueError("No interrupted visits")
        table(output / "delays.csv", gaps)
        table(output / "sampling.csv", samples)
        return

    for repeat in ("1", "2", "3", "long"):
        comparisons = COMPARISONS[:1] if disk and repeat == "long" else COMPARISONS
        settings = {name for _, low, high in comparisons for name in (low, high)}
        duration = 1200 if repeat == "long" else 300
        for setting in SETTINGS:
            if setting in settings:
                analyse(f"{setting}-{repeat}", setting, duration)
        for label, low, high in comparisons:
            pairs.append(
                compare(
                    label, f"{low}-{repeat}", f"{high}-{repeat}", duration, readings
                )
            )
    table(
        output / "baselines.csv",
        [
            {"visit": name, **{k: round(v, 3) for k, v in row.items()}}
            for name, row in readings.items()
        ],
    )
    table(output / "minutes.csv", periods)
    table(output / "delays.csv", gaps)
    table(output / "pairs.csv", pairs)
    table(output / "sampling.csv", samples)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("build", type=Path)
    subset = cli.add_mutually_exclusive_group()
    subset.add_argument(
        "--disk",
        action="store_true",
        help="only the desktop settings have complete long visits",
    )
    subset.add_argument(
        "--interrupted",
        action="store_true",
        help="timing only for the incomplete pairs",
    )
    args = cli.parse_args()
    run(
        args.raw,
        args.output,
        json.loads(args.build.read_text()),
        disk=args.disk,
        interrupted=args.interrupted,
    )
