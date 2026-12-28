"""Read the submitted times, pictures and matched clips of the live rewind trial."""

import csv
import hashlib
import json
import lzma
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAIRS = HERE.parents[1] / "native/evidence/pair"
OPENING = 165900
FPS = 30


def read(path):
    with path.open() as source:
        return list(csv.DictReader(source))


def frame(mark):
    minutes, seconds, frames = map(int, mark.split(":"))
    assert 0 <= minutes < 20 and 0 <= seconds < 60 and 0 <= frames < FPS
    return FPS * (60 * minutes + seconds) + frames


def clocks(data):
    """Separate motion from deliberate stepping at the highest world time."""
    visit = data["visit"]
    pause = float(data["pause_s"])
    stall = int(data["stall_ms"])
    panels = [[], []]
    with lzma.open(HERE / f"{visit}.csv.xz", "rt") as source:
        for row in csv.DictReader(source):
            panel = int(row["panel"])
            assert panel in (0, 1)
            log = panels[panel]
            assert int(row["frame"]) == len(log) + 1
            assert (int(row["width"]), int(row["height"])) == (1920, 1080)
            assert row["detail"] in ("Full", "Medium", "Low")
            elapsed = float(row["elapsed_ms"])
            interval = float(row["interval_ms"])
            world = float(row["world_s"]) - OPENING
            assert elapsed > 0 and math.isfinite(world)
            if log:
                assert interval > 0 and abs(elapsed - log[-1][0] - interval) < 0.00002
            else:
                assert interval == 0
            log.append((elapsed, interval, world, row["detail"]))

    for i, log in enumerate(panels):
        world = [r[2] for r in log]
        peak = world.index(max(world))
        assert abs(world[peak] - pause) < 1
        # The same window as late_picture.check_times for the controlled stop.
        # In a long visit, take the widest interval through the initial pause.
        gap = max(
            (
                j
                for j in range(1, peak + 1)
                if world[j] > world[j - 1]
                and (
                    not stall
                    or (world[j - 1] < pause / 2 + 0.25 and world[j] > pause / 2 - 0.25)
                )
            ),
            key=lambda j: log[j][1],
        )
        assert log[gap][1] >= stall - 1
        if data["mark"]:
            start = frame(data["mark"])
            rewind = [t for t, _ in groupby(world[peak:])]
            expected = list(range(start + FPS, start - 1, -1))
            if data["outcome"] == "incomplete":
                expected = [start + FPS, start + FPS - 1, start]
            for moment, n in zip(rewind, expected, strict=True):
                assert abs(moment - n / FPS) < 1e-8
            if visit.startswith("sound-"):
                assert all(r[3] == "Full" for r in log[peak:])
        else:
            assert world[peak] == world[-1]
        yield {
            "visit": visit,
            "panel": i,
            "submissions": len(log),
            "gap_end_elapsed_ms": f"{log[gap][0]:.5f}",
            "gap_ms": f"{log[gap][1]:.5f}",
            "advance_ms": f"{1000 * (world[gap] - world[gap - 1]):.5f}",
            "pause_world_offset_s": f"{world[peak]:.9f}",
            "pause_detail": log[peak][3],
            "medium": sum(r[3] == "Medium" for r in log),
            "low": sum(r[3] == "Low" for r in log),
        }


