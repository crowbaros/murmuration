"""Check the saved cloud and flock measurements and print serial timing percentiles."""

import csv
import hashlib
import json
import lzma
import math
import re
import subprocess
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
FLIGHTS = {
    "Ridge": (990, 94, 97),
    "Glacier": (990, 107, 109),
    "Dusk": (10776, 8, 12),
    "Waterfall": (383600, 308, 312),
    "Cape": (84584, 8, 12),
    "Turn": (37992, 8, 12),
}
CAMERAS = ("Moving", "Shore")
BUILDS = ("Previous", "Current")
STARTS = {
    "Climb": 1010,
    "Mist": 1029,
    "Ridge": 1086,
    "Descent": 1294,
    "Shore": 1086,
    "Dusk": 10786,
    "Waterfall": 383910,
}


def read(filename):
    with (HERE / filename).open() as source:
        return list(csv.DictReader(source))


def digest(value):
    assert re.fullmatch("[0-9a-f]{64}", value), value


def number(value):
    x = float(value)
    assert math.isfinite(x) and x >= 0
    return x


def clouds():
    seconds = [21, 34, 42, 57, 72, 83, 97, 109, 150, 215, 240, 263, 279, 293, 307]
    expected = set(product(seconds, CAMERAS))
    high = []
    columns = ("all_rms", "inside_rms", "edge_rms", "grain_rms", "bands_rms")
    sets = [read(f"{name.lower()}/clouds.csv") for name in BUILDS]
    for a, b in zip(*sets, strict=True):
        key = int(a["second"]), a["camera"]
        expected.remove(key)
        for k in ("second", "camera", "visible", "interior"):
            assert a[k] == b[k]
        visible, inside = int(a["visible"]), int(a["interior"])
        assert 0 < inside <= visible <= 1920 * 1080
        for row in (a, b):
            assert (row["edge_rms"] == "") == (inside == visible)
            total, inner, edge = (number(row[c] or 0) for c in columns[:3])
            pooled = math.sqrt(
                (inner**2 * inside + edge**2 * (visible - inside)) / visible
            )
            assert abs(pooled - total) < 0.00011
            assert 0 < number(row["grain_rms"]) <= 255
            assert 0 < number(row["bands_rms"]) <= 255
        if number(a["all_rms"]) <= number(b["all_rms"]):
            high.append(key)
    assert not expected and high == [(57, "Moving")]
    print("Mean per view", *columns)
    for label, data in zip(BUILDS, sets, strict=True):
        print(
            label,
            *[
                round(mean(number(row[k]) for row in data if row[k]), 4)
                for k in columns
            ],
        )


def motion():
    expected = {}
    for name, start, n in (
        ("fringe", 55, 240),
        ("rain", 15, 120),
        ("return", 140, 120),
    ):
        expected[name] = [start + i / 60 for i in range(n + 1)]
    expected["seeds"] = [
        1,
        2,
        4,
        5,
        13,
        47,
        83,
        142,
        571,
        1137,
        816,
        77018,
        1337,
        365,
        5712,
    ]
    for label in BUILDS:
        runs = defaultdict(list)
        for row in read(f"{label.lower()}/motion.csv"):
            runs[row["view"]].append(row)
        for name, marks in expected.items():
            rows = runs.pop(name)
            assert [number(r["second_or_seed"]) for r in rows] == marks
            assert rows[0]["change"] == ""
            errors = [number(r["error"]) for r in rows]
            if name == "seeds":
                assert not any(r["change"] for r in rows)
                print(label, name, round(mean(errors), 4))
                continue
            changes = [number(r["change"]) for r in rows[1:]]
            print(label, name, round(mean(errors), 4), round(mean(changes), 4))
        assert not runs


