"""Join client phase timings to actual Open Sky presentations and system pressure."""

import argparse
import json
import math
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

from builds import sha
from inlet_report import describe, report, table
from report import cadence, distribution, rows
from shots import FLOCK_TAKES
from visit import ORDER
from windows import measured_panels, presented_frames

BUDGET = 1000 / 60
LIMIT = 1.25 * BUDGET
PHASES = (
    "callback_ms",
    "redraw_wait_ms",
    "acquire_ms",
    "poll_ms",
    "scene_ms",
    "steering_ms",
    "plan_ms",
    "encode_ms",
    "blit_ms",
    "submit_ms",
    "present_ms",
    "gpu_ms",
)


def validate(folder, build):
    meta = describe(folder)
    mode = {
        "current_mode": {"width": 3840, "height": 2160, "refresh": 60000},
        "scale": 1,
        "transform": "normal",
        "rect": {"x": 0, "y": 0, "width": 3840, "height": 2160},
    }
    flight = FLOCK_TAKES["open"].launch() + [
        "--span",
        "--adaptive",
        "--fps",
        "60",
        "--stats",
    ]
    if (
        meta["binary"] != build["fjord"]
        or meta["pack"] != build["Fjord.pack"]
        or meta["flight"] != flight
        or meta["modes"] != [mode]
        or meta["warmup"] != 60
        or meta["seconds"] != (1200 if folder.name.endswith("-long") else 300)
        or meta["captures_s"]
        or meta["weather_steps"] is not None
        or not meta["has_diagnostics"]
        or not meta["has_sensors"]
        or meta["baseline_samples"] != 60
    ):
        raise ValueError(f"Unexpected flight, build or display in {folder.name}")
    return meta


def diagnostics(folder):
    # GPU answers can arrive out of order. Require a phase row for each
    # submission, including any later discarded by the compositor.
    trace = {}
    for row in rows(folder / "diagnostics.csv"):
        key = row["submission"]
        if key in trace:
            raise ValueError("Repeated submission in diagnostics")
        for field in PHASES:
            if field == "gpu_ms" and row[field] == "nan":
                row[field] = None
                continue
            row[field] = float(row[field])
            if not math.isfinite(row[field]) or row[field] < 0:
                raise ValueError(f"Invalid {field} on submission {key}")
        row["steering_steps"] = int(row["steering_steps"])
        if row["steering_ms"] > row["scene_ms"] or not 0 <= row["steering_steps"] <= 8:
            raise ValueError("Invalid steering measurement")
        trace[key] = row
    seen = set()
    for frame in rows(folder / "windows.csv"):
        key = frame["submission"]
        if key not in trace or key in seen:
            raise ValueError("Missing or repeated submission")
        seen.add(key)
        sample = trace[key]
        if any(sample[k] != frame[k] for k in ("world_s", "paths", "detail")):
            raise ValueError("Diagnostics do not describe this picture")
    if seen != trace.keys() or trace["1"]["steering_steps"] != 1:
        raise ValueError("Extra phase rows or missing opening step")
    return trace


def pressure(samples, start, end):
    a, b = samples[start], samples[end]
    seconds = float(b["elapsed_s"]) - float(a["elapsed_s"])
    result = {}
    for resource in ("cpu", "memory", "io"):
        field = resource + "_some_us"
        delta = int(b[field]) - int(a[field])
        result[resource + "_some_pct"] = round(delta / (seconds * 10000), 4)
    return result


def intervals(window, feedback, trace):
    for (a, before, *_), (b, after, *_) in pairwise(presented_frames(window, feedback)):
        row = trace[b["submission"]]
        yield {
            "frame": int(b["frame"]),
            "world_s": b["world_s"],
            "elapsed_ms": float(b["elapsed_ms"]),
            "interval_ms": (after - before) / 1e6,
            "world_step_ms": round(
                1000 * (float(b["world_s"]) - float(a["world_s"])), 5
            ),
            "client_gap_ms": round(float(b["elapsed_ms"]) - float(a["elapsed_ms"]), 5),
            "detail": b["detail"],
            "previous_gpu_ms": trace[a["submission"]]["gpu_ms"],
            "steering_steps": row["steering_steps"],
            **{field: row[field] for field in PHASES},
        }


def stats(gaps):
    timing = cadence([(g["frame"], g["interval_ms"]) for g in gaps], 60)
    late = sum(g["interval_ms"] > 20.83 for g in gaps)
    return {
        "intervals": len(gaps),
        "late": timing["over_125"],
        "within_125_pct": round(timing["within_125_pct"], 4),
        "over_20_83": late,
        "within_20_83_pct": round(100 * (len(gaps) - late) / len(gaps), 4),
        "hitches": len(timing["hitches"]),
        "excess_ms": round(
            math.fsum(max(0, g["interval_ms"] - LIMIT) for g in gaps), 5
        ),
        **{key + "_ms": value for key, value in timing["interval_ms"].items()},
    }


def phases(gaps):
    for cohort, group in (
        ("all", gaps),
        ("on-time", [g for g in gaps if g["interval_ms"] <= LIMIT]),
        ("late", [g for g in gaps if g["interval_ms"] > LIMIT]),
    ):
        if not group:
            continue
        steps = Counter(g["steering_steps"] for g in group)
        summary = {
            "group": cohort,
            "intervals": len(group),
            "zero_steps": steps[0],
            "one_step": steps[1],
            "multiple_steps": len(group) - steps[0] - steps[1],
            "max_steps": max(steps),
            "gpu_samples": sum(g["gpu_ms"] is not None for g in group),
        }
        for field in PHASES:
            times = distribution([g[field] for g in group if g[field] is not None])
            for key, value in (times or {}).items():
                summary[field[:-3] + "_" + key + "_ms"] = value
        yield summary


