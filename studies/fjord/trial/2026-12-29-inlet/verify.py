"""Reconcile the six cuts, the paired low turns and every decoded review picture."""

import argparse
import csv
import hashlib
import json
import lzma
import math
import re
import subprocess
from itertools import product
from statistics import mean, median

from watch import HERE, PASSAGE, cuts

CAMERAS = ("Moving", "Shore")
EDITS = ("earlier", "revised")
VERSIONS = {
    "Inlet": "2026-12-28-sound",
    "Ridge": "2026-12-28-water",
    "Dusk": "2026-12-28-water",
    "Waterfall": "2026-12-28-water",
    "Sunset": "2026-12-28-shelf",
    "Return": "2026-12-29-descent",
}
REVISED = "2026-12-29-low-light"


def table(name):
    path = HERE / "tables" / name
    with lzma.open(path, "rt") if path.suffix == ".xz" else path.open() as f:
        return list(csv.DictReader(f))


def build(name):
    path = HERE.parents[1] / "native/evidence/pair" / f"{name}.json"
    return json.loads(path.read_bytes())


def select(rows, **keys):
    return [r for r in rows if all(r[k] == v for k, v in keys.items())]


def digest(value):
    assert re.fullmatch("[0-9a-f]{64}", value)


def directions():
    rows = table("cuts.csv")
    assert len(rows) == 24
    current = build(REVISED)
    times = []
    for cut in cuts():
        shot = cut["scene"]
        first = cut["first"]
        at = cut["start"]
        count = cut["end"] - at
        mark = first + (cut["mark"] - at) // 60
        assert at == len(times) and at < cut["mark"] < cut["end"]
        times.extend([shot] * count)
        for camera in CAMERAS:
            scene = json.loads((HERE / "scenes" / f"{shot}-{camera}.json").read_bytes())
            assert scene["mark"] == f"{mark // 60}:{mark % 60:02}:00"
            assert scene["locked"] == (camera == "Shore")
            assert scene["flock"] == 2048 and scene["seed"] == 9801
            divide = shot in ("Ridge", "Sunset")
            assert scene["cue"] == ("divide" if divide else None)
            assert scene["natural"] != divide
            assert scene["weather"] == ("clearing" if shot == "Return" else "changing")
            if shot == "Return":
                assert scene["calendar"] and scene["season"] == "spring"
            assert scene["pack"] == current["Fjord.pack"]
            for edition in EDITS:
                (row,) = select(rows, shot=shot, camera=camera, edition=edition)
                player = current if edition == "revised" else build(VERSIONS[shot])
                assert player["Fjord.pack"] == scene["pack"]
                assert player["revision"] == row["revision"]
                assert [int(row[k]) for k in ("at", "count", "first", "mark")] == [
                    at,
                    count,
                    first,
                    mark,
                ]
                trim = 300 if shot == "Sunset" else 0
                assert int(row["source_start"]) == trim
                assert int(row["source_count"]) == (1080 if trim else count)
                assert 0 <= int(row["row"]) <= 540
                for field in ("sha256", "mark_sha256", "mark_rgb"):
                    digest(row[field])
    assert len(times) == 3600
    print("Six cuts and twelve scene marks agree across editions")
    return times


