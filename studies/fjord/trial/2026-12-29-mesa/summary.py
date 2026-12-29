"""Rebuild the 1080p Mesa tables from numerical readings, without a player."""

import argparse
import csv
import lzma
from collections import Counter
from itertools import groupby, pairwise
from pathlib import Path

from inlet_report import table
from report import cadence, distribution, rows
from screen_report import section_rows
from screen_visit import OPENING

HERE = Path(__file__).resolve().parent
# Recorded on both hosts. Never use the analysis machine's page size or tick rate.
TICKS_PER_SECOND = 100
PAGE_BYTES = 4096


def groups(name):
    with lzma.open(HERE / name, "rt", newline="") as stream:
        for visit, group in groupby(csv.DictReader(stream), lambda r: r["visit"]):
            yield visit, list(group)


def pacing(frames, cap):
    shown = [
        (int(r["submission"]), int(r["relative_ns"]))
        for r in frames
        if r["status"] == "presented"
    ]
    intervals = [(i, (b - a) / 1e6) for (_, a), (i, b) in pairwise(shown)]
    data = cadence(intervals, cap)
    return {
        "intervals": data["intervals"],
        "fps": round(data["average_fps"], 5),
        **{k + "_ms": v for k, v in data["interval_ms"].items()},
        "maximum_submission": max(intervals, key=lambda pair: pair[1])[0],
        "over_budget": data["over_budget"],
        "over_125": data["over_125"],
        "within_125_pct": round(data["within_125_pct"], 4),
        "hitches": len(data["hitches"]),
    }, data["hitches"]


def process(samples, cold):
    # The meter starts at process launch, on a separate clock from presentation.
    begin, end = (0, 12) if cold else (60, 1260)
    if len(samples) <= end or any(
        not i <= float(r["seconds"]) < i + 1 for i, r in enumerate(samples)
    ):
        raise ValueError("Missing or late process sample")
    ticks = [int(r["cpu_ticks"]) for r in samples]
    if any(b < a for a, b in pairwise(ticks)):
        raise ValueError("Process CPU counter went backwards")
    return {
        "cpu_s": (ticks[end] - ticks[begin]) / TICKS_PER_SECOND,
        "max_sampled_rss_mib": max(int(r["rss_pages"]) for r in samples)
        * PAGE_BYTES
        / 2**20,
    }


def costs(window):
    timed = [r for r in window if r["gpu_ms"] != "nan"]
    gpu = [float(r["gpu_ms"]) for r in timed]
    scene = [float(r["scene_ms"]) for r in window]
    medians = {}
    for level in ("Full", "Medium", "Low"):
        samples = [float(r["gpu_ms"]) for r in timed if r["detail"] == level]
        medians[f"{level}_gpu_median_ms"] = (
            distribution(samples)["median"] if samples else ""
        )
    return {
        "gpu_samples": len(gpu),
        **{"gpu_" + k + "_ms": v for k, v in (distribution(gpu) or {}).items()},
        **{"scene_" + k + "_ms": v for k, v in distribution(scene).items()},
        **medians,
    }


def changes(visit, frames):
    first = float(frames[0]["elapsed_ms"])
    detail = target = last_sample = None
    for r in frames:
        # Detail is recorded on every submission. The target is only sampled.
        if r["detail"] == detail and not r["target_ms"]:
            continue
        seconds = round((float(r["elapsed_ms"]) - first) / 1000, 8)
        changed = r["target_ms"] and r["target_ms"] != target
        if r["detail"] != detail or changed:
            yield {
                "visit": visit,
                "submission": r["submission"],
                "since_first_s": seconds,
                "detail": r["detail"],
                "sampled_target_ms": r["target_ms"],
                "previous_target_ms": target if changed else "",
                "previous_sample_s": last_sample if changed else "",
            }
        detail = r["detail"]
        if r["target_ms"]:
            last_sample, target = seconds, r["target_ms"]


def moments(visit, track, cap):
    panel = {"hz": 60, "cap": cap, "duration_s": 1200}
    for title, counts, pct, hitches, longest, end in section_rows(
        track, panel, "moments"
    ):
        late, intervals = counts.split("/")
        yield {
            "visit": visit,
            "section": title,
            "intervals": intervals,
            "over_125": late,
            "within_125_pct": pct,
            "hitches": hitches,
            "maximum_ms": longest,
            "maximum_end_s": end,
        }


