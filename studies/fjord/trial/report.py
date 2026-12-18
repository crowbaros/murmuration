import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from pathlib import Path


def distribution(values):
    if not values:
        return None
    values = sorted(values)
    if not all(map(math.isfinite, values)):
        raise ValueError("Non-finite observations")

    def quantile(q):
        pos = (len(values) - 1) * q
        a, b = math.floor(pos), math.ceil(pos)
        return round(values[a] + (pos - a) * (values[b] - values[a]), 5)

    return {
        "median": quantile(0.5),
        "p95": quantile(0.95),
        "p99": quantile(0.99),
        "maximum": quantile(1.0),
    }


def cadence(intervals, fps):
    if (
        not intervals
        or not math.isfinite(fps)
        or fps <= 0
        or any(dt <= 0 for _, dt in intervals)
    ):
        raise ValueError("Invalid frame intervals")
    budget = 1000 / fps
    values = [v for _, v in intervals]
    late = sum(v > budget for v in values)
    outside = sum(v > budget * 1.25 for v in values)
    return {
        "intervals": len(values),
        "interval_ms": distribution(values),
        "average_fps": 1000 / statistics.fmean(values),
        "budget_ms": budget,
        "over_budget": late,
        "over_125": outside,
        "within_125_pct": 100 * (len(values) - outside) / len(values),
        "hitches": [
            {"frame": frame, "interval_ms": dt}
            for frame, dt in intervals
            if dt > 2 * budget
        ],
    }


def rows(file):
    with file.open(newline="") as source:
        yield from csv.DictReader(source)


