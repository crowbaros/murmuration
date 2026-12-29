"""Check the two live films and recompute the opening intervals in this record."""

import csv
import json
import subprocess
import sys
from itertools import pairwise
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "trial"))
from report import cadence, distribution


def rows(name):
    with (HERE / f"{name}.csv").open() as stream:
        return list(csv.DictReader(stream))


def movie(name):
    path = HERE / f"{name}.mp4"
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_packets",
            "-show_streams",
            "-of",
            "json",
            path,
        ],
        timeout=30,
    )
    info = json.loads(probe)
    (video,) = info["streams"]
    assert (video["codec_name"], video["pix_fmt"]) == ("h264", "yuv420p")
    assert (video["width"], video["height"]) == (960, 540)
    assert video["color_range"] == "tv" and video["time_base"] == "1/1000000"
    assert (
        video["color_space"]
        == video["color_primaries"]
        == video["color_transfer"]
        == "bt709"
    )

    data = rows(name)
    assert [int(r["picture"]) for r in data] == list(range(480))
    assert [int(r["submission"]) for r in data] == list(range(2, 482))
    assert len({r["sha256_rgb"] for r in data}) == 480
    times = [int(row["feedback_ns"]) for row in data]
    samples = [int(row["sample_ns"]) for row in data]
    assert times[0] == samples[0] == 0
    diff = max(abs(a - b) for a, b in zip(times, samples, strict=True))
    # Even the worst separation is less than half the closest spacing in
    # either series. Each match is unique in both directions.
    intervals = [b - a for a, b in pairwise(times)]
    assert 2 * diff < min(intervals)
    assert 2 * diff < min(b - a for a, b in pairwise(samples))
    stamps = [(t + 500) // 1000 for t in times]
    assert stamps == [int(r["mp4_us"]) for r in data]
    assert stamps == sorted(int(p["pts"]) for p in info["packets"])
    hashes = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            path,
            "-fps_mode",
            "passthrough",
            "-f",
            "framehash",
            "-",
        ],
        timeout=45,
    )
    frames = [
        line.split(b",")[-1].strip()
        for line in hashes.splitlines()
        if not line.startswith(b"#")
    ]
    assert len(frames) == len(set(frames)) == 480
    print(
        name,
        "maximum difference in ms",
        diff / 1e6,
        "intervals in ms",
        distribution([dt / 1e6 for dt in intervals]),
    )


def opening():
    visits = rows("play")
    frames = rows("frames")
    assert len(visits) == 24 and len(frames) == 4344
    for fps in (30, 60):
        for build in ("1", "2"):
            runs = [r for r in visits if (r["build"], r["fps"]) == (build, str(fps))]
            assert sorted(int(r["round"]) for r in runs) == list(range(1, 7))
            group = []
            for run in runs:
                take = [
                    r
                    for r in frames
                    if all(r[k] == run[k] for k in ("round", "build", "fps"))
                ]
                assert len(take) == int(run["submitted"]) == 4 * fps + 1
                assert all(r["detail"] == "Full" for r in take)
                assert take[0]["status"] == "discarded" and int(run["discarded"]) == 1
                assert all(r["status"] == "presented" for r in take[1:])
                assert len(take[1:]) == int(run["presented"])
                points = [int(r["relative_ns"]) for r in take[1:]]
                assert points[0] == 0
                sample = [
                    (i, (b - a) / 1e6)
                    for i, (a, b) in enumerate(pairwise(points), 3)
                    if b <= 1_200_000_000
                ]
                measured = cadence(sample, fps)
                assert measured["intervals"] == int(run["intervals"])
                assert measured["over_125"] == int(run["outside"])
                for key, value in measured["interval_ms"].items():
                    assert value == float(run[key + "_ms"])
                group.extend(sample)
            print(
                "fps",
                fps,
                "build",
                build,
                "first ms",
                median(float(r["first_ms"]) for r in runs),
                "process CPU ms",
                median(float(r["cpu_ms"]) for r in runs),
            )
            print(cadence(group, fps))


def controls():
    light = rows("light")
    assert len(light) == 78
    for build in ("1", "2", "3"):
        for panel in ("0", "1"):
            levels = [
                int(r["peak"])
                for r in light
                if r["build"] == build and r["panel"] == panel
            ]
            assert len(levels) == 13 and levels == sorted(levels)
            assert levels[0] == (155 if build == "1" else 58)
            assert levels[8:] == [155] * 5
            print("light", build, panel, levels)
    leave = rows("leave")
    assert len(leave) == 16 and all(r["checkpoint"] == "1" for r in leave)
    for trigger in ("first", "blanked"):
        for build in ("1", "2"):
            values = [
                float(r["exit_ms"])
                for r in leave
                if r["build"] == build and r["trigger"] == trigger
            ]
            assert len(values) == 4
            print(trigger, build, "ms", min(values), median(values), max(values))


if __name__ == "__main__":
    controls()
    opening()
    movie("sunset-moving")
    movie("sunset-shore")
