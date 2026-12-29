"""Trace the two held views in each slow-motion film back to presentation feedback."""

import argparse
import json
import math
import subprocess
from pathlib import Path

from join_motion import SECOND, SLOW, check_clock, timeline
from report import rows
from return_crossing import BIRD, JOINS, SECONDS, SIZE, WARMUP, checked_modes, origin
from separation import presented_tracks, world_window

HERE = Path(__file__).resolve().parent


def film(path, holds):
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream:packet=pts,duration",
            "-of",
            "json",
            path,
        ]
    )
    check_clock(json.loads(probe), holds)
    subprocess.run(
        # A hold can be shorter than a millisecond. Carry the demuxer's
        # microsecond clock through the null muxer when decoding it.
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
            "-enc_time_base",
            "demux",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def check(readings, folder, movies):
    trial = json.loads((readings / "summary.json").read_bytes())
    data = json.loads((folder / "crossing.json").read_bytes())
    assert data["bird"] == BIRD and data["current"] == trial["current"] == "virtual"
    assert all(data[key] == trial[key] for key in ("binary", "pack", "refresh"))
    tracks = presented_tracks(readings, checked_modes(trial), WARMUP, SECONDS)
    start = origin(rows(readings / "windows.csv"))
    assert start == data["start_s"] and data["films"]["slowdown"] == SLOW
    points = {}
    for direction, (a, b) in JOINS.items():
        recorded = data["crossings"][direction]
        window = world_window(*tracks, bounds=(start + a, start + b))
        holds = timeline(window, recorded["world_s"])
        info = data["films"]["directions"][direction]
        assert len(holds) == info["frames"]
        centre = holds[info["crossing_frame"]]
        assert centre.start <= SECOND // 2 < centre.end
        assert centre.pts <= 8_000_000 < centre.pts + centre.duration
        assert [centre.left, centre.right] == recorded["world_s"]
        assert sum(h.duration for h in holds) == SLOW * 1_000_000
        entries = rows(folder / f"{direction}.csv")
        split, distances = 0, []
        for i, (h, row) in enumerate(zip(holds, entries, strict=True)):
            assert int(row["frame"]) == i
            assert int(row["start_ns"]) == h.start
            assert int(row["duration_ns"]) == h.end - h.start
            assert int(row["pts_us"]) == h.pts and int(row["duration_us"]) == h.duration
            for view, t in (("left", h.left), ("right", h.right)):
                assert float(row[f"{view}_s"]) == t
                xy = (float(row[f"{view}_x"]), float(row[f"{view}_y"]))
                assert points.setdefault(t, xy) == xy
            left, right = points[h.left], points[h.right]
            seen = int(left[0] < SIZE[0] / 2) + int(right[0] >= SIZE[0] / 2)
            assert row["centre"] == ("neither", "once", "both")[seen]
            if seen != 1:
                assert row["centre"] == recorded["centre"]
                split += h.end - h.start
                distances.append(math.dist(left, right))
        assert split / 1e6 == recorded["interval_ms"]
        assert max(distances, default=0) == recorded["gap_px"]
        assert [list(points[t]) for t in recorded["world_s"]] == recorded["centres_px"]
        if movies is not None:
            film(movies / f"{direction}.mp4", holds)
        print(
            folder.parent.name, folder.name, direction, len(holds), "holds", split, "ns"
        )
    assert len(points) == data["films"]["poses"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "readings", type=Path, help="Unpacked original and current folders"
    )
    parser.add_argument(
        "--films", type=Path, help="Also decode all eight independently replayed films"
    )
    args = parser.parse_args()
    for build in ("original", "current"):
        for visit in ("cross", "return"):
            location = Path(build) / visit
            folder = HERE / "motion" / location
            movies = folder if location == Path("current/cross") else None
            if args.films:
                movies = args.films / location
            check(args.readings / location, folder, movies)
