"""Watch one silent, timed Fjord flight on the current Wayland outputs."""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from builds import sha
from discharge import Discharge
from inlet import pressure_counters, process_counters
from inlet_report import describe, process_usage, report
from playback import prepared
from report import rows

# Keep measuring for a few seconds after the window to allow compositor
# feedback for the last measured pictures to arrive and flush on normal exit.
TAIL = 3
OPENING = 165900
LENGTHS = {"check": (5, 10), "five": (60, 300), "twenty": (60, 1200)}
PROFILES = {"eco": (1024, 30), "balanced": (2048, 60)}
DISPLAYS = ["physical", "virtual"]
GPUS = ["integrated", "discrete", "other"]
POWER = ["battery", "ac", "unknown"]


def options(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["player", "pack", "output"]:
        parser.add_argument(name, type=Path)
    parser.add_argument("--display", required=True, choices=DISPLAYS)
    parser.add_argument("--gpu", choices=GPUS, default="other")
    parser.add_argument(
        "--power",
        choices=POWER,
        default="unknown",
        help="Select battery to measure system discharge if available",
    )
    parser.add_argument("--profile", choices=PROFILES, default="eco")
    parser.add_argument("--length", choices=LENGTHS, default="check")
    parser.add_argument("--natural", action="store_true")
    parser.add_argument("--locked", action="store_true")
    parser.add_argument(
        "--pressure",
        action="store_true",
        help="Record system-wide CPU, memory and I/O waits from Linux PSI",
    )
    return parser.parse_args(argv)


def direction(args):
    warmup, seconds = LENGTHS[args.length]
    birds, cap = PROFILES[args.profile]
    return [
        "--span",
        "--idle",
        "--stats",
        "--adaptive",
        "--flock",
        str(birds),
        "--fps",
        str(cap),
        "--moment",
        str(OPENING - warmup),
        "--seed",
        "9801",
        "--stop-after",
        str(warmup + seconds + TAIL),
        *(["--natural"] if args.natural else []),
        *(["--locked"] if args.locked else []),
    ]


def displays(text):
    counts = re.findall(r"^outputs=(\d+)$", text, re.MULTILINE)
    if len(counts) != 1 or not 1 <= int(counts[0]) <= 8:
        raise ValueError("The set of outputs was missing or changed")
    modes = [None] * int(counts[0])
    reports = re.findall(
        r"^display=(\d+) pixels=(\d+)x(\d+) scale=([\d.]+) refresh_mhz=(\d+)$",
        text,
        re.MULTILINE,
    )
    for panel, width, height, scale, refresh in reports:
        index = int(panel)
        screen = {"width": int(width), "height": int(height), "refresh": int(refresh)}
        mode = {"current_mode": screen, "scale": float(scale)}
        if index >= len(modes) or min(screen.values()) <= 0 or float(scale) <= 0:
            raise ValueError("Invalid output size, scale or reported refresh rate")
        if modes[index] is not None and modes[index] != mode:
            raise ValueError("A screen mode changed during the visit")
        modes[index] = mode
    if not all(modes):
        raise ValueError("Missing screen measurements")
    return modes


def hold(start, second):
    time.sleep(max(0, start + second - time.monotonic()))


def baseline(meter, seconds):
    if not meter:
        return []
    print("Measuring the desktop before the flight.", flush=True)
    samples = []
    start = time.monotonic()
    for i in range(seconds):
        hold(start, i)
        watts = meter.read()
        if meter.reason:
            print(meter.reason, "Continuing with timing only.", flush=True)
            break
        samples.append((time.monotonic() - start, watts))
    if not meter.reason:
        hold(start, seconds)
    return samples


def first_picture(proc, log):
    end = time.monotonic() + 90
    while proc.poll() is None:
        if re.search(r"^panel=\d+ frame=1 ", log.read_text(), re.MULTILINE):
            return
        if time.monotonic() >= end:
            raise TimeoutError("No first picture within 90 seconds")
        time.sleep(0.02)
    raise RuntimeError(
        "The flight could not start. Check Wayland presentation feedback, Vulkan and the pack."
    )


def play(command, folder, log, meter, duration, *, pressure=False):
    samples = []
    with (
        log.open("w") as stream,
        (folder / "process.csv").open("x") as data,
        subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=stream, stderr=stream
        ) as proc,
    ):
        try:
            first_picture(proc, log)
            start = time.monotonic()
            writer = csv.writer(data, lineterminator="\n")
            first = pressure_counters() if pressure else {}
            writer.writerow(["second", "elapsed_s", "cpu_s", "peak_kib", *first])
            for second in range(duration + 1):
                hold(start, second)
                if proc.poll() is not None:
                    raise RuntimeError(
                        "The visit ended before the measurement was complete."
                    )
                cpu, peak = process_counters(proc.pid)
                # Keep only time spent waiting since the first picture.
                current = pressure_counters() if first and second else first
                changes = [current[key] - first[key] for key in first]
                writer.writerow([second, time.monotonic() - start, cpu, peak, *changes])
                if meter and second < duration:
                    watts = meter.read()
                    samples.append((time.monotonic() - start, watts))
            if proc.wait(timeout=TAIL + 12):
                raise RuntimeError("The player could not finish the visit.")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    if "visit timer elapsed" not in log.read_text():
        raise RuntimeError("The visit stopped before the timer elapsed.")
    return samples


