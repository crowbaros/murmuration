"""Recompute live cadence, individual hitches and costs from private Fjord visits."""

import argparse
import csv
import io
import json
import math
import re
import tarfile
from collections import Counter
from itertools import pairwise
from pathlib import Path

from discharge import battery_row
from report import cadence, distribution, live_sensors, rows
from separation import separation, window_tracks, world_pacing
from windows import measured_panels, presentation

QUANTILES = ("median", "p95", "p99", "maximum")
TABLES = ("windows.csv", "feedback.csv", "process.csv")
SENSORS = ("ambient.csv", "sensors.csv")


def describe(folder):
    archived = folder / "visit.json"
    if archived.exists():
        return json.loads(archived.read_text())
    result = json.loads((folder / "summary.json").read_text())
    log = (folder / "runtime.log").read_text()
    targets = [
        sorted(
            {
                float(value)
                for value in re.findall(
                    rf"^panel={i} .*?target_ms=([\d.]+)", log, re.MULTILINE
                )
            }
        )
        for i in range(len(result["panels"]))
    ]
    if not all(targets):
        raise ValueError("Missing frame target for a panel")
    return {
        **{
            k: result[k]
            for k in (
                "binary",
                "pack",
                "warmup",
                "seconds",
                "flight",
                "pipelines",
                "last_reported_tick",
                "weather_steps",
                "captures_s",
            )
        },
        "modes": [p["mode"] for p in result["panels"]],
        **({"has_diagnostics": True} if result.get("has_diagnostics") else {}),
        "has_sensors": "sensors" in result,
        "baseline_samples": result.get("ambient", {}).get("samples"),
        "decode_ms": float(re.search(r"decoded_ms=([\d.]+)", log)[1]),
        "prepare_ms": float(re.search(r"prepare_ms=([\d.]+)", log)[1]),
        "targets_ms": targets,
    }


def process_usage(path, warmup, duration):
    samples = list(rows(path))
    count = warmup + duration + 1
    if [int(r["second"]) for r in samples] != list(range(count)):
        raise ValueError("Missing process readings")
    times = [float(r["elapsed_s"]) for r in samples]
    usage = [float(r["cpu_s"]) for r in samples]
    peaks = [int(r["peak_kib"]) for r in samples]
    for i, (elapsed, cpu, peak) in enumerate(zip(times, usage, peaks, strict=True)):
        if (
            not i <= elapsed < i + 1
            or not math.isfinite(cpu)
            or cpu < 0
            or peak <= 0
            or (i and cpu < usage[i - 1])
        ):
            raise ValueError("Invalid process readings")
    seconds = times[-1] - times[warmup]
    cpu = usage[-1] - usage[warmup]
    result = {
        "cpu_seconds": round(cpu, 3),
        "average_cores": round(cpu / seconds, 4),
        # Linux VmHWM is approximate. A lower reading later in the
        # same process does not invalidate the earlier high-water mark.
        "peak_mib": round(max(peaks) / 1024, 3),
    }
    # Older visits and machines without PSI have just the process counters.
    if any(key.endswith("_some_us") for key in samples[0] if key):
        for kind in ("cpu", "memory", "io"):
            column = f"{kind}_some_us"
            try:
                values = [int(row[column]) for row in samples]
            except (KeyError, ValueError, TypeError) as exc:
                raise ValueError(f"Incomplete {kind} pressure readings") from exc
            if values[0] != 0 or any(b < a for a, b in pairwise(values)):
                raise ValueError(f"Invalid {kind} pressure readings")
            wait_us = values[-1] - values[warmup]
            result[f"{kind}_some_pct"] = round(100 * wait_us / (seconds * 1e6), 4)
    return result


def validate_power(folder, meta, idle, active):
    for name, stats, count, fields in (
        ("ambient.csv", idle, meta["baseline_samples"], ("watts",)),
        (
            "sensors.csv",
            active,
            meta["warmup"] + meta["seconds"],
            ("watts", "celsius", "board_mib"),
        ),
    ):
        stamps = [float(row["seconds"]) for row in rows(folder / name)]
        if (
            len(stamps) != count
            or any(not i <= t < i + 1 for i, t in enumerate(stamps))
            or any(stats.get(k, {}).get("samples") != stats["samples"] for k in fields)
        ):
            raise ValueError(f"Incomplete power readings in {name}")