def crossings():
    expected = set(
        product(
            [
                (383600, 44),
                (7632, 50),
                (383600, 312),
                (10776, 12),
                (37992, 12),
                (30048, 12),
                (84584, 12),
                (95, 516),
            ],
            CAMERAS,
        )
    )
    styles = set()
    for a, b in zip(
        read("previous/crossings.csv"), read("current/crossings.csv"), strict=True
    ):
        key = (int(a["moment"]), int(a["second"])), a["camera"]
        expected.remove(key)
        styles.add(int(a["style"]))
        for k in ("moment", "second", "camera", "style", "birds", "in_view"):
            assert a[k] == b[k]
        for row in (a, b):
            assert 0 < int(row["pair"]) <= int(row["peak_pair"]) <= int(row["birds"])
            assert (
                0 < int(row["fewest_low"]) <= int(row["in_view"]) <= int(row["birds"])
            )
            assert number(row["min_m"]) > 0
            assert 0 < number(row["speed_m_s"]) < 14
            assert 0 < number(row["accel_m_s2"]) < 13
        assert int(b["peak_pair"]) < int(a["peak_pair"])
        assert number(b["min_m"]) > 6.2
        assert int(b["fewest_low"]) >= 0.90 * int(a["fewest_low"])
    assert not expected and styles == set(range(6))


