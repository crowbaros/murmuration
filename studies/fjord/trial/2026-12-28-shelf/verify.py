"""Check picture coverage, compare Low with Full, and pool the two timing runs."""

import csv
import hashlib
import json
import lzma
import math
import re
import subprocess
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
SIZES = [(1920, 1080), (1920, 1200), (2560, 1440), (3840, 2160)]
CHANGED = [SIZES[1], SIZES[3]]
CAMERAS = ["moving", "shore"]
BUILDS = ["earlier", "current"]
MARKS = [0, 20, 39, 57, 97, 109, 150, 304]
VIEWS = {"climb": 20, "inside": 39, "pass": 96, "shore": 96, "descent": 304}


def size(row):
    return int(row["width"]), int(row["height"])


def pictures():
    expected = set(product(SIZES, CAMERAS, ["full", "medium", "low"], MARKS))
    changed = 0
    with (
        (HERE / "pictures.csv").open() as stream,
        (HERE / "void.csv").open() as other,
    ):
        for row, second_build in zip(
            csv.DictReader(stream), csv.DictReader(other), strict=True
        ):
            for key in ("width", "height", "camera", "detail", "second"):
                assert row[key] == second_build[key]
            assert row["current_rgba"] == second_build["void_rgba"]
            camera, detail, second = row["camera"], row["detail"], int(row["second"])
            expected.remove((size(row), camera, detail, second))
            a, b = row["earlier_rgba"], row["current_rgba"]
            assert all(re.fullmatch(r"[a-f0-9]{64}", key) for key in (a, b))
            cloud = camera == "shore" or second != 0
            assert (a != b) == (size(row) in CHANGED and detail == "low" and cloud)
            changed += a != b
    assert changed == 30 and not expected
    print("192 pictures checked, including 162 identical pairs")


def motion():
    by_frame = {}
    with (HERE / "motion.csv").open() as stream:
        for row in csv.DictReader(stream):
            frame = int(row["frame"])
            key = (size(row), row["camera"], row["build"], frame)
            assert key not in by_frame
            assert (row["change"] == "") == (frame == 0)
            for name in ("contrast", "full_contrast", "error", "change"):
                if name != "change" or frame:
                    assert 0 <= float(row[name]) <= 255
            by_frame[key] = row
    print("Height camera build, mean error, change, contrast and Full contrast")
    for film, camera in product(CHANGED, CAMERAS):
        sets = []
        for build in BUILDS:
            group = [by_frame.pop((film, camera, build, i)) for i in range(60)]
            sets.append(group)
            print(
                film[1],
                camera,
                build,
                *(
                    f"{mean(float(r[k]) for r in group if r[k]):.4f}"
                    for k in ("error", "change", "contrast", "full_contrast")
                ),
            )
        for before, after in zip(*sets, strict=True):
            assert before["full_contrast"] == after["full_contrast"]
            assert float(after["error"]) < float(before["error"])
    assert not by_frame


def joins():
    wanted = set(
        product(
            [
                (1920, 1200, 817),
                (3840, 2160, 1839),
                (11520, 2160, 3840),
                (11520, 2160, 7680),
            ],
            CAMERAS,
            MARKS,
        )
    )
    with (HERE / "panels.csv").open() as stream:
        data = list(csv.DictReader(stream))
    for r in data:
        width, height = size(r)
        wanted.remove(((width, height, int(r["join"])), r["camera"], int(r["second"])))
        assert 0 <= float(r["edge_mean"]) < 0.25
        assert 0 <= int(r["edge_over_5"]) < 16 * height / 1000
        assert 0 <= int(r["edge_peak"]) <= int(r["peak"]) <= 255
    assert not wanted
    print(
        "Join strips",
        len(data),
        "worst mean, peak, pixels above five",
        max(float(r["edge_mean"]) for r in data),
        max(int(r["edge_peak"]) for r in data),
        sum(int(r["edge_over_5"]) for r in data),
    )


def timing():
    cases = [(film, "low", name) for film, name in product(CHANGED, VIEWS)]
    cases.extend(
        [
            (SIZES[0], "low", "pass"),
            (SIZES[2], "low", "pass"),
            (SIZES[3], "full", "pass"),
            (SIZES[3], "medium", "pass"),
        ]
    )
    runs = defaultdict(list)
    with lzma.open(HERE / "timing.csv.xz", "rt") as stream:
        for row in csv.DictReader(stream):
            key = (size(row), row["detail"].lower(), row["pose"], int(row["take"]))
            runs[(*key, row["build"])].append(row)
    print("Height detail view build, GPU and total ms at p50 p95 p99")
    for film, detail, view in cases:
        signature = None
        for build in BUILDS:
            pooled = []
            for take in (1, 2):
                run = runs.pop((film, detail, view, take, build))
                assert len(run) == 180
                states = []
                for i, r in enumerate(run):
                    assert int(r["frame"]) == i
                    assert (
                        abs(float(r["world_s"]) - (990 + VIEWS[view] + i / 60)) < 1e-5
                    )
                    states.append(
                        tuple(r[k] for k in ("paths", "draws", "buffer_w", "buffer_h"))
                    )
                if signature is None:
                    signature = states
                assert signature == states
                pooled.extend(run)
            result = []
            for name in ("gpu_ms", "work_ms"):
                values = sorted(float(r[name]) for r in pooled)
                assert values[0] > 0 and all(map(math.isfinite, values))
                result.extend(
                    f"{values[int((len(values) - 1) * q)]:.3f}"
                    for q in (0.5, 0.95, 0.99)
                )
            print(film[1], detail, view, build, *result)
    assert not runs


def films():
    for camera in CAMERAS:
        path = HERE / (camera.title() + ".mp4")
        info = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-count_frames",
                "-show_streams",
                "-of",
                "json",
                path,
            ]
        )
        (video,) = json.loads(info)["streams"]
        assert (video["width"], video["height"]) == (1152, 768)
        assert video["codec_name"] == "h264" and video["pix_fmt"] == "yuv420p"
        assert video["avg_frame_rate"] == "60/1" and video["nb_read_frames"] == "240"
        assert video["color_range"] == "tv"
        assert all(
            video[k] == "bt709"
            for k in ("color_primaries", "color_space", "color_transfer")
        )
        print(camera, "240 frames decoded")


if __name__ == "__main__":
    for entry in (HERE / "SHA256SUMS").read_text().splitlines():
        expected, name = entry.split("  ", 1)
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected
    pictures()
    motion()
    joins()
    timing()
    films()
