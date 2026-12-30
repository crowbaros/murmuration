"""Compare idle light, live presentation and withdrawal on private Wayland outputs."""

import argparse
import csv
import re
import resource
import subprocess
import sys
import tempfile
import time
from itertools import pairwise
from pathlib import Path

# This file lives under native/evidence/flight/DATE.
NATIVE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(NATIVE.parents[2] / "engine/tests"))
sys.path.insert(0, str(NATIVE.parent / "trial"))
from report import cadence
from startup import COLUMNS, readable, trial
from wayland import desktop, stop


def sway(env, action):
    subprocess.run(["swaymsg", "-q", action], env=env, check=True, timeout=5)


def sample(env, panel):
    ppm = subprocess.check_output(
        ["grim", "-t", "ppm", "-o", f"HEADLESS-{panel + 1}", "-"], env=env, timeout=5
    )
    end = time.monotonic_ns()
    header, size, maximum, rgb = ppm.split(b"\n", 3)
    if (header, size, maximum) != (b"P6", b"640 360", b"255") or len(rgb) != 691200:
        raise ValueError("Unexpected screen image")
    return end, rgb


def light(player, pack, env, table, build):
    args = [
        player,
        "watch",
        "--pack",
        pack,
        "--stats",
        "--mirror",
        "--speed",
        "25",
        "--moment",
        "383600",
        "--weather",
        "clearing",
        "--natural",
        "--locked",
        "--idle",
        "--fps",
        "30",
        "--highlights",
        "61",
        "--stop-after",
        "3",
    ]
    with subprocess.Popen(args, env=env, stderr=subprocess.PIPE, bufsize=0) as child:
        try:
            report = b""
            while b" frame=1 " not in report:
                readable(child.stderr)
                part = child.stderr.read(4096)
                if not part or len(report) > 65536:
                    raise RuntimeError("No opening frame")
                report += part
            start = time.monotonic_ns()
            for ms in [*range(0, 1501, 150), 1750, 2000]:
                time.sleep(max(0, ms / 1000 - (time.monotonic_ns() - start) / 1e9))
                for panel in (0, 1):
                    while True:
                        before = time.monotonic_ns()
                        end, rgb = sample(env, panel)
                        if any(rgb):
                            break
                        if ms or end - start > 500_000_000:
                            raise RuntimeError("No visible picture")
                    table.writerow(
                        (
                            build,
                            panel,
                            ms,
                            round((before - start) / 1e6, 2),
                            round((end - start) / 1e6, 2),
                            max(rgb),
                            round(sum(rgb) / len(rgb), 3),
                        )
                    )
            if child.wait(timeout=6):
                raise RuntimeError("Player did not leave on its timer")
        finally:
            stop(child)


