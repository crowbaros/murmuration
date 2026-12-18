import argparse
import json
import math
import re
import subprocess
import sys
import time
from itertools import pairwise
from pathlib import Path

from choreography import BLINKS, CAMERAS, FPS, SECONDS, membrane, shot
from engine import HERE, check_log, treatment
from shoot import dimensions, display, wayland, windows

sys.path.append(str(HERE.parent / "trial"))
from builds import sha
from measure import baseline, sample_for
from report import cadence, live_sensors, rows


def command(args, out):
    return [
        f"-LookoutOutput={out}",
        f"-LookoutCount={SECONDS * FPS + 1}",
        "-LookoutWarmup=48",
        "-LookoutSteps=2",
        f"-LookoutObserver={args.observer.resolve(strict=True)}",
        f"-LookoutSettle={args.settle}",
        f"-LookoutFPS={args.cap}",
    ]


def observe(args, cmd, env, out):
    with (
        (out / "game.log").open("x") as stream,
        subprocess.Popen(cmd, env=env, stdout=stream, stderr=stream) as proc,
    ):
        try:
            start = time.monotonic()
            while not (out / "timing/windows.csv").exists():
                if proc.poll() is not None:
                    raise RuntimeError("No timing from Unreal. See game.log")
                if time.monotonic() - start > 300:
                    raise TimeoutError(
                        "No timing after five minutes. Prepare the scene first"
                    )
                time.sleep(0.02)
            if args.ambient:
                sample_for(out / "sensors.csv", args.settle + SECONDS, proc)
            proc.wait(timeout=90 + args.settle + SECONDS)
            if proc.returncode:
                raise RuntimeError("Unreal exited unsuccessfully. See game.log")
        finally:
            wayland.stop(proc)
    return time.monotonic() - start


def movement(report, size, count):
    pattern = r"Lookout playback (\d+) frames (\d+) x (\d+) bearing ([-.0-9]+) ([-.0-9]+) closures (\d+)"
    sessions = re.findall(pattern, report)
    if len(sessions) != 1 or "Lookout frame " in report:
        raise ValueError("Expected one live shot without readback")
    n, w, h, low, high, closures = sessions[0]
    if (int(n), int(w), int(h)) != (count, *size):
        raise ValueError("Inconsistent frame count or viewport")
    arc = float(high) - float(low)
    if not 32 <= arc < 90:
        raise ValueError("Missing head turn")
    return {"yaw_span_deg": round(arc, 4), "drawn_blinks": int(closures)}


def delivery(clip, cap, answers, origin=0):
    presented = windows.presentation(clip, cap, answers)
    shown = [
        float(r["world_s"]) - origin
        for r, *_ in windows.presented_frames(clip, answers)
    ]
    intervals = [(int(row["frame"]), float(row["interval_ms"])) for row in clip[1:]]
    return {
        "submitted": len(clip),
        "submission": cadence(intervals, cap),
        "presentation": presented,
        "presentations_per_second": len(shown) / SECONDS,
        "first_world_s": shown[0],
        "last_world_s": shown[-1],
        "longest_gap_ms": 1000 * max(b - a for a, b in pairwise([0, *shown, SECONDS])),
        "presented_blink_samples": [
            sum(abs(t - c) < 0.15 and membrane(t) > 0.5 for t in shown) for c in BLINKS
        ],
    }


def review(folder, modes, settle, cap):
    path = folder / "timing"
    table = path / "windows.csv"
    feedback = path / "feedback.csv"
    _, _, answers = windows.measured_panels(table, modes, settle, SECONDS, feedback)
    events = list(rows(table))
    if (
        not math.isclose(float(events[0]["world_s"]), -settle, abs_tol=1e-5)
        or float(events[-1]["world_s"]) < SECONDS
    ):
        raise ValueError("Incomplete live shot")
    mode = modes[0]["current_mode"]
    size = mode["width"], mode["height"]
    for i, row in enumerate(events, 1):
        if (
            (int(row["width"]), int(row["height"])) != size
            or int(row["frame"]) != i
            or int(row["submission"]) != i
            or int(row["paths"]) != 0
        ):
            raise ValueError(f"Inconsistent live frame {i}")
    clip = [row for row in events if 0 <= float(row["world_s"]) < SECONDS]
    report = check_log(folder / "game.log")
    lighting = treatment(
        {"review": re.findall(r"LogTemp: Display: Lookout (.+)", report)}
    )
    return {
        "settings": lighting,
        "gesture": movement(report, size, len(events)),
        **delivery(clip, cap, answers),
    }


def trial(args):
    if not 1 <= args.settle <= 600 or not 0 <= args.ambient <= 600:
        raise ValueError(
            "Use a positive settling period and at most 600 seconds per interval"
        )
    out = args.output.resolve()
    opts = command(args, out)
    out.mkdir(parents=True)
    shot(out / "exposure.txt", args.track, 0, FPS, SECONDS * FPS + 1, 2)
    project = args.build / "Lookout"
    meta = {
        "track": args.track,
        "fps": args.cap,
        "settle_s": args.settle,
        "duration_s": SECONDS,
        "threaded": args.threaded,
        "core_limit": args.jobs,
        "observer": sha(args.observer),
        "module": sha(project / "Binaries/Linux/libUnrealEditor-Lookout.so"),
        "exposure": sha(out / "exposure.txt"),
        "assets": {
            p.name: sha(p)
            for p in sorted((project / "Content/Vigil").iterdir())
            if p.is_file()
        },
    }
    with display(args, out, live=True) as (cmd, env, modes):
        meta["editor"] = sha(cmd[0])
        meta["mode"] = modes[0]
        if args.ambient:
            baseline(out, args.ambient)
        meta["process_s"] = observe(args, [*cmd, *opts], env, out)
    if list(out.glob("*.png")):
        raise ValueError("Unexpected frame capture")
    data = review(out, modes, args.settle, args.cap)
    if args.ambient:
        data.update(live_sensors(out, args.settle, SECONDS))
    with (out / "live.json").open("x") as f:
        json.dump({**meta, **data}, f, indent=2, allow_nan=False)
        f.write("\n")
    p = data["presentation"]
    print(
        f"{p['presented']} frames presented in {SECONDS} s, "
        f"{p['within_125_pct']:.3f}% of intervals within 125% of budget"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("engine", type=Path)
    cli.add_argument("build", type=Path)
    cli.add_argument("observer", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--jobs", type=int, default=6)
    cli.add_argument("--settle", type=int, default=60)
    cli.add_argument("--ambient", type=int, default=0)
    cli.add_argument("--cap", type=int, choices=(30, 60), default=60)
    cli.add_argument("--track", choices=CAMERAS, default="moving")
    cli.add_argument("--size", type=dimensions, default="3840x1600")
    cli.add_argument("--threaded", action="store_true")
    trial(cli.parse_args())