def at_two_minutes(track):
    # Inspect the same half minute around the long gaps on both adapters.
    gaps = [
        end - start
        for (start, _), (end, world) in pairwise(track)
        if 120 <= world - OPENING < 150
    ]
    return {
        "intervals_120_to_150_s": len(gaps),
        "over_100_ms_120_to_150_s": sum(ns > 100_000_000 for ns in gaps),
    }


def rebuild(output):
    openings, playback, transitions, sections, hitches = [], [], [], [], []
    streams = (
        rows(HERE / "starts.csv"),
        groups("frames.csv.xz"),
        groups("process.csv.xz"),
    )
    for start, (visit, frames), (name, samples) in zip(*streams, strict=True):
        cold = visit.endswith("-cold-eco")
        cap, flock = (60, 2048) if "-balanced-" in visit else (30, 1024)
        first = float(frames[0]["elapsed_ms"])
        if (
            start["visit"] != visit
            or name != visit
            or len(frames) != int(start["submissions"])
            or int(start["steering"]) != flock
            or frames[0]["target_ms"] != f"{1000 / cap:.5f}"
            or float(start["exit_ms"]) - first < (12_000 if cold else 1_263_000)
            or (not cold and float(frames[-1]["elapsed_ms"]) - first < 1_260_000)
        ):
            raise ValueError(f"Incomplete or mismatched visit: {visit}")
        for i, r in enumerate(frames, 1):
            if (
                int(r["submission"]) != i
                or r["detail"] not in ("Full", "Medium", "Low")
                or bool(r["target_ms"]) != (i == 1 or i % 60 == 0)
                or r["target_ms"] not in ("", "33.33333", f"{1000 / cap:.5f}")
                or (r["status"] == "presented") != bool(r["relative_ns"])
            ):
                raise ValueError(f"Inconsistent submission: {visit} {i}")
        light = [
            r
            for r in frames
            if r["relative_ns"] and int(r["relative_ns"]) <= 1_200_000_000
        ]
        opening, _ = pacing(light, cap)
        openings.append(
            {
                "visit": visit,
                "first_submit_ms": first,
                "first_presented_submission": light[0]["submission"],
                **opening,
            }
        )
        transitions.extend(changes(visit, frames))
        window = (
            frames
            if cold
            else [
                r
                for r in frames
                if first + 60_000 <= float(r["elapsed_ms"]) < first + 1_260_000
            ]
        )
        if any(r["status"] not in ("presented", "discarded") for r in window):
            raise ValueError(f"Unanswered presentation request: {visit}")
        pace, delays = pacing(window, cap)
        if not cold:
            track = [
                (int(r["relative_ns"]), float(r["world_s"]))
                for r in window
                if r["status"] == "presented"
            ]
            sections.extend(moments(visit, track, cap))
            pace.update(at_two_minutes(track))
        worst = frames[pace["maximum_submission"] - 1]
        tiers = Counter(r["detail"] for r in window)
        playback.append(
            {
                "visit": visit,
                "cap": cap,
                "steering": flock,
                "submitted": len(window),
                "discarded": len(window) - pace["intervals"] - 1,
                **pace,
                "maximum_world_s": worst["world_s"],
                "scene_at_maximum_ms": worst["scene_ms"],
                "gpu_at_maximum_ms": worst["gpu_ms"],
                **{k: tiers[k] for k in ("Full", "Medium", "Low")},
                **costs(window),
                **process(samples, cold),
            }
        )
        for delay in delays:
            r = frames[delay["frame"] - 1]
            hitches.append(
                {
                    "visit": visit,
                    **delay,
                    "world_s": r["world_s"],
                    "detail": r["detail"],
                    "scene_ms": r["scene_ms"],
                    "gpu_ms": r["gpu_ms"],
                }
            )
    output.mkdir()
    table(output / "openings.csv", openings)
    table(output / "playback.csv", playback)
    table(output / "changes.csv", transitions)
    table(output / "sections.csv", sections)
    table(output / "hitches.csv", hitches)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    rebuild(cli.parse_args().output)