def replays():
    """The Sunset take starts five seconds before the first frame used in the film."""
    takes = table("replay.csv")
    cuts_from_film = [r for r in table("cuts.csv") if r["edition"] == "revised"]
    assert len(takes) == len(cuts_from_film) == 12
    for suffix in ("", "-void"):
        player = build("2026-12-29-passage" + suffix)
        assert player["revision"] == PASSAGE
        assert player["Fjord.pack"] == build(REVISED)["Fjord.pack"]
    # Studio's Divide and Spring thaw identify all twelve scenes.
    variants = {}
    for cut, replay in zip(cuts_from_film, takes, strict=True):
        shot, camera = cut["shot"], cut["camera"]
        assert (replay["shot"], replay["camera"]) == (shot, camera)
        assert replay["revision"] == PASSAGE
        assert replay["frames"] == cut["source_count"]
        assert 60 * int(replay["first"]) + int(cut["source_start"]) == 60 * int(
            cut["first"]
        )
        assert replay["rgba"] == cut["sha256"]
        name = f"{shot}-{camera}.json"
        original = json.loads((HERE / "scenes" / name).read_bytes())
        data = (HERE / "scenes/passage" / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == replay["scene"]
        new = json.loads(data)
        digest(new["flight"])
        assert new["flight"] != original["flight"]
        assert new == dict(original, flight=new["flight"])
        pair = original["flight"], new["flight"]
        assert variants.setdefault(shot == "Return", pair) == pair
    assert len(set(variants.values())) == 2
    print("Twelve matching replays and their complete source takes")


def water_cloud():
    water = table("water.csv.xz")
    cloud = table("cloud.csv")
    assert len(water) == 2392 and len(cloud) == 124
    for camera in CAMERAS:
        values = []
        bands = []
        for edition in EDITS:
            series = select(water, camera=camera, edition=edition)
            assert [int(r["frame"]) for r in series] == list(range(1, 599))
            sample = [float(r["midpoint"]) for r in series]
            assert all(math.isfinite(n) and n >= 0 for n in sample)
            values.append(mean(sample))
            groups = select(cloud, camera=camera, edition=edition)
            assert [int(r["start60"]) for r in groups] == [*range(0, 480, 16), 180]
            bands.append(groups)
        print(camera, "water midpoint", *(round(x, 5) for x in values))
        for field in ("grain", "band", "change"):
            before, after = ([float(r[field]) for r in group] for group in bands)
            assert all(0 < b < a for a, b in zip(before, after, strict=True))
            print(
                camera,
                field,
                "median of 30 groups",
                round(median(before[:-1]), 4),
                round(median(after[:-1]), 4),
            )


def turns():
    rows = table("steps.csv.xz")
    assert len(rows) == 8640
    for source, shot, camera in product(
        ("input", "decoded"), ("Dusk", "Waterfall"), CAMERAS
    ):
        statistics = []
        for edition in EDITS:
            sample = select(
                rows, recording=source, shot=shot, camera=camera, edition=edition
            )
            assert [int(r["frame"]) for r in sample] == list(range(540))
            top = 332 if (shot, camera) == ("Dusk", "Moving") else 540
            if source == "input":
                top = 0
            for r in sample:
                for k in ("paired_row", "row"):
                    assert top <= int(r[k]) < top + (540 if top else 1080) - 4
                assert 0 <= int(r["paired_columns"]) <= int(r["columns"]) <= 1920
            counts = [int(r["paired_columns"]) for r in sample]
            statistics.append(
                (
                    median(counts),
                    max(counts),
                    counts[240],
                    sum(n >= 240 for n in counts),
                )
            )
        earlier, revised = statistics
        assert all(a > b for a, b in zip(earlier, revised, strict=True))
        assert revised[-1] == 0
        print(source, shot, camera, "median, peak, mark, frames at 240+", *statistics)


def decode(path, rows):
    command = [
        "ffmpeg",
        "-nostdin",
        "-xerror",
        "-loglevel",
        "error",
        "-threads",
        "2",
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
    with subprocess.Popen(command, stdout=subprocess.PIPE) as movie:
        for row in rows:
            data = movie.stdout.read(960 * 540 * 4)
            assert len(data) == 960 * 540 * 4
            assert hashlib.sha256(data).hexdigest() == row["decoded"], row["frame"]
        assert not movie.stdout.read(1)
        assert movie.wait(timeout=30) == 0


def pictures(times, exact):
    frames = table("pictures.csv.xz")
    movies = table("prints.csv")
    assert len(frames) == 7200 and len(movies) == 10
    for row in movies:
        digest(row["sha256"])
        assert row["frames"] == "3600"
        assert 30 < float(row["minimum"]) <= float(row["median"])
    for camera in CAMERAS:
        rows = select(frames, camera=camera)
        assert [int(r["frame"]) for r in rows] == list(range(3600))
        assert [r["shot"] for r in rows] == times
        for row in rows:
            digest(row["source"])
            digest(row["decoded"])
        path = HERE / f"{camera}.mp4"
        (result,) = select(movies, recording="review", file=path.name)
        assert int(result["bytes"]) == path.stat().st_size
        with path.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == result["sha256"]
        psnr = [float(r["psnr"]) for r in rows]
        assert (min(psnr), median(psnr)) == (
            float(result["minimum"]),
            float(result["median"]),
        )
        if exact:
            decode(path, rows)
        print(
            camera,
            len(rows),
            "frames, minimum and median PSNR",
            min(psnr),
            median(psnr),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--decode", action="store_true", help="Compare FFmpeg RGBA output byte for byte"
    )
    args = parser.parse_args()
    water_cloud()
    turns()
    pictures(directions(), args.decode)
    replays()