def costs(folder, meta):
    warm, duration = meta["warmup"], meta["seconds"]
    usage = process_usage(folder / "process.csv", warm, duration)
    result = {
        "visit": folder.name,
        **usage,
        "decode_ms": meta["decode_ms"],
        "prepare_ms": meta["prepare_ms"],
        "first_submit_ms": next(rows(folder / "windows.csv"))["elapsed_ms"],
        "reported_tick": meta["last_reported_tick"],
        "weather_steps": meta["weather_steps"],
    }
    if meta["has_sensors"]:
        readings = live_sensors(folder, warm, duration)
        idle, active = readings["ambient"], readings["sensors"]
        validate_power(folder, meta, idle, active)
        result.update(
            idle_samples=idle["samples"],
            samples=active["samples"],
            idle_w=round(idle["watts"]["mean"], 3),
            active_w=round(active["watts"]["mean"], 3),
            delta_w=round(active["delta_w"], 3),
            total_wh=round(active["estimated_wh"], 4),
            delta_wh=round(active["estimated_delta_wh"], 4),
            early_c=round(active["celsius"]["early"], 2),
            late_c=round(active["celsius"]["late"], 2),
            peak_c=active["celsius"]["peak"],
            peak_board_mib=active["board_mib"]["peak"],
        )
        for kind in ("software", "hardware"):
            flags = active[kind + "_thermal"]
            on = flags.get("Active", 0)
            result[kind + "_active"] = on
            result[kind + "_unknown"] = (
                active["samples"] - on - flags.get("Not Active", 0)
            )
    return result


def motion(track, hz):
    """How far the inlet clock advances between two presented pictures."""
    pace = world_pacing(track, hz)
    steps, errors = [], []
    for i, ((start, before), (end, after)) in enumerate(pairwise(track), 1):
        step = 1000 * (after - before)
        steps.append((i, step))
        errors.append(abs(step - (end - start) / 1e6))
    travel = cadence(steps, hz)
    error = distribution(errors)
    return {
        "intervals": travel["intervals"],
        **pace,
        **{"step_" + k + "_ms": travel["interval_ms"][k] for k in QUANTILES},
        "within_125_pct": round(travel["within_125_pct"], 4),
        **{"error_" + k + "_ms": error[k] for k in QUANTILES},
    }