def load_window(group):
    detail = Counter(g["detail"] for g in group)
    values = {
        "medium": detail["Medium"],
        "low": detail["Low"],
        "multiple_steps": sum(g["steering_steps"] > 1 for g in group),
    }
    for key in ("callback_ms", "poll_ms", "steering_ms", "encode_ms", "gpu_ms"):
        timing = distribution([g[key] for g in group if g[key] is not None])
        values[key[:-3] + "_p99_ms"] = timing["p99"] if timing else None
    return values


def summarize(folder, meta, tables):
    warm, length = meta["warmup"], meta["seconds"]
    (window,), _, feedback = measured_panels(
        folder / "windows.csv", meta["modes"], 0, warm + length, folder / "feedback.csv"
    )
    trace = diagnostics(folder)
    # On one output the player reports the exposed tick every sixty frames.
    # The first look-ahead step is one ahead of that clock.
    last = len(trace) // 60 * 60
    steps = sum(trace[str(i)]["steering_steps"] for i in range(1, last + 1))
    if steps != meta["last_reported_tick"] + 1:
        raise ValueError("Steering steps disagree with the live clock")
    samples = list(rows(folder / "process.csv"))
    first = float(window[0]["elapsed_ms"])
    previous = None
    for frame in window:
        if frame["detail"] != previous:
            previous = frame["detail"]
            tables["detail"].append(
                {
                    "visit": folder.name,
                    "frame": frame["frame"],
                    "detail": previous,
                    "since_first_submit_s": round(
                        (float(frame["elapsed_ms"]) - first) / 1000, 5
                    ),
                }
            )
    periods = [("warmup", 0, warm), ("steady", warm, length)]
    if length == 1200:
        # The original issue also quotes twenty minutes from launch. This
        # overlaps the scored visit and must never count as another repeat.
        periods.append(("from-launch", 0, length))
    for label, offset, duration in periods:
        start = first + 1000 * offset
        frames = [
            r
            for r in window
            if start <= float(r["elapsed_ms"]) < start + 1000 * duration
        ]
        gaps = list(intervals(frames, feedback, trace))
        identity = {"visit": folder.name, "phase": label}
        detail = Counter(r["detail"] for r in frames)
        tables["periods"].append(
            {
                **identity,
                "discarded": len(frames) - len(gaps) - 1,
                **stats(gaps),
                **{k.lower(): detail[k] for k in ("Full", "Medium", "Low")},
                **pressure(samples, offset, offset + duration),
            }
        )
        if label == "from-launch":
            continue
        tables["phases"].extend({**identity, **row} for row in phases(gaps))
        # Attribute a gap to the second picture, even across a bin boundary.
        bins = [[] for _ in range(math.ceil(duration / 10))]
        for gap in gaps:
            bins[int((gap["elapsed_ms"] - start) // 10000)].append(gap)
        for i, group in enumerate(bins):
            t = 10 * i
            tables["pressure"].append(
                {
                    **identity,
                    "start_s": t,
                    **stats(group),
                    **load_window(group),
                    **pressure(samples, offset + t, offset + min(t + 10, duration)),
                }
            )
        longest = max(gaps, key=lambda g: g["interval_ms"])
        for i, gap in enumerate(gaps):
            if gap is not longest and gap["interval_ms"] <= 2 * BUDGET:
                continue
            nxt = gaps[i + 1] if i + 1 < len(gaps) else {}
            # A short spike can disappear into the ten-second averages.
            # Samples and submissions have nearby but separate origins.
            end_s = (gap["elapsed_ms"] - start) / 1000
            second = offset + int(end_s)
            tables["pauses"].append(
                {
                    **identity,
                    "longest": int(gap is longest),
                    "end_s": round(end_s, 5),
                    "process_second": second,
                    **pressure(samples, second, second + 1),
                    **gap,
                    "next_steps": nxt.get("steering_steps"),
                    "next_steering_ms": nxt.get("steering_ms"),
                    "next_world_ms": nxt.get("world_step_ms"),
                }
            )


def main(args):
    visits = [args.raw / name for name in ORDER]
    build = json.loads(args.build.read_text())
    meta = [validate(folder, build) for folder in visits]
    if len({sha(folder / "windows.csv") for folder in visits}) != len(visits):
        raise ValueError("Repeated visit logs")
    report(args.output, visits, args.archive)
    tables = defaultdict(list)
    for folder, info in zip(visits, meta, strict=True):
        summarize(folder, info, tables)
    live = {r["visit"]: r for r in rows(args.output / "live.csv")}
    for row in tables["periods"]:
        if row["phase"] != "steady":
            continue
        panel = live[row["visit"]]
        if (
            row["intervals"] != int(panel["presented"]) - 1
            or row["late"] != int(panel["over_125"])
            or row["hitches"] != int(panel["hitches"])
            or row["maximum_ms"] != float(panel["maximum_ms"])
        ):
            raise ValueError("Steady window disagrees with the visit report")
    for name, data in tables.items():
        table(args.output / f"{name}.csv", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("build", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", action="store_true")
    main(parser.parse_args())