def verify(data, pictures):
    visit = data["visit"]
    edition, build, camera, wait, *extra = visit.split("-")
    prefix = "2026-12-28-" + edition + ("-void" if build == "void" else "")
    pair = json.loads((PAIRS / f"{prefix}.json").read_bytes())
    assert data["player_sha256"] == pair["fjord"]
    assert data["pack_sha256"] == pair["Fjord.pack"]
    assert camera == data["view"]
    assert int(data["stall_ms"]) == (0 if wait == "live" else int(wait))
    result = data["outcome"]
    assert result in ("replay", "incomplete", "png")
    assert bool(extra) == (result == "incomplete")
    assert bool(data["scene_sha256"]) == (result == "replay")
    assert (data["mirror_rgb_sha256"] == data["f12_rgb_sha256"]) == (not extra)
    for key, value in data.items():
        if key.endswith("_sha256") and value:
            assert re.fullmatch("[0-9a-f]{64}", value)
    if result == "png":
        assert not data["mark"] and not pictures
        assert not data["clip_rgba_sha256"] and not data["mp4_sha256"]
        assert data["paused_rgb_sha256"] == data["mirror_rgb_sha256"]
        return
    start = frame(data["mark"])
    assert data["paused_rgb_sha256"] != data["mirror_rgb_sha256"]
    assert data["clip_rgba_sha256"] and data["mp4_sha256"]
    assert data["f12_rgba_sha256"] == data["same_rgba_sha256"]
    assert (
        data["other_rgba_sha256"]
        and data["other_rgba_sha256"] != data["same_rgba_sha256"]
    )
    assert pictures[0]["rgba_sha256"] == data["f12_rgba_sha256"]
    assert [int(p["flight_frame"]) for p in pictures] == list(range(start, start + FPS))
    assert len({p["rgba_sha256"] for p in pictures}) == FPS
    if wait == "live":
        for p in pictures:
            error = float(p["mse"])
            nearest = min(float(p["mse_earlier"]), float(p["mse_later"]))
            status = (
                "tie"
                if error == nearest
                else ("nearer" if error < nearest else "farther")
            )
            assert p["match"] == status
            psnr = 10 * math.log10(255**2 / error) if error else math.inf
            assert math.isclose(psnr, float(p["psnr_db"]))
        assert len({p["clip_y_sha256"] for p in pictures}) == FPS
        equal = sum(float(p["mse"]) == 0 for p in pictures)
        worst = min(float(p["psnr_db"]) for p in pictures)
        nearer = sum(p["match"] == "nearer" for p in pictures)
        print(
            f"{visit} · {data['mark']} · {equal} identical Y · {nearer} nearer · lowest {worst:.2f} dB"
        )
    else:
        assert not any(p["clip_y_sha256"] for p in pictures)


def continuous(visits, shots):
    """The 31st comparison is the original RGB pause. The other 30 use RGBA."""
    pair = json.loads((PAIRS / "2026-12-28-sound.json").read_bytes())
    groups = defaultdict(list)
    for row in read(HERE / "continuous.csv"):
        groups[row["visit"]].append(row)
    matches = differences = 0
    for data in visits:
        name = data["visit"]
        if data["outcome"] != "replay":
            assert name not in groups
            continue
        rows = groups.pop(name)
        first = frame(data["mark"])
        assert len(rows) == FPS + 1
        for index, row in enumerate(rows):
            assert row["view"] == data["view"] and row["mark"] == data["mark"]
            assert int(row["frame"]) == first + index
            assert row["reference_player"] == pair["fjord"]
            assert row["live_player"] == data["player_sha256"]
            if index == FPS:
                assert row["source"] == "pause"
                assert row["live_sha256"] == data["paused_rgb_sha256"]
            else:
                assert row["source"] == "clip"
                assert row["live_sha256"] == shots[name][index]["rgba_sha256"]
            assert re.fullmatch("[a-f0-9]{64}", row["reference_sha256"])
            changed, peak, alpha = (
                int(row[k]) for k in ("changed_pixels", "peak_rgb", "changed_alpha")
            )
            assert 0 <= alpha <= changed <= 1920 * 1080 and 0 <= peak <= 255
            assert (changed == 0) == (peak == alpha == 0)
            assert (row["reference_sha256"] == row["live_sha256"]) == (changed == 0)
            if changed:
                differences += 1
                print(f"{name} · {first + index} · {changed} pixels · peak {peak}")
            else:
                matches += 1
    assert not groups
    print(f"{matches} matched the continuous recordings, {differences} differed")


def summary():
    visits = read(HERE / "visits.csv")
    assert len(visits) == len({v["visit"] for v in visits}) == 21
    shots = defaultdict(list)
    for picture in read(HERE / "pictures.csv"):
        shots[picture["visit"]].append(picture)
    continuous(visits, shots)
    for data in visits:
        verify(data, shots.pop(data["visit"], []))
        yield from clocks(data)
    assert not shots
    print(dict(Counter(v["outcome"] for v in visits)))


def digest(frame_data):
    return hashlib.sha256(frame_data).hexdigest()


