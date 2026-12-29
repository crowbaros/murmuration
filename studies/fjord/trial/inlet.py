"""Measure a native Fjord visit or a recorded flight on private Sway outputs."""

import argparse
import csv
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from builds import sha
from measure import baseline, sensors, wayland
from playback import prepared
from report import live_sensors
from shots import FLOCK_TAKES
from windows import LAYOUTS, configure, refresh_option, review, settings

# Seconds from the start of the measured stretch. Both visits use the same list.
VIEWS = {
    "opening": 6,
    "passage": 56.98,
    "feather": 243.47,
    "visitor": 271.60,
    "coast": 344,
    "stillness": 456.90,
    "water": 570,
    "great": 682.41,
    "departure": 815.9,
    "empty": 822,
    "glide": 943.90,
    "inversion": 1154.47,
    "close": 1196,
}


def process_counters(pid):
    root = Path("/proc") / str(pid)
    fields = (root / "stat").read_text().rsplit(")", 1)[1].split()
    ticks = int(fields[11]) + int(fields[12])
    peak = re.search(r"^VmHWM:\s+(\d+) kB", (root / "status").read_text(), re.MULTILINE)
    return ticks / os.sysconf("SC_CLK_TCK"), int(peak[1])


def pressure_counters(root=Path("/proc/pressure")):
    """System time with at least one task waiting, in microseconds."""
    counters = {}
    for kind in ("cpu", "memory", "io"):
        text = (root / kind).read_text()
        match = re.search(r"^some .*\btotal=(\d+)$", text, re.MULTILINE)
        if not match:
            raise ValueError(f"Missing {kind} pressure counter")
        counters[f"{kind}_some_us"] = int(match[1])
    return counters


def launch(args):
    if args.take:
        flight = FLOCK_TAKES[args.take].launch()
    else:
        flight = [
            "--flock",
            str(args.flock),
            "--seed",
            "9801",
            "--moment",
            str(args.moment - args.warmup),
        ]
    flight.extend(["--span", "--adaptive", "--fps", str(args.cap), "--stats"])
    if not args.take and args.natural:
        flight.append("--natural")
    if args.locked:
        flight.append("--locked")
    return flight


def visit(args, env, runtime, modes):
    if args.views:
        from opening import snapshot

    folder = args.output
    log = folder / "runtime.log"
    timings = folder / "windows.csv"
    feedback = folder / "feedback.csv"
    flight = launch(args)
    # A recorded take uses the inlet wind or a steady front, without a
    # persistent weather clock. The usual visit still exercises persistence.
    state = None if args.take else runtime / "weather"
    cmd = [
        args.binary,
        "watch",
        "--pack",
        args.pack,
        *flight,
        *(["--state", state] if state else []),
        "--timings",
        timings,
        "--feedback",
        feedback,
    ]
    if args.diagnostics:
        cmd.extend(["--diagnostics", folder / "diagnostics.csv"])
    if args.sensors:
        baseline(folder, args.baseline)
    requests = {i: [] for i in range(args.warmup + args.seconds)}
    poses = FLOCK_TAKES[args.take].poses if args.take else ()
    for name, target in poses or VIEWS.items():
        if args.views and target < args.seconds:
            requests[args.warmup + int(target)].append((target, name))
    captures = {}
    print("Starting", args.layout, *flight, flush=True)
    with (
        log.open("w") as stream,
        subprocess.Popen(cmd, env=env, stdout=stream, stderr=stream) as player,
    ):
        try:
            wayland.wait(
                lambda: (
                    player.poll() is not None
                    or all(
                        f"panel={i} frame=1 " in log.read_text()
                        for i in range(len(modes))
                    )
                ),
                "No first frame",
                30,
            )
            if player.poll() is not None:
                raise RuntimeError("The player could not start")
            origin = time.monotonic()
            with (
                (folder / "process.csv").open("w") as process,
                sensors(folder / "sensors.csv") as sample,
            ):
                writer = csv.writer(process)
                first = pressure_counters() if args.pressure else {}
                writer.writerow(["second", "elapsed_s", "cpu_s", "peak_kib", *first])

                def reading(second):
                    cpu, peak = process_counters(player.pid)
                    now = pressure_counters() if first and second else first
                    elapsed = time.monotonic() - origin
                    # Keep only changes since the first picture.
                    changes = [now[k] - first[k] for k in first]
                    writer.writerow([second, f"{elapsed:.5f}", cpu, peak, *changes])

                for second, views in requests.items():
                    if player.poll() is not None:
                        raise RuntimeError("The player ended early")
                    reading(second)
                    if args.sensors:
                        sample(player.pid)
                    if second % 60 == 0:
                        print("Elapsed", second, "seconds", flush=True)
                    for target, name in views:
                        time.sleep(
                            max(0, origin + args.warmup + target - time.monotonic())
                        )
                        before = time.monotonic() - origin
                        with snapshot(env, runtime) as image:
                            after = time.monotonic() - origin
                            image.save(folder / f"{name}.png", compress_level=1)
                        captures[name] = [before, after]
                    time.sleep(max(0, origin + second + 1 - time.monotonic()))
                reading(len(requests))
            time.sleep(0.6)
            subprocess.run(
                ["swaymsg", "-q", '[app_id="murmuration"] focus'],
                env=env,
                check=True,
                timeout=5,
            )
            subprocess.run(
                ["wtype", "-s", "150", "-k", "Escape"], env=env, check=True, timeout=5
            )
            if player.wait(timeout=5):
                raise RuntimeError("Escape did not end the visit cleanly")
        finally:
            wayland.stop(player)
    weather_steps = None
    if state:
        (saved,) = state.glob("*.json")
        weather_steps = json.loads(saved.read_bytes())["clock"]["simulation_steps"]
    text = log.read_text()
    ticks = [
        int(tick) for tick in re.findall(rf"steering={args.flock} tick=(\d+)", text)
    ]
    if not ticks or ticks != sorted(ticks):
        raise ValueError("Missing or reversed steering clock")
    panels = review(timings, modes, args.cap, args.warmup, args.seconds, feedback)
    for panel in panels:
        for actual, expected in [
            (panel["first_world_s"], args.moment),
            (panel["last_world_s"], args.moment + args.seconds),
        ]:
            if abs(actual - expected) > 0.5:
                raise ValueError("The measured visit missed the requested interval")
    return {
        "binary": sha(args.binary),
        "pack": sha(args.pack),
        "warmup": args.warmup,
        "seconds": args.seconds,
        "flight": flight,
        "pipelines": prepared(text),
        "last_reported_tick": ticks[-1],
        "weather_steps": weather_steps,
        "captures_s": captures,
        "panels": panels,
        **({"has_diagnostics": True} if args.diagnostics else {}),
        **(live_sensors(folder, args.warmup, args.seconds) if args.sensors else {}),
    }


