"""Follow one steering bird out and back across a live Wayland join."""

import argparse
import json
import math
import os
import shutil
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


def pair_rates(rates):
    """Allow 59.94 and 119.88, retaining the original millihertz for cadence."""
    return any(
        len(rates) == 2
        and all(abs(a - b) <= b * 0.005 for a, b in zip(rates, expected, strict=True))
        for expected in ((60000, 60000), (60000, 120000), (120000, 60000))
    )


def virtual_rates(hz):
    """Keep the private compositor on the requested whole or fractional mode."""
    if not all(rate in (59.94, 60, 119.88, 120) for rate in hz):
        return False
    return hz in ([59.94], [60]) or pair_rates([round(rate * 1000) for rate in hz])


def active_modes(text):
    from screen_visit import displays

    modes = displays(text)
    if not pair_rates([m["current_mode"]["refresh"] for m in modes]):
        raise ValueError("Expected two screens at 60 and 120 Hz or 60 and 60 Hz")
    views = [row for row in text.splitlines() if row.startswith("viewport=")]
    if len(views) != 2:
        raise ValueError("The flight layout was missing or changed")
    for i, mode in enumerate(modes):
        screen = mode["current_mode"]
        if (
            mode["scale"] != 1
            or (screen["width"], screen["height"]) != (1920, 1080)
            or f"viewport={i} film=3840x1080 crop=1920x1080+{i * 1920}+0" not in views
        ):
            raise ValueError(
                "This flight requires adjacent 1920 × 1080 views at scale one"
            )
        # Relative film space. The desktop's absolute positions are unnecessary.
        mode["rect"] = {"x": i * 1920, "y": 0, "width": 1920, "height": 1080}
    return modes


