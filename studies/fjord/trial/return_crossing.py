"""Follow one steering bird out and back across a live Wayland join."""

import argparse
import json
import math
import subprocess
import tempfile
from itertools import pairwise
from pathlib import Path

from builds import sha
from measure import wayland
from report import rows
from separation import handoff, overlap, presented_tracks, separation, world_window
from windows import exercise, settings

SIZE = (3840, 1080)
BIRD = 1026
MOMENT = 383600
SEED = 9801
FLOCK = 2048
CAP = 60
WARMUP = 3
SECONDS = 24
JOINS = {"right": (4.4, 6.1), "left": (19.3, 21.2)}
FLIGHT = [
    "--flock",
    str(FLOCK),
    "--natural",
    "--locked",
    "--weather",
    "clearing",
    "--moment",
    str(MOMENT),
    "--seed",
    str(SEED),
]


def origin(stamps):
    """The live bank starts with the first *submitted* picture, even if discarded."""
    times = {}
    for row in stamps:
        batch = int(row["submission"])
        t = float(row["world_s"])
        if not math.isfinite(t) or times.setdefault(batch, t) != t:
            raise ValueError("Inconsistent world clock")
    if not times or sorted(times) != list(range(1, len(times) + 1)):
        raise ValueError("Incomplete submission history")
    start = times[1]
    tick = 0
    previous = start
    for batch in range(1, len(times) + 1):
        now = times[batch]
        if now < previous:
            raise ValueError("World clock reversed between submissions")
        # This flight has no Stillness, speed changes or seeks. Mirror Bank's
        # rounding at a 60 Hz boundary and its eight-step live catch-up limit.
        ticks = (now - start) * 60
        current = round(ticks) if abs(ticks - round(ticks)) <= 1e-5 else int(ticks)
        if current - tick > 8:
            raise ValueError(f"Live steering skipped ticks at submission {batch}")
        previous, tick = now, current
    return start


def motion(track):
    if (
        len(track) < 2
        or not all(math.isfinite(t) for _, t in track)
        or any(a >= c or b >= d for (a, b), (c, d) in pairwise(track))
    ):
        raise ValueError("Expected increasing presentation and world times")
    elapsed = (track[-1][0] - track[0][0]) / 1e9
    steps = [(b - a) * CAP for (_, a), (_, b) in pairwise(track)]
    return {
        "world_s_per_s": (track[-1][1] - track[0][1]) / elapsed,
        "uneven_steps": sum(not 0.5 <= step <= 1.5 for step in steps),
        "longest_step_ms": max(steps) * 1000 / CAP,
    }


def sample_flags(start, times):
    if not times or times[0] != start or any(a >= b for a, b in pairwise(times)):
        raise ValueError("Missing first exposure or unordered samples")
    return [
        *FLIGHT,
        "--size",
        "3840x1080",
        "--portrait-area",
        "1920x1080+0+0",
        "--at",
        str(start - MOMENT),
        "--sample-at",
        ",".join(str(t - start) for t in times),
    ]


def projections(frames, times):
    points = {}
    identity = None
    for i, (frame, t) in enumerate(zip(frames, times, strict=True)):
        if frame["frame"] != i or frame["time"] != t:
            raise ValueError("Survey did not reproduce the submitted time")
        (bank,) = [b for b in frame["bands"] if b["kind"] == 9]
        if (bank["count"], bank["seed"][0], bank["visibility"]["full"]) != (
            FLOCK,
            SEED,
            FLOCK,
        ):
            raise ValueError("Expected the full steering bank")
        (bird,) = [sample for sample in bank["samples"] if sample[0] == BIRD]
        if not all(map(math.isfinite, bird)) or bird[2] < 0.3:
            raise ValueError("Invalid projected bird")
        if identity is None:
            identity = bird[6]
        if bird[6] != identity:
            raise ValueError("Steering identity changed")
        points[t] = (bird[4] * SIZE[0], bird[5] * SIZE[1])
    return points


def crossing(tracks, points, rightward):
    positions = [[(stamp, *points[t]) for stamp, t in track] for track in tracks]
    result = handoff(*positions, SIZE, rightward=rightward)
    stamps = result.pop("stamps")
    times = [dict(track)[stamp] for track, stamp in zip(tracks, stamps, strict=True)]
    total = distance = 0
    for duration, (_, a), (_, b) in overlap(*tracks):
        total += duration
        distance += duration * math.dist(points[a], points[b])
    # The gap between the two held poses differs from the distance the
    # centre travels between leaving one view and entering the other.
    source, target = positions if rightward else reversed(positions)
    before = [p for p in source if (p[1] < SIZE[0] / 2) == rightward][-1]
    after = next(p for p in target if (p[1] < SIZE[0] / 2) != rightward)
    return {
        **result,
        "world_s": times,
        "centres_px": [points[t] for t in times],
        "world_gap_ms": abs(times[0] - times[1]) * 1000,
        "mean_split_px": distance / total,
        "step_px": math.dist(before[1:], after[1:]),
    }


def capture(args, build):
    folder = args.output
    layout = "hdpair" if len(args.refresh) == 2 else "hd"
    settings(layout, CAP, args.refresh)
    folder.mkdir(parents=True)
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), folder) as env,
    ):
        trial = exercise(
            args, folder, layout, env, FLIGHT, cap=CAP, refresh=args.refresh
        )
    trial.update(
        **build, warmup=WARMUP, seconds=SECONDS, flight=FLIGHT, refresh=args.refresh
    )
    (folder / "summary.json").write_text(json.dumps(trial, indent=2) + "\n")
    return trial


