"""Check the saved Fjord water measurements and print serial timing percentiles."""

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

HERE = Path(__file__).resolve().parent
LENGTHS = {"Inlet": 10, "Sunset": 7, "Moonlight": 7, "Cove": 7, "Crosswind": 13}
CAMERAS = ("Moving", "Shore")
BUILDS = ("Previous", "Current")
RESOLUTIONS = ((816, 459), (1920, 1080), (3840, 2160))
STARTS = {"Inlet": 383666, "Cove": 28962, "Crosswind": 383655, "Shore": 383666}


def read(filename):
    with (HERE / filename).open() as source:
        return list(csv.DictReader(source))


def digest(value):
    assert re.fullmatch("[0-9a-f]{64}", value), value


def number(value):
    x = float(value)
    assert math.isfinite(x) and x >= 0
    return x


def spectra():
    views = set(LENGTHS) | {"Moon", "Bank", "Descent", "Wind"}
    for build in BUILDS:
        data = read(f"{build.lower()}/samples.csv")
        bins = read(f"{build.lower()}/power.csv")
        expected = set(product(views, ("moving", "shore"), RESOLUTIONS))
        for row, wave in zip(data, bins, strict=True):
            for key in ("view", "camera", "width", "height"):
                assert row[key] == wave.pop(key)
            size = int(row["width"]), int(row["height"])
            expected.remove((row["view"], row["camera"], size))
            assert row["samples"] == "240"
            digest(row["rgba"])
            for name in ("mean", "across", "along", "peak", "step60", "step30", "half"):
                assert number(row[name]) <= 255
            assert len(wave) == 121
            power = [number(wave[str(i)]) for i in range(121)]
            for hz in (3, 15, 30):
                rms = math.sqrt(sum(power[hz + 1 :]))
                assert abs(number(row[f"above{hz}"]) - rms) < 5.1e-7
        assert not expected


def group(filename, first):
    groups = defaultdict(list)
    for row in read(filename):
        groups[row[first], row["camera"], row["build"]].append(row)
    return groups


def films():
    takes = group("takes.csv", "film")
    parts = group("seconds.csv", "film")
    fast = group("fast.csv", "scene")
    frames = group("frames.csv", "scene")
    for key in product(LENGTHS, CAMERAS, BUILDS):
        name, _, _ = key
        (take,) = takes.pop(key)
        seconds = parts.pop(key)
        assert int(take["frames"]) == LENGTHS[name] * 60
        assert [int(s["second"]) for s in seconds] == list(range(LENGTHS[name]))
        digest(take["rgba"])
        assert number(take["sky_peak"]) <= 2
        for row in [take, *seconds]:
            for k in ("mean", "spread", "crest", "step", "midpoint", "span"):
                assert number(row[k]) <= 255
            assert number(row["high"]) >= number(row["p95"])
            assert 0 < int(row["sharpest"]) < (int(row.get("frames", 60)) - 1)
        mean = sum(float(s["mean"]) for s in seconds) / len(seconds)
        assert abs(mean - float(take["mean"])) < 0.001
        if name not in ("Inlet", "Crosswind"):
            continue
        skip, count, start = (120, 2, 66) if name == "Inlet" else (270, 4, 56.5)
        raw = fast.pop(key)
        assert len({s["rgba"] for s in raw}) == 1
        digest(raw[0]["rgba"])
        for i, row in zip(range(count), raw, strict=True):
            assert int(row["second"]) == i and float(row["start"]) == start
            for k in ("x", "y", "width", "height", "pitch"):
                assert take[k] == row[k]
            assert (
                number(row["above30"])
                <= number(row["above15"])
                <= number(row["above3"])
            )
        for j, pair in zip(range(count * 60), frames.pop(key), strict=True):
            assert int(pair["frame60"]) == j + skip and int(pair["frame240"]) == 4 * j
            digest(pair["sample"])
            assert pair["reference"] == pair["sample"]
            assert int(pair["peak"]) == int(pair["changed"]) == 0
    assert not (takes or parts or fast or frames)


def scenes():
    keys = set(product(LENGTHS, CAMERAS))
    hashes = set()
    for row in read("marks.csv"):
        film, camera = row["film"], row["camera"]
        keys.remove((film, camera))
        opening = json.loads((HERE / "scenes" / f"{film}-{camera}.json").read_bytes())
        assert opening["mark"] == row["mark"]
        assert opening["locked"] == (camera == "Shore")
        assert opening["seed"] == 9801 and opening["flock"] == 2048
        assert opening["weather"] == "changing"
        assert opening["natural"] == (film not in ("Cove", "Crosswind"))
        assert opening["cue"] == (None if opening["natural"] else film.lower())
        hashes.add((opening["pack"], opening["flight"]))
        m, s, f = map(int, row["mark"].split(":"))
        start = dict(zip(LENGTHS, [64, 0, 33, 19, 52], strict=True))[film]
        assert int(row["frame60"]) == 60 * (60 * m + s - start) + 2 * f
        assert 0 <= int(row["frame60"]) < 60 * LENGTHS[film]
        digest(row["source"])
        assert row["source"] == row["host"] == row["void"]
    assert not keys and len(hashes) == 1
    for value in hashes.pop():
        digest(value)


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
        assert (video["width"], video["height"]) == (960, 672)
        assert (video["codec_name"], video["pix_fmt"]) == ("h264", "yuv420p")
        assert video["avg_frame_rate"] == "60/1" and video["color_range"] == "tv"
        for k in ("color_space", "color_transfer", "color_primaries"):
            assert video[k] == "bt709"
        args = ["ffmpeg", "-v", "error", "-xerror", "-i", film, "-f", "framemd5", "-"]
        lines = subprocess.check_output(args, text=True).splitlines()
        assert len([s for s in lines if s and s[0] != "#"]) == 360


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O so all evidence checks are enabled.")
    for entry in (HERE / "SHA256SUMS").read_text().splitlines():
        expected, name = entry.split("  ")
        with (HERE / name).open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == expected, name
    spectra()
    films()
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
