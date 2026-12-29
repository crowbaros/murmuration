"""Rebuild both editions of the moving 60 and 120 Hz visits from numerical logs."""

import argparse
import json
from itertools import pairwise
from pathlib import Path

from inlet_report import table
from report import cadence, rows
from screen_compare import measure, read_crossing, read_visit
from screen_report import at_target, section_rows
from screen_visit import OPENING

PINS = Path(__file__).resolve().parents[2] / "native/evidence/pair"
EDITIONS = {"original": "2026-12-28-retakes", "current": "2026-12-28-shelf"}
ORDER = (
    "scheduled1",
    "off1",
    "off2",
    "scheduled2",
    "scheduled3",
    "off3",
    "off4",
    "scheduled4",
)


def visit(root, name, pair):
    folder, meta, settings = read_visit(root / name, pair)
    if (
        settings
        != {
            "Profile": "Balanced",
            "Power": "unknown",
            "Camera": "moving",
            "Spectacles": "off" if name.startswith("off") else "scheduled",
        }
        or meta["declared"]["display"] != "virtual"
        or meta["declared"]["gpu"] != "discrete"
        or meta["warmup"] != 60
        or meta["seconds"] != (1200 if name.endswith("4") else 300)
        or meta["modes"]
        != [
            {
                "current_mode": {"width": 1920, "height": 1080, "refresh": hz * 1000},
                "scale": 1,
            }
            for hz in (60, 120)
        ]
    ):
        raise ValueError(f"Different conditions for {name}")
    tracks, hitches = [], []
    panels, [gap], costs, _ = measure(
        folder, meta, gap_ms=8, timelines=tracks, hitches=hitches
    )
    if not all(f"{k}_some_pct" in costs for k in ("cpu", "memory", "io")):
        raise ValueError(f"Missing pressure sample for {name}")
    if any(p["cap"] != 60 or p["steering"] != 2048 for p in panels):
        raise ValueError(f"Missing process sample or different profile for {name}")
    return folder, panels, gap, costs, tracks, hitches


def sections(name, side, panel, track, mode):
    totals = [0, 0, 0]
    for title, count, pct, hitches, longest, stamp in section_rows(track, panel, mode):
        late, intervals = map(int, count.split("/"))
        totals[0] += intervals
        totals[1] += late
        totals[2] += hitches
        yield {
            "screen": side,
            "section": title,
            "intervals": intervals,
            "late": late,
            "within_pct": pct,
            "hitches": hitches,
            "longest_ms": longest,
            "end_s": stamp,
        }
    if totals != [panel["presented"] - 1, panel["over_125"], panel["hitches"]]:
        raise ValueError(f"Incomplete breakdown for {name} on {side}")


def pressure(folder, panels, tracks):
    """Compare ten seconds of playback with waits across the whole system."""
    warmup, seconds = panels[0]["warmup_s"], panels[0]["duration_s"]
    samples = list(rows(folder / "process.csv"))[warmup:]
    buckets = [[] for _ in range(seconds // 10)]
    for track in tracks:
        for (start, _), (end, world) in pairwise(track):
            # Same rule as the minute table, including any tail overrun.
            index = min(max(int(world - OPENING), 0), seconds - 1) // 10
            buckets[index].append((world, (end - start) / 1e6))
    totals = [0, 0, 0]
    for i, frames in enumerate(buckets):
        stats = cadence(frames, 60)
        totals[0] += len(frames)
        totals[1] += stats["over_125"]
        totals[2] += len(stats["hitches"])
        begin, end = samples[10 * i], samples[10 * (i + 1)]
        elapsed = float(end["elapsed_s"]) - float(begin["elapsed_s"])
        row = {
            "begin_s": 10 * i,
            "intervals": len(frames),
            "late": stats["over_125"],
            "hitches": len(stats["hitches"]),
            "peak_ms": stats["interval_ms"]["maximum"],
            "average_cores": round(
                (float(end["cpu_s"]) - float(begin["cpu_s"])) / elapsed, 4
            ),
        }
        for kind in ("cpu", "memory", "io"):
            field = f"{kind}_some_us"
            row[f"{kind}_some_pct"] = round(
                (int(end[field]) - int(begin[field])) / (elapsed * 10000), 4
            )
        yield row
    if totals != [
        sum(p["presented"] - 1 for p in panels),
        sum(p["over_125"] for p in panels),
        sum(p["hitches"] for p in panels),
    ]:
        raise ValueError("Incomplete pressure breakdown")


def summary(panels, gap, costs):
    left, right = panels
    return {
        "seconds": left["duration_s"],
        "both_at_target": int(all(map(at_target, panels))),
        "left_within_pct": left["within_125_pct"],
        "right_within_pct": right["within_125_pct"],
        "intervals": sum(panel["presented"] - 1 for panel in panels),
        "late": sum(panel["over_125"] for panel in panels),
        "hitches": sum(panel["hitches"] for panel in panels),
        "longest_interval_ms": max(panel["maximum_ms"] for panel in panels),
        "same_pct": round(gap["same_pct"], 4),
        "mean_gap_ms": round(gap["mean_ms"], 5),
        "p99_gap_ms": round(gap["p99_ms"], 5),
        "max_gap_ms": round(gap["maximum_ms"], 5),
        "over_8_ms_pct": round(gap["gaps"]["apart_pct"], 4),
        "longest_hold_ms": round(gap["gaps"]["longest_ms"], 5),
        "unchanged_ms": round(gap["gaps"]["longest_picture_ms"], 5),
        **costs,
    }


def report(root, output):
    players = {}
    for build, stem in EDITIONS.items():
        pins = json.loads((PINS / f"{stem}.json").read_bytes())
        pair = pins["fjord"], pins["Fjord.pack"]
        players[build] = pair
        for crossing, rates in (("cross", [60, 120]), ("return", [120, 60])):
            trial = read_crossing(root / build / crossing, pair)
            if trial["current"] != "virtual" or trial["refresh"] != rates:
                raise ValueError(f"Unexpected {build} crossing")
    if len(set(players.values())) != 2 or len({p[1] for p in players.values()}) != 1:
        raise ValueError("Expected two different players and one pack")
    tables = {
        k: [] for k in ("visits", "panels", "hitches", "minutes", "moments", "pressure")
    }
    for i, name in enumerate(ORDER):
        for build in reversed(players) if i % 2 else players:
            info = {"build": build, "visit": name}
            folder, panels, gap, costs, tracks, hitches = visit(
                root / build, name, players[build]
            )
            tables["visits"].append(dict(info, **summary(panels, gap, costs)))
            for row in pressure(folder, panels, tracks):
                tables["pressure"].append(dict(info, **row))
            for label, data in (("panels", panels), ("hitches", hitches)):
                for row in data:
                    row.pop("visit")
                    row["panel"] += 1
                    tables[label].append(dict(info, **row))
            for side, panel, track in zip(
                ("left", "right"), panels, tracks, strict=True
            ):
                for mode in ("minutes", "moments"):
                    for row in sections(name, side, panel, track, mode):
                        tables[mode].append(dict(info, **row))
            print(build, name, "verified", flush=True)
    output.mkdir()
    for key, data in tables.items():
        fields = None
        if key == "hitches":
            fields = (
                "build",
                "visit",
                "panel",
                "frame",
                "interval_ms",
                "world_s",
                "paths",
                "detail",
                "step_ms",
                "next_ms",
            )
        table(output / f"{key}.csv", data, fields)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "readings", type=Path, help="Unpacked original and current folders"
    )
    parser.add_argument("output", type=Path, help="New folder for the six tables")
    args = parser.parse_args()
    report(args.readings, args.output)