def analyse(args, trial):
    folder = args.output
    modes = [p["mode"] for p in trial["panels"]]
    if (
        trial["flight"] != FLIGHT
        or (trial["cap"], trial["warmup"], trial["seconds"]) != (CAP, WARMUP, SECONDS)
        or len(modes) not in (1, 2)
        or trial["refresh"] not in ([60], [60, 60], [60, 120], [120, 60])
        or [p["current_mode"]["refresh"] for p in modes]
        != [hz * 1000 for hz in trial["refresh"]]
        or any(
            mode["rect"] != {"x": i * 1920, "y": 0, "width": 1920, "height": 1080}
            or mode["scale"] != 1
            or mode["transform"] != "normal"
            or (mode["current_mode"]["width"], mode["current_mode"]["height"])
            != (1920, 1080)
            for i, mode in enumerate(modes)
        )
    ):
        raise ValueError("Unexpected flight or panel layout")
    tracks = presented_tracks(folder, modes, WARMUP, SECONDS)
    if any(
        len(track) != p["presentation"]["presented"]
        for track, p in zip(tracks, trial["panels"], strict=True)
    ):
        raise ValueError("Presentation count changed")
    result = {"motion": [motion(track) for track in tracks]}
    if len(tracks) == 1:
        return result
    result["separation"] = separation(*tracks)
    try:
        start = origin(rows(folder / "windows.csv"))
    except ValueError as error:
        # Preserve the pacing of a bad visit. A fresh offline flight could
        # otherwise put the bird at the wrong side of the join.
        return {**result, "unreplayable": str(error)}
    if any(p["detail"] != ["Full"] for p in trial["panels"]):
        return {**result, "unreplayable": "Detail changed during the trial"}
    windows = {
        name: world_window(*tracks, bounds=(start + a, start + b))
        for name, (a, b) in JOINS.items()
    }
    times = sorted(
        {start} | {t for pair in windows.values() for track in pair for _, t in track}
    )
    survey = subprocess.check_output(
        [args.binary, "track", "--pack", args.pack, *sample_flags(start, times)],
        timeout=120,
    )
    points = projections(map(json.loads, survey.splitlines()), times)
    result.update(
        start_s=start,
        bird=BIRD,
        crossings={
            name: crossing(pair, points, name == "right")
            for name, pair in windows.items()
        },
    )
    return result


def render_joins(args, result):
    """Redraw the widest split at its two reported instants and in sync."""
    import numpy as np
    from PIL import Image

    from crossing import joined_frames

    pairs = result["crossings"]
    start = result["start_s"]
    times = sorted({start} | {t for pair in pairs.values() for t in pair["world_s"]})
    whole = [args.binary, "record", "--pack", args.pack, *sample_flags(start, times)]
    tiled = [*whole, "--panels", "1920x1080+0+0,1920x1080+1920+0"]
    exposures = joined_frames(whole, tiled, SIZE, len(times), args.output, "return")
    middle = SIZE[0] // 2
    strips = {}
    checks = {}
    for t, (delta, frame) in zip(times, exposures, strict=True):
        checks[t] = delta
        strips[t] = frame[:, middle - 192 : middle + 192, :3].copy()
    for direction, pair in pairs.items():
        y = round(sum(point[1] for point in pair["centres_px"]) / 2)
        top = min(max(y - 108, 0), SIZE[1] - 216)
        a, b = pair["world_s"]
        left, right = [strips[t][top : top + 216] for t in (a, b)]
        held = np.hstack((left[:, :192], right[:, 192:]))
        edges = {}
        for name, image in (("left", left), ("right", right), ("held", held)):
            Image.fromarray(image).save(args.output / f"{direction}-{name}.png")
            diff = np.subtract(image[:, 191], image[:, 192], dtype=np.int16)
            edges[name] = float(np.abs(diff).max(axis=1).mean())
        pair["edge_difference"] = edges
        pair["synchronous_checks"] = [checks[a], checks[b]]
        pair["crop_top"] = top


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("binary", "pack", "output"):
        parser.add_argument(key, type=lambda p: Path(p).resolve())
    parser.add_argument(
        "--refresh", type=int, nargs="+", help="Hz per output, default 60 120"
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--measure-only", action="store_true")
    action.add_argument("--replay", action="store_true")
    parser.add_argument(
        "--strips",
        action="store_true",
        help="Redraw the joins after timing (NumPy and Pillow)",
    )
    parser.set_defaults(seconds=SECONDS, warmup=WARMUP, feedback=True, sensors=False)
    args = parser.parse_args()
    if args.replay and args.refresh:
        parser.error("--replay uses the measured panel rates")
    args.refresh = args.refresh or [60, 120]
    if args.refresh not in ([60], [60, 60], [60, 120], [120, 60]):
        parser.error("Use 60, 60 60, 60 120 or 120 60 Hz")
    if args.strips and args.measure_only:
        parser.error("Use --strips during replay or after a full measurement")

    def build():
        return {"binary": sha(args.binary), "pack": sha(args.pack)}

    initial = build()
    if args.replay:
        trial = json.loads((args.output / "summary.json").read_bytes())
        if any(trial[k] != v for k, v in initial.items()):
            raise ValueError("Use the same player and pack as the measurement")
    else:
        trial = capture(args, initial)
    result = None if args.measure_only else analyse(args, trial)
    if args.strips and "crossings" in result:
        render_joins(args, result)
    if build() != initial:
        raise ValueError("The player or pack changed during the trial")
    if result is not None:
        data = json.dumps(result, indent=2, allow_nan=False)
        (args.output / "crossing.json").write_text(data + "\n")
        print(data)


if __name__ == "__main__":
    main()
