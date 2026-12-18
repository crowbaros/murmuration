import argparse
import json
import math
import tempfile
from itertools import pairwise
from pathlib import Path

from builds import sha
from crossing import BEGIN, HEIGHT, MIDDLE, WIDTH, project
from frames import sample_times
from measure import wayland
from separation import overlap
from shots import Shot
from windows import exercise, measured_panels, presented_frames, settings

WARMUP = 5
SECONDS = 2


def crossing_time(frames):
    if any(not (0 <= x < WIDTH and 0 <= y < HEIGHT) for _, x, y in frames):
        raise ValueError("The centre went out of view")
    changes = [b[0] for a, b in pairwise(frames) if (a[1] < MIDDLE) != (b[1] < MIDDLE)]
    if len(changes) != 1 or frames[0][1] >= MIDDLE:
        raise ValueError("Expected one left to right crossing")
    return changes[0]


def compare_crossings(left, right):
    a, b = crossing_time(left), crossing_time(right)
    interval = 0
    gap = 0.0
    stamps = (a, b)
    for length, (t, x, y), (s, u, v) in overlap(left, right):
        if (x < MIDDLE) != (u < MIDDLE):
            interval += length
            distance = math.hypot(x - u, y - v)
            if distance > gap:
                gap = distance
                stamps = (t, s)
    if interval != abs(a - b):
        raise ValueError("The logs do not cover the entire crossing")
    return {
        "centre": "once" if a == b else "neither" if a < b else "both",
        "interval_ms": interval / 1e6,
        "gap_px": gap,
        "stamps": stamps,
    }


def positions(scene, shot, tracks):
    times = sorted({t for track in tracks for _, t in track})
    frames = sample_times(scene, shot, times)
    points = {t: project(frame) for t, frame in zip(times, frames, strict=True)}
    return [[(stamp, *points[t]) for stamp, t in track] for track in tracks]


def analyse(folder, scene, shot, trial):
    modes = [p["mode"] for p in trial["panels"]]
    windows, _, callbacks = measured_panels(
        folder / "windows.csv", modes, WARMUP, SECONDS, folder / "feedback.csv"
    )
    tracks = []
    for panel, window in zip(trial["panels"], windows, strict=True):
        if panel["detail"] != ["Full"]:
            raise ValueError("The trial needs the full-detail projection")
        frames = [
            (tick, float(row["world_s"]) - shot.moment)
            for row, tick, _, _ in presented_frames(window, callbacks)
        ]
        if len(frames) != panel["presentation"]["presented"]:
            raise ValueError("Inconsistent presented frame count")
        tracks.append(
            [(tick, t) for tick, t in frames if BEGIN + 0.5 <= t <= BEGIN + 1.5]
        )
    left, right = positions(scene, shot, tracks)
    result = compare_crossings(left, right)
    a, b = result.pop("stamps")
    return {**result, "left_s": dict(tracks[0])[a], "right_s": dict(tracks[1])[b]}


def trial(args, folder, locked):
    shot = Shot(
        "crossing", "encounter", 691, BEGIN - WARMUP, (WIDTH, HEIGHT), locked=locked
    )
    flight = [
        "--cue",
        shot.cue,
        "--moment",
        str(shot.moment),
        "--seed",
        str(shot.seed),
        "--at",
        str(shot.at),
    ]
    if locked:
        flight.append("--locked")
    if args.steering:
        flight.extend(["--flock", "2048"])
    folder.mkdir()
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), folder) as env,
    ):
        run = exercise(
            args, folder, "pair", env, flight, cap=args.cap, refresh=args.refresh
        )
    result = analyse(folder, args.scene, shot, run)
    return {"flight": flight, "panels": run["panels"], "crossing": result}


def main():
    parser = argparse.ArgumentParser()
    for key in ("binary", "pack", "scene", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--cap", type=int, default=60)
    parser.add_argument("--refresh", type=int, nargs=2, default=[60, 60])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--steering",
        action="store_true",
        help="Fly 2,048 steering birds with the Witness",
    )
    parser.set_defaults(seconds=SECONDS, warmup=WARMUP, feedback=True, sensors=False)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("Choose at least one repeat")
    settings("pair", args.cap, args.refresh)
    args.binary = args.binary.resolve()
    args.pack = args.pack.resolve()
    args.output.mkdir(parents=True)
    builds = {"executable": sha(args.binary), "pack": sha(args.pack)}
    runs = {}
    for i in range(args.repeats):
        for locked in (False, True) if i % 2 == 0 else (True, False):
            key = ("shore" if locked else "moving") + f"-{i + 1}"
            runs[key] = trial(args, args.output / key, locked)
            print(key, runs[key]["crossing"], flush=True)
    if builds != {"executable": sha(args.binary), "pack": sha(args.pack)}:
        raise ValueError("Player or pack changed during the test")
    summary = {
        **builds,
        "warmup": WARMUP,
        "seconds": SECONDS,
        "cap": args.cap,
        "refresh": args.refresh,
        "runs": runs,
    }
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