def panels(
    folder, meta, hitches, movements, gaps, *, gap_ms=None, timelines=None, between=None
):
    flight = meta["flight"]
    cap = int(flight[flight.index("--fps") + 1])
    modes = meta["modes"]
    measured, _, feedback = measured_panels(
        folder / "windows.csv",
        modes,
        meta["warmup"],
        meta["seconds"],
        folder / "feedback.csv",
    )
    tracks = window_tracks(measured, feedback)
    if timelines is not None:
        timelines.extend(tracks)
    if len(modes) > 1 or between is not None:
        gaps.append(
            {
                "visit": folder.name,
                "panels": 2 if between is not None else len(modes),
                **separation(*tracks, threshold_ms=gap_ms, between=between),
            }
        )
    for index, (mode, window) in enumerate(zip(modes, measured, strict=True)):
        display = mode["current_mode"]
        hz = display["refresh"] / 1000
        data = presentation(window, min(hz, cap), feedback)
        movements.append(
            {
                "visit": folder.name,
                "panel": index,
                **motion(tracks[index], min(hz, cap)),
            }
        )
        for late in data["hitches"]:
            row = window[late["frame"] - int(window[0]["frame"])]
            hitches.append(
                {
                    "visit": folder.name,
                    "panel": index,
                    **late,
                    "world_s": row["world_s"],
                    "paths": row["paths"],
                    "detail": row["detail"],
                }
            )
        detail = Counter(r["detail"] for r in window)
        if detail.keys() - {"Full", "Medium", "Low"}:
            raise ValueError("Unexpected detail level")
        skew = data["presentation_skew_ms"]
        yield {
            "visit": folder.name,
            "panel": index,
            "width": display["width"],
            "height": display["height"],
            "scale": mode["scale"],
            "hz": hz,
            "cap": cap,
            "target_min_ms": min(meta["targets_ms"][index]),
            "target_max_ms": max(meta["targets_ms"][index]),
            "warmup_s": meta["warmup"],
            "duration_s": meta["seconds"],
            "start_s": window[0]["world_s"],
            "end_s": window[-1]["world_s"],
            "steering": int(flight[flight.index("--flock") + 1]),
            "natural": int("--natural" in flight),
            "captures": len(meta["captures_s"]),
            "min_paths": min(int(r["paths"]) for r in window),
            "max_paths": max(int(r["paths"]) for r in window),
            **{k.lower(): detail[k] for k in ("Full", "Medium", "Low")},
            "tier_changes": sum(
                a["detail"] != b["detail"] for a, b in pairwise(window)
            ),
            "presented": data["presented"],
            "discarded": data["discarded"],
            "fps": round(data["average_fps"], 4),
            **{k + "_ms": data["interval_ms"][k] for k in QUANTILES},
            "over_budget": data["over_budget"],
            "over_125": data["over_125"],
            "within_125_pct": round(data["within_125_pct"], 4),
            "hitches": len(data["hitches"]),
            "shared": data["shared_presentations"],
            "shared_p95_ms": skew["p95"] if skew else None,
            "shared_max_ms": skew["maximum"] if skew else None,
        }


def store(archive, folder, meta):
    def add(name, data):
        info = tarfile.TarInfo(f"{folder.name}/{name}")
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))

    add("visit.json", (json.dumps(meta, indent=2, allow_nan=False) + "\n").encode())
    for name in TABLES + (SENSORS if meta["has_sensors"] else ()):
        add(name, (folder / name).read_bytes())
    if meta.get("has_diagnostics"):
        add("diagnostics.csv", (folder / "diagnostics.csv").read_bytes())


def table(path, records, fields=None):
    with path.open("x", newline="") as out:
        keys = fields or dict.fromkeys(k for row in records for k in row)
        writer = csv.DictWriter(out, list(keys), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def report(output, visits, archive=False, *, timing_only=False):
    visits = sorted(visits, key=lambda f: f.name)
    if len({f.name for f in visits}) != len(visits) or not all(
        re.fullmatch("[a-z0-9][a-z0-9-]*", f.name) for f in visits
    ):
        raise ValueError("Use distinct lowercase visit names")
    inputs = [(f, describe(f)) for f in visits]
    if len({(m["binary"], m["pack"]) for _, m in inputs}) != 1:
        raise ValueError("Expected a matched build and pack")
    hitches, movements, gaps = [], [], []
    live = [row for f, m in inputs for row in panels(f, m, hitches, movements, gaps)]
    resources = [] if timing_only else [costs(f, m) for f, m in inputs]
    batteries = [
        battery_row(f.name, m)
        for f, m in inputs
        if not timing_only and "discharge" in m and "unavailable" not in m["discharge"]
    ]
    output.mkdir(parents=True)
    table(output / "live.csv", live)
    table(output / "motion.csv", movements)
    if gaps:
        table(output / "separation.csv", gaps)
    if resources:
        table(output / "resources.csv", resources)
    if batteries:
        table(output / "battery.csv", batteries)
    table(
        output / "hitches.csv",
        hitches,
        ("visit", "panel", "frame", "interval_ms", "world_s", "paths", "detail"),
    )
    if archive:
        with tarfile.open(output / "readings.tar.xz", "x:xz", preset=3) as bundle:
            for f, m in inputs:
                store(bundle, f, m)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("visits", type=Path, nargs="+")
    cli.add_argument("--archive", action="store_true")
    cli.add_argument(
        "--timing-only",
        action="store_true",
        help="omit all resource estimates when process or board readings are incomplete",
    )
    args = cli.parse_args()
    report(args.output, args.visits, args.archive, timing_only=args.timing_only)