def day():
    sets = []
    for label in BUILDS:
        with lzma.open(HERE / label.lower() / "day.csv.xz", "rt") as f:
            data = list(csv.DictReader(f))
        assert len(data) == 6792
        assert len({r["second"] for r in data}) == 6080
        assert len({(r["second"], r["band"]) for r in data}) == len(data)
        for row in data:
            assert int(row["second"]) in range(0, 86400, 4)
            assert int(row["style"]) in range(6)
            assert (
                0
                < int(row["pair"])
                <= int(row["near"])
                <= int(row["in_view"])
                <= int(row["birds"])
            )
            assert int(row["birds"]) > 500
            assert 0 <= int(row["below_6_2m"]) <= int(row["near"])
            assert number(row["min_m"]) > 0
        peaks = sorted(int(r["pair"]) for r in data)
        print(
            label,
            "day",
            sum(int(r["near"]) for r in data),
            "p50/95/99/max",
            *(peaks[(len(peaks) - 1) * q // 100] for q in (50, 95, 99, 100)),
            "at least 1000",
            sum(x >= 1000 for x in peaks),
        )
        sets.append(data)
    for a, b in zip(*sets, strict=True):
        for k in ("second", "band", "style", "birds", "in_view"):
            assert a[k] == b[k]
        assert int(b["below_6_2m"]) == 0


def scenes():
    pair = HERE.parents[1] / "native/evidence/pair"
    pin = "2026-12-28-ridge"
    host = json.loads((pair / f"{pin}.json").read_bytes())
    edition = pair / f"{pin}-void.json"
    void = json.loads(edition.read_bytes())
    files = {
        name: sha
        for sha, name in (
            line.split("  ")
            for line in (pair / f"{pin}-void.sha256").read_text().splitlines()
        )
    }
    assert files["edition.json"] == hashlib.sha256(edition.read_bytes()).hexdigest()
    assert files["fjord"] == void["fjord"] != host["fjord"]
    for k in ("Fjord.pack", "Cargo.lock"):
        assert host[k] == void[k] == files[k]
    assert host["revision"] == void["revision"]
    keys = set(product(FLIGHTS, CAMERAS))
    flights = set()
    for row in read("marks.csv"):
        film, camera = row["film"], row["camera"]
        keys.remove((film, camera))
        moment, start, mark = FLIGHTS[film]
        scene = json.loads((HERE / "scenes" / f"{film}-{camera}.json").read_bytes())
        assert scene["world"] == "murmuration.fjord" and scene["version"] == 2
        assert scene["moment_s"] == str(moment)
        assert scene["mark"] == row["mark"] == f"{mark // 60}:{mark % 60:02}:00"
        assert int(row["frame60"]) == (mark - start) * 60
        assert (
            scene["locked"] == (camera == "Shore")
            and not scene["gentle"]
            and not scene["dim"]
        )
        assert scene["pack"] == host["Fjord.pack"]
        assert (
            scene["seed"] == 9801
            and scene["weather"] == "changing"
            and scene["flock"] == 2048
        )
        assert scene["natural"] == (moment != 990)
        assert scene["cue"] == (None if scene["natural"] else "divide")
        flights.add(scene["flight"])
        digest(row["source"])
        assert row["source"] == row["host"] == row["void"]
    assert not keys and len(flights) == 1
    digest(flights.pop())


def timings():
    runs = defaultdict(list)
    with lzma.open(HERE / "timing.csv.xz", "rt") as source:
        for row in csv.DictReader(source):
            key = int(row["width"]), row["scene"], row["build"], int(row["take"])
            runs[key].append(row)
    columns = ("plan_ms", "gpu_ms", "work_ms")
    print(
        "width,scene,build,"
        + ",".join(f"{k}_p{p}" for k in columns for p in (50, 95, 99))
    )
    for width, scene in product((1920, 3840), STARTS):
        signatures = set()
        for build in BUILDS:
            combined = []
            for repeat in (1, 2):
                rows = runs.pop((width, scene, build, repeat))
                previous = 0
                for i, row in zip(range(180), rows, strict=True):
                    assert int(row["frame"]) == i
                    assert abs(float(row["world_s"]) - STARTS[scene] - i / 60) < 1e-6
                    assert int(row["buffer_w"]) == width
                    assert int(row["buffer_h"]) == width * 9 // 16
                    assert row["detail"] == "Full"
                    now = number(row["elapsed_ms"])
                    assert abs(now - previous - number(row["interval_ms"])) < 0.00002
                    previous = now
                signatures.add(tuple((r["paths"], r["draws"]) for r in rows))
                combined.extend(rows)
            line = [str(width), scene, build]
            for key in columns:
                values = sorted(number(r[key]) for r in combined)
                for p in (50, 95, 99):
                    line.append(f"{values[(len(values) - 1) * p // 100]:.3f}")
            print(",".join(line))
        assert len(signatures) == 1
    assert not runs


def decode():
    for camera in CAMERAS:
        film = HERE / f"{camera}.mp4"
        args = ["ffprobe", "-v", "error", "-show_streams", "-of", "json", film]
        (video,) = json.loads(subprocess.check_output(args))["streams"]
        assert (video["width"], video["height"]) == (896, 608)
        assert (video["codec_name"], video["pix_fmt"]) == ("h264", "yuv420p")
        assert video["avg_frame_rate"] == "60/1" and video["color_range"] == "tv"
        for k in ("color_space", "color_transfer", "color_primaries"):
            assert video[k] == "bt709"
        args = ["ffmpeg", "-v", "error", "-xerror", "-i", film, "-f", "framemd5", "-"]
        lines = subprocess.check_output(args, text=True).splitlines()
        assert len([s for s in lines if s and s[0] != "#"]) == 420


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O so all evidence checks are enabled.")
    for entry in (HERE / "SHA256SUMS").read_text().splitlines():
        expected, name = entry.split("  ")
        with (HERE / name).open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == expected, name
    clouds()
    motion()
    crossings()
    day()
    scenes()
    decode()
    reference = json.loads((HERE / "reference.json").read_bytes())
    assert len(reference) == 19
    for item in reference.values():
        assert number(item["mean"]) < 0.31 and number(item["over_12"]) < 0.002
        assert number(item["seam_mean"]) < 0.0012 and number(item["seam_peak"]) <= 4
    over = sum(number(item["pair_over_5"]) for item in reference.values())
    # One unpaired pixel in Gaze, outside the 16-column strip at the join.
    assert math.isclose(over * 1920 * 1080, 1)
    assert reference["gaze"]["pair_over_5"] == over
    assert reference["gaze"]["seam_peak"] == 0
    timings()