@contextmanager
def readings(target):
    """Write privately during the flight. Keep partial numeric logs on dismissal."""
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        try:
            yield scratch
        finally:
            for name in ("windows.csv", "feedback.csv", "process.csv"):
                if (scratch / name).is_file():
                    shutil.move(scratch / name, target / name)


def verify_window(row, seconds):
    if (
        abs(float(row["start_s"]) - OPENING) > 0.5
        or abs(float(row["end_s"]) - (OPENING + seconds)) > 0.5
    ):
        raise ValueError("The measured flight missed its opening or closing time")


def visit(args):
    if not os.environ.get("WAYLAND_DISPLAY"):
        raise ValueError("Start this check from a Wayland session.")
    warmup, seconds = LENGTHS[args.length]
    flight = direction(args)
    if args.pressure:
        # Fail before opening a window if this kernel does not expose PSI.
        try:
            pressure_counters()
        except (OSError, ValueError) as exc:
            raise ValueError(
                "Linux pressure readings unavailable. Omit --pressure."
            ) from exc
    binary, pack = sha(args.player), sha(args.pack)
    args.output.mkdir(mode=0o700)
    target = args.output / "readings"
    target.mkdir()
    meter = Discharge() if args.power == "battery" else None
    idle = baseline(meter, warmup)
    with readings(target) as scratch:
        log = scratch / "runtime.log"
        state = scratch / "weather"
        command = [
            args.player.resolve(),
            "watch",
            "--pack",
            args.pack.resolve(),
            *flight,
            "--state",
            state,
            "--timings",
            scratch / "windows.csv",
            "--feedback",
            scratch / "feedback.csv",
        ]
        print("Watching on all screens. Input ends the visit early.", flush=True)
        active = play(
            command, scratch, log, meter, warmup + seconds, pressure=args.pressure
        )
        text = log.read_text()
        modes = displays(text)
        birds, _ = PROFILES[args.profile]
        ticks = [int(n) for n in re.findall(rf"steering={birds} tick=(\d+)", text)]
        if not ticks or ticks != sorted(ticks):
            raise ValueError("Missing or reversed steering clock")
        (checkpoint,) = state.glob("*.json")
        summary = {
            "binary": binary,
            "pack": pack,
            "warmup": warmup,
            "seconds": seconds,
            "flight": flight,
            "pipelines": prepared(text),
            "last_reported_tick": ticks[-1],
            "weather_steps": json.loads(checkpoint.read_text())["clock"][
                "simulation_steps"
            ],
            "captures_s": {},
            "panels": [{"mode": m} for m in modes],
        }
        (scratch / "summary.json").write_text(json.dumps(summary))
        meta = describe(scratch)
    meta["declared"] = {
        "display": args.display,
        "gpu": args.gpu,
        "power": args.power,
        "profile": args.profile,
        "length": args.length,
    }
    if meter:
        meta["discharge"] = meter.summary(idle, active, warmup, seconds)
    timing_only = False
    try:
        process_usage(target / "process.csv", warmup, seconds)
    except ValueError:
        timing_only = True
        print("Incomplete process readings. Omitting CPU and memory estimates.")
    if (sha(args.player), sha(args.pack)) != (binary, pack):
        raise ValueError("The player or pack changed during the visit.")
    result = target / "visit.json"
    result.write_text(json.dumps(meta, indent=2, allow_nan=False) + "\n")
    tables = args.output / "tables"
    report(tables, [target], timing_only=timing_only)
    for row in rows(tables / "live.csv"):
        verify_window(row, seconds)
        print(
            f"Screen {int(row['panel']) + 1} · {row['width']} × {row['height']} · "
            f"{row['fps']} fps · {row['within_125_pct']}% within 1.25× budget · "
            f"{row['hitches']} hitches · longest interval {float(row['maximum_ms']):.2f} ms"
        )
    if meter:
        draw = meta["discharge"]
        if "unavailable" in draw:
            print(draw["unavailable"])
        else:
            print(
                f"Battery drain {draw['flight_w']} W · {draw['extra_w']} W above the desktop"
            )
    else:
        print("Power unavailable. No battery measurement was requested.")


if __name__ == "__main__":
    try:
        visit(options())
    except (ValueError, RuntimeError) as problem:
        raise SystemExit(str(problem)) from None
    except FileExistsError:
        raise SystemExit("Use a new output directory.") from None
    except (TimeoutError, subprocess.TimeoutExpired):
        raise SystemExit("The player did not start or stop in time.") from None
    except OSError:
        raise SystemExit(
            "Check the player, pack and access to local storage."
        ) from None
