"""Recompute virtual panel pacing and visible gaps from a directory of readings."""

import argparse
import csv
import json
from pathlib import Path

from return_crossing import BIRD, CAP, JOINS, SECONDS, WARMUP, checked_modes, motion
from separation import presented_tracks, separation
from windows import review


def read(folder, name):
    return json.loads((folder / f"{name}.json").read_bytes())


def write(folder, name, rows):
    if not rows:
        return
    with (folder / f"{name}.csv").open("x", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(v, 8) if isinstance(v, float) else v for k, v in row.items()}
            )


def tables(root, output):
    panels, gaps, crossings, hitches = [], [], [], []
    with Path(__file__).with_name("builds.csv").open(newline="") as file:
        builds = {row["schedule"]: row for row in csv.DictReader(file)}
    output.mkdir()
    for folder in sorted(root.glob("??-*")):
        trial = read(folder, "summary")
        modes = checked_modes(trial)
        visit, schedule = folder.name.split("-")
        build = builds[schedule]
        if (
            trial["binary"] != build["player_sha256"]
            or trial["pack"] != build["pack_sha256"]
        ):
            raise ValueError(f"Unexpected player or pack in {folder.name}")
        rates = [f"{hz:g}" for hz in trial["refresh"]]
        info = {
            "visit": visit,
            "schedule": schedule,
            "left_hz": rates[0],
            "right_hz": rates[1] if len(rates) == 2 else "",
        }
        stats = review(
            folder / "windows.csv", modes, CAP, WARMUP, SECONDS, folder / "feedback.csv"
        )
        # JSON turns numeric presentation flags into string keys.
        if json.loads(json.dumps(stats)) != trial["panels"]:
            raise ValueError(f"Panel readings changed in {folder.name}")
        tracks = presented_tracks(folder, modes, WARMUP, SECONDS)
        replay = read(folder, "crossing")
        if replay["motion"] != list(map(motion, tracks)):
            raise ValueError(f"Motion changed in {folder.name}")
        pressure = read(folder, "pressure")
        for i, (screen, pace) in enumerate(zip(stats, replay["motion"], strict=True)):
            p = screen["presentation"]
            skew = p["presentation_skew_ms"] or {}
            panel = dict(**info, panel=i, hz=rates[i])
            panels.append(
                dict(
                    **panel,
                    detail="/".join(screen["detail"]),
                    presented=p["presented"],
                    intervals=p["intervals"],
                    presented_from_shared=p["shared_presentations"],
                    discarded=p["discarded"],
                    submitted_together=screen["shared_frames"],
                    submission_p99_ms=screen["interval_ms"]["p99"],
                    shared_median_skew_ms=skew.get("median", ""),
                    shared_p99_skew_ms=skew.get("p99", ""),
                    fps=p["average_fps"],
                    median_ms=p["interval_ms"]["median"],
                    p95_ms=p["interval_ms"]["p95"],
                    p99_ms=p["interval_ms"]["p99"],
                    max_ms=p["interval_ms"]["maximum"],
                    late=p["over_125"],
                    within_pct=p["within_125_pct"],
                    hitches=len(p["hitches"]),
                    **pace,
                    cpu_some_pct=pressure["cpu_some_us"]
                    / (10000 * pressure["elapsed_s"]),
                )
            )
            hitches.extend({**panel, **h} for h in p["hitches"])
        if len(tracks) != 2:
            continue
        gap = separation(*tracks, threshold_ms=8)
        extra = gap.pop("gaps")
        if gap != replay["separation"]:
            raise ValueError(f"Visible gaps changed in {folder.name}")
        gaps.append(
            dict(
                **info,
                **gap,
                over_8_pct=extra["apart_pct"],
                runs=extra["holds"],
                runs_over_16_ms=extra["over_16ms"],
                longest_over_8_ms=extra["longest_ms"],
                replay_limit=replay.get("unreplayable", ""),
            )
        )
        if "unreplayable" in replay:
            continue
        if replay["bird"] != BIRD or replay["crossings"].keys() != JOINS.keys():
            raise ValueError(f"Unexpected bird or directions in {folder.name}")
        for direction, crossing in replay["crossings"].items():
            crossings.append(
                dict(
                    **info,
                    direction=direction,
                    centre=crossing["centre"],
                    interval_ms=crossing["interval_ms"],
                    world_gap_ms=crossing["world_gap_ms"],
                    gap_px=crossing["gap_px"],
                    step_px=crossing["step_px"],
                    mean_split_px=crossing["mean_split_px"],
                )
            )
    write(output, "panels", panels)
    write(output, "gaps", gaps)
    write(output, "crossings", crossings)
    write(output, "hitches", hitches)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("readings", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    tables(args.readings, args.output)