def movie(name):
    """Return checksums of the 120 luma planes, with no frame synthesis."""
    path = HERE / f"{name}.mp4"
    info = ["ffprobe", "-v", "error", "-show_streams", "-of", "json", path]
    (video,) = json.loads(subprocess.check_output(info))["streams"]
    assert (video["width"], video["height"]) == (1920, 1080)
    assert video["codec_name"] == "h264" and video["pix_fmt"] == "yuv420p"
    assert video["avg_frame_rate"] == "30/1" and float(video["duration"]) == 4
    assert video["color_range"] == "tv"
    for key in ("color_space", "color_primaries", "color_transfer"):
        assert video[key] == "bt709"
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "2",
        "-i",
        path,
        "-filter_threads",
        "1",
        "-vf",
        "extractplanes=y",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-",
    ]
    planes = []
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        for _ in range(4 * FPS):
            data = proc.stdout.read(1920 * 1080)
            assert len(data) == 1920 * 1080
            planes.append(digest(data))
        assert not proc.stdout.read(1) and not proc.wait()
    assert len(set(planes)) == len(planes)
    return planes


def slow():
    """A four-second take follows one world second from a shared F12 time."""
    takes = defaultdict(list)
    for item in read(HERE / "slow.csv"):
        takes[item["film"]].append(item)
    visits = {v["visit"]: v for v in read(HERE / "visits.csv")}
    shots = defaultdict(list)
    for sample in read(HERE / "pictures.csv"):
        shots[sample["visit"]].append(sample["rgba_sha256"])

    for title, view in (("Crossing", "moving"), ("Evening", "shore")):
        visit = f"sound-host-{view}-live"
        origin = visits[visit]
        start = frame(origin["mark"])
        for camera in ("moving", "shore"):
            name = f"{title}-{camera.title()}"
            doc = json.loads((HERE / f"{name}.json").read_bytes())
            assert doc["world"] == "murmuration.fjord" and doc["version"] == 2
            assert doc["mark"] == origin["mark"] and doc["speed"] == 25
            assert doc["pack"] == origin["pack_sha256"] and doc["seed"] == 9801
            assert doc["weather"] == "changing" and doc["flock"] == 2048
            assert doc["moment_s"] == str(OPENING) and doc["cue"] is None
            assert not doc["gentle"] and not doc["dim"]
            assert doc["locked"] is (camera == "shore")
            assert doc["natural"] is (view == "moving")
            rows = takes.pop(name)
            planes = movie(name)
            key = "same_rgba_sha256" if view == camera else "other_rgba_sha256"
            assert rows[0]["rgba"] == origin[key]
            assert len(rows) == len({r["rgba"] for r in rows}) == len(planes) + 1
            assert len({r["source_y"] for r in rows[:-1]}) == len(planes)
            scores = []
            for index, row in enumerate(rows):
                assert row["camera"] == camera and int(row["sample"]) == index
                assert int(row["tick_120"]) == start * 4 + index
                assert re.fullmatch("[a-f0-9]{64}", row["rgba"])
                compared = ""
                if camera == view and index % 4 == 0:
                    if index < len(planes):
                        compared = "clip"
                        assert row["rgba"] == shots[visit][index // 4]
                    else:
                        compared = "pause"
                elif index == 0:
                    compared = "other"
                assert row["compared"] == compared
                for key in ("changed", "alpha", "peak"):
                    assert row[key] == ("0" if compared else "")
                if index == len(planes):
                    assert not any(
                        row[k] for k in ("source_y", "movie_y", "mse", "psnr_db")
                    )
                    continue
                assert planes[index] == row["movie_y"]
                assert re.fullmatch("[a-f0-9]{64}", row["source_y"])
                mse = float(row["mse"])
                assert math.isfinite(mse) and mse > 0
                score = 10 * math.log10(255**2 / mse)
                assert math.isclose(float(row["psnr_db"]), score)
                scores.append(score)
            print(
                f"{name} · {len(planes)} distinct pictures · minimum Y PSNR {min(scores):.3f} dB"
            )
    assert not takes


def check_files():
    manifest = HERE / "SHA256SUMS"
    entries = manifest.read_text().splitlines()
    expected = {
        p.name for p in HERE.iterdir() if p.suffix in (".mp4", ".csv", ".xz", ".json")
    }
    assert len(entries) == len(expected)
    for entry in entries:
        checksum, name = entry.split("  ")
        expected.remove(name)
        with (HERE / name).open("rb") as source:
            assert hashlib.file_digest(source, "sha256").hexdigest() == checksum
    assert not expected


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable the evidence checks.")
    check_files()
    slow()
    for saved, calculated in zip(read(HERE / "mirrors.csv"), summary(), strict=True):
        assert saved == {key: str(value) for key, value in calculated.items()}
