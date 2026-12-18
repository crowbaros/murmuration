import argparse
import json
import math
import re
import subprocess
import tempfile
from itertools import groupby
from pathlib import Path

from measure import sha, wayland
from report import rows
from windows import configure, feedback_log, presentation

SIZES = [(7680, 4320), (1280, 720)]
RATE = 180


def survey(stamps, log):
    frames = list(
        re.finditer(
            r"panel=0 frame=(\d+) time=\S+ paths=\d+ detail=(\w+) "
            r"interval_ms=\S+ elapsed_ms=\S+ target_ms=([.\d]+)",
            log,
        )
    )
    sampled = []
    for record in frames:
        number = int(record[1])
        period = float(record[3])
        if not 1000 / RATE - 1e-5 <= period <= 1000 / 30 + 1e-5:
            raise ValueError("Frame budget outside the requested range")
        row = stamps[number - 1]
        if int(row["frame"]) != number or row["detail"] != record[2]:
            raise ValueError("Frame log and client table disagree")
        size = (int(row["width"]), int(row["height"]))
        sampled.append((number, size, record[2], round(1000 / period, 3)))
    if [s[0] for s in sampled] != [1, *range(60, len(stamps) + 1, 60)]:
        raise ValueError("Expected one report every sixty frames")
    if [size for size, _ in groupby(s[1] for s in sampled)] != SIZES:
        raise ValueError("Unexpected output change")
    return sampled


def check(result):
    start = (SIZES[0], "Full", RATE)
    finish = (SIZES[1], "Full", RATE)
    if result[0][1:] != start or result[-1][1:] != finish:
        raise ValueError("Did not start and finish at full quality")
    if not any(s[1] == SIZES[0] and s[3] < RATE for s in result):
        raise ValueError("The first view did not force a lower frame rate")
    if not any(s[1] == SIZES[1] and s[3] < RATE for s in result):
        raise ValueError("The second view did not inherit the lower frame rate")
    if any(s[3] < RATE and s[2] != "Low" for s in result):
        raise ValueError("The cap fell before detail reached low")


def analyze(folder):
    stamps = list(rows(folder / "windows.csv"))
    for i, row in enumerate(stamps, start=1):
        if (
            int(row["frame"]) != i
            or int(row["panel"]) != 0
            or int(row["submission"]) != i
        ):
            raise ValueError("Expected one submission per frame")
    feedback = feedback_log(
        folder / "feedback.csv", {(0, i, i) for i in range(1, len(stamps) + 1)}
    )
    observations = survey(stamps, (folder / "runtime.log").read_text())
    check(observations)
    start = stamps[0]
    windows = []
    for (size, detail, fps), items in groupby(observations, lambda v: v[1:]):
        numbers = [s[0] for s in items]
        window = stamps[numbers[0] - 1 : numbers[-1]]
        a, b = window[0], window[-1]
        world = float(b["world_s"]) - float(a["world_s"])
        elapsed = (float(b["elapsed_ms"]) - float(a["elapsed_ms"])) / 1000
        if not math.isclose(elapsed, world, abs_tol=0.1):
            raise ValueError("World time drifted from the client clock")
        item = {
            "size": list(size),
            "detail": detail,
            "target_fps": fps,
            "first": numbers[0],
            "last": numbers[-1],
            "elapsed_s": round(elapsed, 5),
            "world_s": round(world, 5),
            "observed_at_s": round(float(a["world_s"]) - float(start["world_s"]), 5),
        }
        if len(window) > 2:
            result = presentation(window, fps, feedback)
            item.update(
                presented=result["presented"],
                discarded=result["discarded"],
                average_fps=result["average_fps"],
                p99_ms=result["interval_ms"]["p99"],
            )
        print(item, flush=True)
        windows.append(item)
    return windows


def exercise(args, env):
    folder = args.output
    log = folder / "runtime.log"
    command = [
        args.binary,
        "--pack",
        args.pack,
        "--cue",
        "gathering",
        "--at",
        "27",
        "--span",
        "--stats",
        "--adaptive",
        "--fps",
        str(RATE),
        "--timings",
        folder / "windows.csv",
        "--feedback",
        folder / "feedback.csv",
    ]

    def panel(size):
        configure(env, [(*size, RATE, 1)])

    panel(SIZES[0])
    with (
        log.open("w") as out,
        subprocess.Popen(command, env=env, stdout=out, stderr=out) as player,
    ):

        def reached(reduced):
            if player.poll() is not None:
                raise RuntimeError("The flight closed early")
            text = log.read_text()
            if not reduced:
                text = (
                    text.split("wall=1280x720")[-1] if "wall=1280x720" in text else ""
                )
            samples = re.findall(r"detail=(\w+) .*?target_ms=([.\d]+)", text)
            count = 6 if reduced else 8
            if len(samples) < count or len(set(samples[-count:])) != 1:
                return False
            quality, ms = samples[-1]
            if reduced:
                return quality == "Low" and float(ms) > 1000 / RATE + 0.01
            return quality == "Full" and abs(float(ms) - 1000 / RATE) < 0.01

        try:
            wayland.wait(
                lambda: reached(True), "Did not observe slower flight", timeout=60
            )
            panel(SIZES[1])
            wayland.wait(lambda: reached(False), "Did not recover", timeout=60)
            subprocess.run(
                ["wtype", "-s", "150", "-k", "Escape", "-s", "150"],
                env=env,
                check=True,
                timeout=5,
            )
            if player.wait(timeout=8):
                raise RuntimeError("The flight did not close cleanly")
        finally:
            wayland.stop(player)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("binary", "pack", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), args.output) as env,
    ):
        exercise(args, env)
    report = {
        "executable": sha(args.binary),
        "pack": sha(args.pack),
        "refresh": RATE,
        "windows": analyze(args.output),
    }
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