def check_pair(binary):
    """Reject a different desk before the flight. Discard connector names."""
    query = subprocess.run(
        [binary, "--list-screens"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
        timeout=5,
    )
    screens = json.loads(query.stdout)
    if (
        not isinstance(screens, list)
        or len(screens) != 2
        or not all(
            isinstance(s, dict) and s.get("pixels") == [1920, 1080] for s in screens
        )
    ):
        raise ValueError("This flight requires two 1920 × 1080 screens.")


def current_pair(args):
    """Use the running compositor as-is. Only the player's own timer ends a full visit."""
    from screen_visit import TAIL, play, readings
    from windows import review

    if not os.environ.get("WAYLAND_DISPLAY"):
        raise ValueError("Choose an existing Wayland session")
    check_pair(args.binary)
    args.output.mkdir(mode=0o700)
    duration = WARMUP + SECONDS
    with readings(args.output) as scratch:
        command = [
            args.binary,
            "watch",
            "--pack",
            args.pack,
            *FLIGHT,
            "--span",
            "--idle",
            "--adaptive",
            "--stats",
            "--fps",
            str(CAP),
            "--stop-after",
            str(duration + TAIL),
            "--timings",
            scratch / "windows.csv",
            "--feedback",
            scratch / "feedback.csv",
        ]
        print("Watching on all screens. Input ends the visit early.", flush=True)
        log = scratch / "runtime.log"
        play(command, scratch, log, None, duration)
        modes = active_modes(log.read_text())
    panels = review(
        args.output / "windows.csv",
        modes,
        CAP,
        WARMUP,
        SECONDS,
        args.output / "feedback.csv",
    )
    return {
        "current": args.current,
        "panels": panels,
        "cap": CAP,
        "refresh": [mode["current_mode"]["refresh"] / 1000 for mode in modes],
    }


def capture(args, build):
    folder = args.output
    if args.current:
        trial = current_pair(args)
    else:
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
        trial["refresh"] = args.refresh
    trial.update(**build, warmup=WARMUP, seconds=SECONDS, flight=FLIGHT)
    (folder / "summary.json").write_text(json.dumps(trial, indent=2) + "\n")
    return trial


def checked_modes(trial):
    modes = [p["mode"] for p in trial["panels"]]
    current = trial.get("current")
    rates = [m["current_mode"]["refresh"] for m in modes]
    if current is not None and (
        current not in ("physical", "virtual") or not pair_rates(rates)
    ):
        raise ValueError("Unexpected desktop display type or panel rates")

    if (
        trial["flight"] != FLIGHT
        or (trial["cap"], trial["warmup"], trial["seconds"]) != (CAP, WARMUP, SECONDS)
        or len(modes) not in (1, 2)
        or (current is None and not virtual_rates(trial["refresh"]))
        or trial["refresh"] != [rate / 1000 for rate in rates]
        or any(
            mode["rect"] != {"x": i * 1920, "y": 0, "width": 1920, "height": 1080}
            or mode["scale"] != 1
            or (current is None and mode["transform"] != "normal")
            or (mode["current_mode"]["width"], mode["current_mode"]["height"])
            != (1920, 1080)
            for i, mode in enumerate(modes)
        )
    ):
        raise ValueError("Unexpected flight or panel layout")
    return modes


def analyse(args, trial, *, motion_folder=None):
    folder = args.output
    current = trial.get("current")
    modes = checked_modes(trial)
    tracks = presented_tracks(folder, modes, WARMUP, SECONDS)
    if any(
        len(track) != p["presentation"]["presented"]
        for track, p in zip(tracks, trial["panels"], strict=True)
    ):
        raise ValueError("Presentation count changed")
    result = {"motion": [motion(track) for track in tracks]}
    if current is not None:
        result.update(current=current, refresh=trial["refresh"])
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
        stderr=subprocess.PIPE,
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
    if motion_folder:
        from join_motion import record

        def redraw(times):
            return exposures(args, start, times, motion_folder)

        result["films"] = record(
            motion_folder, windows, points, result["crossings"], SIZE, redraw
        )
    return result


def exposures(args, start, requested, folder):
    """Compare synchronised panels with the full canvas before mixing times."""
    from crossing import joined_frames

    times = sorted({start, *requested})
    whole = [args.binary, "record", "--pack", args.pack, *sample_flags(start, times)]
    tiled = [*whole, "--panels", "1920x1080+0+0,1920x1080+1920+0"]
    frames = joined_frames(whole, tiled, SIZE, len(times), folder, "return")
    return zip(times, frames, strict=True)


def render_joins(args, result):
    """Redraw the widest split at its two reported instants and in sync."""
    import numpy as np
    from PIL import Image

    pairs = result["crossings"]
    start = result["start_s"]
    times = {t for pair in pairs.values() for t in pair["world_s"]}
    middle = SIZE[0] // 2
    strips = {}
    checks = {}
    for t, (delta, frame) in exposures(args, start, times, args.output):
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


def replay_motion(args, trial):
    """Leave the measurement and any earlier stills untouched."""
    folder = args.motion.absolute()
    if folder.exists() or folder.is_symlink():
        raise FileExistsError
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise ValueError("Motion replay needs FFmpeg with libx264 and ffprobe")
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        scratch = Path(tmp)
        result = analyse(args, trial, motion_folder=scratch)
        if "films" not in result:
            raise ValueError(result.get("unreplayable", "Use a two-panel crossing"))
        for key in ("binary", "pack"):
            if sha(getattr(args, key)) != trial[key]:
                raise ValueError("The player or pack changed during replay")
            result[key] = trial[key]
        data = json.dumps(result, indent=2, allow_nan=False)
        (scratch / "crossing.json").write_text(data + "\n")
        folder.mkdir(mode=0o700)
        for path in scratch.iterdir():
            path.rename(folder / path.name)
        print(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("binary", "pack", "output"):
        parser.add_argument(key, type=lambda p: Path(p).resolve())
    parser.add_argument(
        "--refresh",
        type=float,
        nargs="+",
        help="Hz per output, e.g. 59.94 119.88 (default 60 120)",
    )
    action = parser.add_mutually_exclusive_group()
    parser.add_argument(
        "--current",
        choices=("physical", "virtual"),
        help="Open a silent 30-second flight on the current Wayland desktop as configured",
    )
    action.add_argument("--measure-only", action="store_true")
    action.add_argument("--replay", action="store_true")
    parser.add_argument(
        "--strips",
        action="store_true",
        help="Redraw the joins after timing (NumPy and Pillow)",
    )
    parser.add_argument(
        "--motion",
        type=Path,
        metavar="NEW_FOLDER",
        help="Replay both crossings at 1/16 speed (NumPy, FFmpeg and ffprobe)",
    )
    parser.set_defaults(seconds=SECONDS, warmup=WARMUP, feedback=True, sensors=False)
    args = parser.parse_args()
    if args.current and (args.refresh or args.replay):
        parser.error(
            "--current measures the existing layout and cannot set a refresh rate or replay"
        )
    if args.replay and args.refresh:
        parser.error("--replay uses the measured panel rates")
    args.refresh = args.refresh or [60, 120]
    if not virtual_rates(args.refresh):
        parser.error(
            "Use 60, 60 60, 60 120 or 120 60 Hz. Fractional modes are 59.94 and 119.88."
        )
    if args.strips and args.measure_only:
        parser.error("Use --strips during replay or after a full measurement")
    if args.motion and (not args.replay or args.strips):
        parser.error("Use --motion with --replay, separately from --strips")

    def build():
        return {"binary": sha(args.binary), "pack": sha(args.pack)}

    initial = build()
    if args.replay:
        trial = json.loads((args.output / "summary.json").read_bytes())
        if any(trial[k] != v for k, v in initial.items()):
            raise ValueError("Use the same player and pack as the measurement")
        if args.motion:
            return replay_motion(args, trial)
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
    try:
        main()
    except FileExistsError:
        raise SystemExit("Use a new output directory.") from None
    except (ValueError, RuntimeError) as problem:
        raise SystemExit(str(problem)) from None
    except (TimeoutError, subprocess.TimeoutExpired):
        raise SystemExit("The screen check timed out.") from None
    except subprocess.CalledProcessError:
        raise SystemExit("Check Wayland, Vulkan and the player and pack.") from None
    except OSError:
        raise SystemExit(
            "Check the player, pack and access to the output directory."
        ) from None
    except ImportError:
        raise SystemExit("Redrawing needs NumPy. Stills also need Pillow.") from None