def options(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["binary", "pack", "output"]:
        parser.add_argument(name, type=Path)
    parser.add_argument("--layout", choices=LAYOUTS, default="uhd")
    refresh_option(parser)
    parser.add_argument(
        "--take",
        choices=FLOCK_TAKES,
        help="Use the filmed launch, lead-in and duration",
    )
    parser.add_argument("--warmup", type=int)
    parser.add_argument("--seconds", type=int)
    parser.add_argument("--baseline", type=int, default=60)
    parser.add_argument("--moment", type=float)
    parser.add_argument("--flock", type=int)
    parser.add_argument("--cap", type=int, default=60)
    parser.add_argument("--natural", action="store_true")
    parser.add_argument("--locked", action="store_true")
    parser.add_argument(
        "--views", action="store_true", help="Sample the first private output with grim"
    )
    parser.add_argument(
        "--sensors", action="store_true", help="Use nvidia-smi on GPU 0"
    )
    parser.add_argument(
        "--pressure",
        action="store_true",
        help="Sample Linux CPU, memory and I/O pressure",
    )
    parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="Keep per-submission CPU and GPU timings in diagnostics.csv",
    )
    args = parser.parse_args(argv)
    if args.take:
        if args.natural or any(
            v is not None for v in (args.moment, args.flock, args.warmup, args.seconds)
        ):
            parser.error(
                "--take sets the moment, flock, warmup, duration and spectacle schedule"
            )
        take = FLOCK_TAKES[args.take]
        args.moment = take.moment + take.at + take.lead
        args.warmup, args.seconds = take.lead, take.seconds
        args.flock = take.flock
    else:
        args.moment = 165900 if args.moment is None else args.moment
        args.warmup = 60 if args.warmup is None else args.warmup
        args.seconds = 1200 if args.seconds is None else args.seconds
        args.flock = 2048 if args.flock is None else args.flock
    if args.warmup < 0 or args.seconds < 2 or args.baseline <= 0:
        parser.error("Invalid duration")
    try:
        _, args.outputs, _ = settings(args.layout, args.cap, args.refresh)
    except ValueError as error:
        parser.error(str(error))
    args.binary = args.binary.resolve()
    return args


def run(args):
    args.output.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with wayland.desktop(root, args.output) as env:
            modes = configure(env, args.outputs, layout=args.layout)
            result = visit(args, env, root, modes)
    (args.output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    for panel in result["panels"]:
        info = panel["presentation"]
        print(
            info["presented"],
            "presented,",
            info["discarded"],
            "discarded,",
            info["interval_ms"],
        )


if __name__ == "__main__":
    run(options())