def sensors(file, start, duration, ambient=None):
    if not file.exists() or start is None:
        return None
    data = [
        row for row in rows(file) if start <= float(row["seconds"]) < start + duration
    ]
    if not data:
        return None
    result = {"samples": len(data)}
    for name in (
        "watts",
        "celsius",
        "board_mib",
        "rss_kib",
        "clock_mhz",
        "utilization",
    ):
        measurements = []
        for row in data:
            try:
                value = float(row[name])
            except ValueError:
                continue
            if math.isfinite(value):
                measurements.append(value)
        if not measurements:
            continue
        count = max(1, min(60, len(measurements) // 4))
        result[name] = {
            "samples": len(measurements),
            "mean": statistics.fmean(measurements),
            "peak": max(measurements),
            "early": statistics.fmean(measurements[:count]),
            "late": statistics.fmean(measurements[-count:]),
        }
    for key in ("software_thermal", "hardware_thermal"):
        result[key] = {
            state: sum(row[key] == state for row in data)
            for state in sorted({row[key] for row in data})
        }
    if "watts" in result and math.isfinite(duration):
        power = result["watts"]["mean"]
        result["estimated_wh"] = power * duration / 3600
        if ambient and "watts" in ambient:
            result["delta_w"] = power - ambient["watts"]["mean"]
            result["estimated_delta_wh"] = result["delta_w"] * duration / 3600
    return result


def live_sensors(folder, warmup, seconds):
    ambient = sensors(folder / "ambient.csv", 0, math.inf)
    active = sensors(folder / "sensors.csv", warmup, seconds, ambient)
    if not ambient or not active:
        raise ValueError("Missing ambient or live samples")
    return {"ambient": ambient, "sensors": active}


def summarize(folder, meta, ambient):
    request = meta["shot"]
    fps = request["fps"]
    start = request["moment"] + request["at"]
    rate = 0.48 if request["gentle"] else 1
    intervals, paths, buffers, levels = [], [], set(), []
    spans = {key: [] for key in ("work_ms", "plan_ms", "submit_ms", "cpu_ms", "gpu_ms")}
    signature = hashlib.sha256()
    elapsed = 0
    for frame, row in enumerate(rows(folder / "frames.csv")):
        tick = float(row["world_s"])
        if int(row["frame"]) != frame or not math.isclose(
            tick, start + frame * rate / fps, rel_tol=0, abs_tol=1e-6
        ):
            raise ValueError(f"Scene time mismatch at {folder.name} frame {frame}")
        current = float(row["elapsed_ms"])
        dt = float(row["interval_ms"])
        if not math.isclose(current - elapsed, dt, rel_tol=0, abs_tol=0.002):
            raise ValueError(f"Interval mismatch at {folder.name} frame {frame}")
        elapsed = current
        if frame:
            intervals.append((frame, dt))
        paths.append(int(row["paths"]))
        buffers.add((int(row["buffer_w"]), int(row["buffer_h"])))
        level = row.get("detail", "Full")
        if not levels or levels[-1]["detail"] != level:
            levels.append({"frame": frame, "detail": level})
        signature.update(
            (
                ",".join(
                    [
                        str(frame),
                        f"{tick:.6f}",
                        row["paths"],
                        row["draws"],
                        row["buffer_w"],
                        row["buffer_h"],
                        level,
                    ]
                )
                + "\n"
            ).encode()
        )
        row["cpu_ms"] = float(row["plan_ms"]) + float(row["submit_ms"])
        for key, values in spans.items():
            val = float(row[key])
            if key == "gpu_ms" and (not math.isfinite(val) or val < 0):
                continue
            if val < 0 or not math.isfinite(val):
                raise ValueError(f"Invalid {key} at {folder.name} frame {frame}")
            values.append(val)
    if len(paths) != request["frames"]:
        raise ValueError(f"Incomplete recording for {folder.name}")
    runtime = (folder / "runtime.log").read_text()
    load = re.search(r"loaded_ms=([0-9.]+)", runtime)
    duration = elapsed / 1000
    return {
        "frames": len(paths),
        "duration_s": duration,
        "loaded_ms": float(load[1]) if load else None,
        "observed_start_s": meta["observed_start_s"],
        "wall_s": meta["wall_s"],
        "paths": [min(paths), max(paths)],
        "buffers": sorted(buffers),
        "detail": levels,
        "sequence": signature.hexdigest(),
        "gpu_samples": len(spans["gpu_ms"]),
        **cadence(intervals, fps),
        **{k: distribution(v) for k, v in spans.items()},
        "sensors": sensors(
            folder / "sensors.csv", meta["observed_start_s"], duration, ambient
        ),
    }


def report(root):
    ambient = sensors(root / "ambient.csv", 0, math.inf)
    builds = {}
    shots = {}
    for record in sorted(root.glob("*/*/record.json")):
        meta = json.loads(record.read_text())
        engine = meta["engine"]
        name = record.parent.name
        if engine != record.parent.parent.name:
            raise ValueError(f"Unexpected engine for {name}")
        identity = {
            k: meta[k] for k in ("executable", "bridge", "project", "pack") if k in meta
        }
        if identity != builds.setdefault(engine, identity):
            raise ValueError(f"Different {engine} builds in one run")
        shot = shots.setdefault(name, {"shot": meta["shot"], "results": {}})
        if shot["shot"] != meta["shot"]:
            raise ValueError(f"Requests differ for {name}")
        values = summarize(record.parent, meta, ambient)
        other = shot["results"]
        if any(r["sequence"] != values["sequence"] for r in other.values()):
            raise ValueError(f"Frame plans differ for {name}")
        other[engine] = values
    if not shots or len({b["pack"] for b in builds.values()}) != 1:
        raise ValueError("Expected a recording of one scene pack")
    plan = root / "plan.json"
    if plan.exists():
        requested = json.loads(plan.read_text())
        recorded = {key: case["shot"] for key, case in shots.items()}
        if builds.keys() != set(requested["engines"]) or recorded != requested["shots"]:
            raise ValueError("Recorded engines or shots differ from the trial plan")
    for name, case in shots.items():
        if case["results"].keys() != builds.keys():
            raise ValueError(f"Incomplete pair for {name}")
    return {"builds": builds, "ambient": ambient, "shots": shots}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("run", type=Path)
    cli.add_argument("--json", type=Path)
    args = cli.parse_args()
    result = report(args.run)
    if args.json:
        args.json.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print("engine shot median_ms p95_ms p99_ms within_125_pct hitches cpu_ms gpu_ms")
    for name, case in result["shots"].items():
        for engine, r in case["results"].items():
            t = r["interval_ms"]
            print(
                engine,
                name,
                *(round(t[k], 3) for k in ("median", "p95", "p99")),
                round(r["within_125_pct"], 3),
                len(r["hitches"]),
                round(r["cpu_ms"]["median"], 3),
                round(r["gpu_ms"]["median"], 3) if r["gpu_ms"] else "unavailable",
            )


if __name__ == "__main__":
    main()