def playback(player, pack, env, record, frames, key, folder):
    fps = key[-1]
    times = folder / "frames.csv"
    feedback = folder / "feedback.csv"
    args = [
        player,
        "watch",
        "--pack",
        pack,
        "--stats",
        "--idle",
        "--fullscreen",
        "--adaptive",
        "--moment",
        "209076",
        "--seed",
        "9801",
        "--natural",
        "--stop-after",
        "4",
        "--flock",
        "2048" if fps == 60 else "1024",
        "--fps",
        str(fps),
        "--timings",
        times,
        "--feedback",
        feedback,
    ]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    run = subprocess.run(args, env=env, capture_output=True, check=True, timeout=30)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)
    with times.open() as stream:
        sent = list(csv.DictReader(stream))
    with feedback.open() as stream:
        answers = {r["frame"]: r for r in csv.DictReader(stream)}
    presented = []
    for i, frame in enumerate(sent, 1):
        if (frame["panel"], frame["width"], frame["height"], int(frame["frame"])) != (
            "0",
            "3840",
            "2160",
            i,
        ):
            raise ValueError("Expected consecutive native 4K pictures")
        result = answers.get(frame["frame"], {"status": "pending", "relative_ns": ""})
        if result["status"] == "presented":
            presented.append((i, int(result["relative_ns"])))
        frames.writerow(
            (
                *key,
                i,
                frame["elapsed_ms"],
                frame["world_s"],
                frame["detail"],
                result["status"],
                result["relative_ns"],
            )
        )
    if not presented or presented[-1][1] - presented[0][1] < 3_800_000_000:
        raise ValueError("Incomplete presentation data")
    stats = re.search(rb"prepare_ms=([\d.]+)", run.stderr)
    if not stats or b"visit timer elapsed" not in run.stderr:
        raise ValueError("Missing launch or timer report")
    intervals = [
        (b, (end - start) / 1e6)
        for (_, start), (b, end) in pairwise(presented)
        if end - presented[0][1] <= 1_200_000_000
    ]
    entry = cadence(intervals, fps)
    record.writerow(
        (
            *key,
            stats[1].decode(),
            sent[0]["elapsed_ms"],
            round(cpu * 1000, 2),
            len(sent),
            len(presented),
            len(answers) - len(presented),
            len(intervals),
            entry["over_125"],
            *entry["interval_ms"].values(),
        )
    )


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("task", choices=["light", "play", "leave"])
    args.add_argument("dest", type=Path)
    args.add_argument("pack", type=Path)
    args.add_argument("players", type=Path, nargs="+")
    args.add_argument("--rounds", type=int, default=4)
    options = args.parse_args()
    if options.rounds < 1:
        args.error("Choose at least one round")
    dest = options.dest
    dest.mkdir(mode=0o700)
    players = list(enumerate([p.resolve() for p in options.players], start=1))
    pack = options.pack.resolve()
    mode = options.task
    with tempfile.TemporaryDirectory() as tmp, (dest / f"{mode}.csv").open("x") as out:
        root = Path(tmp)
        results = csv.writer(out, lineterminator="\n")
        with desktop(root, root) as env:
            if mode == "light":
                for i, hz in enumerate((60, 75)):
                    sway(
                        env,
                        f"output HEADLESS-{i + 1} mode 640x360@{hz}Hz scale 1 pos {640 * i} 0",
                    )
                results.writerow(
                    [
                        "build",
                        "panel",
                        "target_ms",
                        "from_ms",
                        "to_ms",
                        "peak",
                        "mean_rgb",
                    ]
                )
                for build, player in players:
                    light(player, pack, env, results, build)
                return
            if mode == "leave":
                results.writerow(COLUMNS)
                for n in range(options.rounds):
                    signal = "byte" if n % 2 else "eof"
                    for trigger in ("first", "blanked"):
                        for build, player in (
                            players[::-1] if n % 4 in (1, 2) else players
                        ):
                            with tempfile.TemporaryDirectory(dir=root) as folder:
                                row = trial(
                                    player, pack, env, trigger, signal, Path(folder)
                                )
                                results.writerow((n + 1, build, trigger, signal, *row))
                                out.flush()
                return
            sway(env, "output HEADLESS-2 disable")
            sway(env, "output HEADLESS-1 mode 3840x2160@60Hz scale 1 pos 0 0")
            results.writerow(
                [
                    "round",
                    "build",
                    "fps",
                    "prepare_ms",
                    "first_ms",
                    "cpu_ms",
                    "submitted",
                    "presented",
                    "discarded",
                    "intervals",
                    "outside",
                    "median_ms",
                    "p95_ms",
                    "p99_ms",
                    "maximum_ms",
                ]
            )
            with (dest / "frames.csv").open("x") as log:
                frames = csv.writer(log, lineterminator="\n")
                frames.writerow(
                    [
                        "round",
                        "build",
                        "fps",
                        "frame",
                        "elapsed_ms",
                        "world_s",
                        "detail",
                        "status",
                        "relative_ns",
                    ]
                )
                for n in range(options.rounds):
                    for fps in (30, 60) if n % 2 == 0 else (60, 30):
                        for build, player in (
                            players[::-1] if n % 4 in (1, 2) else players
                        ):
                            key = (n + 1, build, fps)
                            playback(player, pack, env, results, frames, key, root)
                            print("Finished", *key, flush=True)
                            log.flush()
                            out.flush()


if __name__ == "__main__":
    main()
