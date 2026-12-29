"""Check the Passage figures from the two frame surveys and optional film decodes."""

import argparse
import csv
import hashlib
import json
import lzma
import re
import subprocess
from pathlib import Path
from statistics import median, pstdev

HERE = Path(__file__).resolve().parent
CAMERAS = ("Moving", "Shore")
TAKES = ("earlier", "revised")
WEATHER = {"Clearing": (2, 1080, [180, 300, 504]), "Rain": (0, 900, [300, 516, 624])}


def table(name):
    path = HERE / "tables" / (name + ".csv.xz")
    with lzma.open(path, "rt") as f:
        return list(csv.DictReader(f))


def check_digest(value):
    assert re.fullmatch(r"[0-9a-f]{64}", value)


def directions():
    with (HERE / "tables/cuts.csv").open() as stream:
        cuts = list(csv.DictReader(stream))
    assert len(cuts) == 24
    films = set()
    for take, tag in zip(TAKES, ("low-light", "passage"), strict=True):
        root = HERE.parents[1] / "native/evidence/pair"
        player = json.loads((root / f"2026-12-29-{tag}.json").read_bytes())
        for camera in CAMERAS:
            for shot, (start, length, marks) in WEATHER.items():
                scene = json.loads((HERE / f"scenes/{shot}-{camera}.json").read_bytes())
                assert scene["locked"] == (camera == "Shore")
                assert scene["mark"] == ("0:10:12" if start else "0:05:00")
                assert scene["flock"] == 2048 and scene["seed"] == 9801
                assert scene["cue"] == "passage" and scene["moment_s"] == "691"
                assert scene["weather"] == shot.lower()
                assert scene["pack"] == player["Fjord.pack"]
                rows = [
                    r
                    for r in cuts
                    if (r["camera"], r["weather"], r["edition"])
                    == (camera, shot, take.title())
                ]
                assert [int(r["frame"]) for r in rows] == marks
                for r in rows:
                    assert r["revision"] == player["revision"]
                    assert int(r["start"]) == start and int(r["count"]) == length
                    assert int(r["mark"]) * 2 == int(r["frame"]) + start * 60
                    assert (r["flight"] == scene["flight"]) == (take == "revised")
                    for k in ("flight", "sha256", "rgba", "rgb"):
                        check_digest(r[k])
                    films.add(r["sha256"])
                assert len({r["sha256"] for r in rows}) == 1
    assert len(films) == 8


def contour(edge):
    x = [i - 4.5 for i in range(10)]
    slope = sum(i * y for i, y in zip(x, edge, strict=True)) / sum(i * i for i in x)
    return pstdev(y - slope * i for i, y in zip(x, edge, strict=True))


def centres():
    rows = table("edge")
    assert len(rows) == 264
    for seed in ("9801", "12"):
        for camera in CAMERAS:
            common = []
            for take in TAKES:
                group = [
                    r
                    for r in rows
                    if (r["seed"], r["camera"], r["take"]) == (seed, camera, take)
                ]
                assert [int(r["tick"]) for r in group] == list(range(-12, 21))
                common.append([(r["all"], r["visible"], r["centre"]) for r in group])
                for i, r in enumerate(group):
                    edge = [float(r[f"p99_{k}"]) for k in range(1, 11)]
                    gaps = [y - float(r[f"p95_{k}"]) for k, y in enumerate(edge, 1)]
                    assert min(gaps) >= 0
                    assert abs(contour(edge) - float(r["contour"])) < 0.000002
                    assert abs(median(gaps) - float(r["tail"])) < 0.000002
                    assert int(r["all"]) >= int(r["visible"]) >= int(r["low"]) > 1200
                    assert float(r["floor"]) > 0.5
                    if 0 < i < 32:
                        assert 0 < float(r["vertical"]) < 16
                    else:
                        assert not r["vertical"]
                bend, tail = (
                    median(float(r[k]) for r in group) for k in ("contour", "tail")
                )
                assert (bend > 12 and tail > 20) == (take == "revised")
                print(
                    seed,
                    camera,
                    take,
                    round(bend, 2),
                    round(tail, 2),
                    min(int(r["low"]) for r in group),
                )
            assert common[0] == common[1]


def motion():
    rows = table("motion")
    assert len(rows) == 1176
    for take in TAKES:
        group = [r for r in rows if r["take"] == take]
        for seed in (9801, 12, 69, 82, 187, 243, 2234):
            assert [int(r["half"]) for r in group if int(r["seed"]) == seed] == list(
                range(-40, 44)
            )
        for r in group:
            assert 0 < float(r["p95"]) <= float(r["speed"]) < 36
            assert 0 < float(r["p95_acceleration"]) <= float(r["acceleration"]) < 11
            assert int(r["low"]) > 0 and float(r["floor"]) > (
                0.5 if take == "revised" else 0
            )
        print(
            take,
            "peak speed and acceleration",
            *(max(float(r[k]) for r in group) for k in ("speed", "acceleration")),
        )


def visible():
    rows = table("pixels")
    assert len(rows) == 7920
    total = 0
    for weather, (start, count, _) in WEATHER.items():
        for camera in CAMERAS:
            cases = [
                r for r in rows if r["camera"] == camera and r["weather"] == weather
            ]
            assert len(cases) == count * 2
            sample = []
            for n in range(count):
                pair = cases[2 * n : 2 * n + 2]
                for take, row in zip(TAKES, pair, strict=True):
                    assert row["take"] == take and int(row["frame"]) == n
                    edge = [
                        int(row[f"row_{i}"]) for i in range(1, 11) if row[f"row_{i}"]
                    ]
                    assert len(edge) == int(row["strips"])
                    assert all(686 <= y < 956 for y in edge)
                    assert 100 * len(edge) <= int(row["pixels"]) <= 960 * 270
                    if len(edge) == 10:
                        assert abs(contour(edge) - float(row["contour"])) < 0.000001
                    else:
                        assert row["tail"] == row["contour"] == ""
                if 486 <= n + start * 60 <= 726:
                    sample.append([float(row["contour"]) for row in pair])
            assert len(sample) == 241
            improved = sum(b > a for a, b in sample)
            medians = [median(col) for col in zip(*sample, strict=True)]
            assert medians[1] > medians[0]
            print(weather, camera, improved, *(round(v, 2) for v in medians))
            total += improved
    assert total == 916


def decode(path, records):
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-xerror",
        "-loglevel",
        "error",
        "-threads",
        "3",
        "-i",
        path,
        "-filter_threads",
        "1",
        "-vf",
        "scale=in_range=tv:in_color_matrix=bt709:out_range=full,format=rgba",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        for row in records:
            data = process.stdout.read(640 * 360 * 4)
            assert len(data) == 640 * 360 * 4
            assert hashlib.sha256(data).hexdigest() == row["decoded_rgba"]
        assert not process.stdout.read(1) and not process.wait(timeout=30)


def films(check_pixels):
    rows = table("detail")
    assert len(rows) == 480
    for camera in CAMERAS:
        group = [r for r in rows if r["camera"] == camera]
        assert len(group) == 240
        for n, r in enumerate(group):
            assert int(r["frame"]) == n and int(r["launch"]) == n + 504
            for key in ("earlier_rgba", "revised_rgba", "decoded_rgba"):
                check_digest(r[key])
        for take in TAKES:
            scores = [float(r[take]) for r in group]
            assert min(scores) > 32 and median(scores) > 33
        if check_pixels:
            decode(HERE / f"{camera}.mp4", group)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--decode",
        action="store_true",
        help="Check every decoded RGBA frame with FFmpeg",
    )
    args = parser.parse_args()
    directions()
    centres()
    motion()
    visible()
    films(args.decode)
    print("Two cameras, two skies, seven flights and both four-second details checked")


if __name__ == "__main__":
    main()
