"""Pause an ordinary live flight on two private mirrors and prove the last second."""

import argparse
import csv
import hashlib
import json
import math
import signal
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from builds import sha
from long_visit import FPS, SIZE, probe_file, verify_timeline
from measure import wayland
from windows import configure

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio"))
from check_capture import encoder_copy, pixels
from scene import Scene, capture_time, command

OPENING = 165900
PAUSE = {"moving": 1061.1, "shore": 1196.0}
CANVAS = "1920x1080"
STRIDE = SIZE[0] * SIZE[1] * 4


def opening(view):
    return Scene(
        light="Custom",
        custom_time=OPENING,
        weather="Changing",
        fixed=view == "shore",
        spectacles="Occasional" if view == "shore" else "None",
        display="Mirror",
        quality="Balanced",
    )


def run(player, pack, args):
    return subprocess.run(
        command(player, pack, args), capture_output=True, check=True, timeout=720
    ).stdout


def hold(flight, report, scene, folder):
    """Only request retakes when the player can reproduce the picture."""
    wayland.wait(
        lambda: flight.poll() is not None or "shot-ready\n" in report.read_text(),
        "player did not return after F12",
        timeout=90,
    )
    data = report.read_bytes()
    moment = scene.picture_scene(data)
    if moment is None:
        if b"snapshot=" in data or b"shot-ready" in data or flight.wait(10):
            raise ValueError("Invalid picture report")
        return None
    if b"shot-ready\n" not in data or flight.poll() is not None:
        raise ValueError("The player gave a time but released the flock")
    if moment != replace(scene, mark=moment.mark):
        raise ValueError("Changed the opening while taking a picture")
    print(f"F12 at {moment.mark}", flush=True)
    for i, (camera, name) in enumerate(
        ((scene, "same.png"), (replace(scene, fixed=not scene.fixed), "other.png")), 2
    ):
        start = monotonic()
        flight.stdin.write(camera.retake(folder / name, CANVAS))
        flight.stdin.flush()

        def ready(count=i):
            return (
                flight.poll() is not None
                or report.read_text().splitlines().count("shot-ready") == count
            )

        wayland.wait(ready, "no retake", timeout=120)
        if flight.poll() is not None:
            raise ValueError("The held flight ended before the next picture")
        print(f"{name} ready in {monotonic() - start:.2f} s", flush=True)
    flight.stdin.write(scene.retake(folder / "preview.mp4", CANVAS, 1))
    flight.stdin.close()
    if flight.wait(180) or b"lead=0 total=" in report.read_bytes():
        raise ValueError("The held clip failed or steered again from launch")
    return moment


def fly(flight, start, after, stall_ms):
    """Interrupt only the player we launched, keeping the compositor running."""

    def until(seconds):
        try:
            flight.wait(timeout=max(0, start + seconds - monotonic()))
        except subprocess.TimeoutExpired:
            return
        raise ValueError("The live flight ended before the pause")

    if stall_ms:
        until(after / 2)
        try:
            flight.send_signal(signal.SIGSTOP)
            sleep(stall_ms / 1000)
        finally:
            flight.send_signal(signal.SIGCONT)
    until(after)


def mirror_pair(mirror, previous=None, *, may_be_still=False):
    """Wait for two consecutive matching pairs, reading both screens afresh."""
    last = None
    start = monotonic()

    def settled():
        nonlocal last
        left, right = mirror(1), mirror(2)
        match = left if left == right else None
        stable = match is not None and match == last
        last = match
        # Without an exact time the player ignores the first comma. Only F12
        # can confirm that case, so keep the unchanged pixels for verification.
        return stable and (
            last != previous or (may_be_still and monotonic() - start >= 4)
        )

    wayland.wait(settled, "mirrors did not settle on the requested step")
    return last


def watch(player, pack, folder, scene, after, env, stall_ms):
    def call(*args):
        return subprocess.check_output(args, env=env, timeout=20)

    def key(name):
        call("wtype", "-s", "90", "-k", name)

    def mirror(screen):
        rgb = call("grim", "-t", "ppm", "-o", f"HEADLESS-{screen}", "-")
        header = b"P6\n1920 1080\n255\n"
        if not rgb.startswith(header) or len(rgb) != len(header) + STRIDE * 3 // 4:
            raise ValueError("Unexpected mirror dimensions")
        return rgb[len(header) :]

    if env.get("WLR_BACKENDS") != "headless":
        raise ValueError("The mirror check needs a private headless desktop")
    configure(env, [(*SIZE, hz, 1) for hz in (60, 120)])
    args = scene.watch(folder / "unused") + [
        "--size",
        CANVAS,
        "--ready",
        "--snapshot",
        "--snapshot-mark",
        "--hold-shot",
        "--timings",
        str(folder / "windows.csv"),
        "--feedback",
        str(folder / "feedback.csv"),
    ]
    # Keep a keyboard on the private seat between presses, even on a long visit.
    keyboard = subprocess.Popen(["wtype", "-s", "1600000"], env=env)
    report = folder / "reports.txt"
    try:
        with report.open("x") as log, (folder / "F12.png").open("xb") as picture:
            flight = subprocess.Popen(
                command(player, pack, args),
                env=env,
                stdin=subprocess.PIPE,
                stdout=picture,
                stderr=log,
            )
            try:
                wayland.wait(
                    lambda: (
                        flight.poll() is not None
                        or "ready" in report.read_text().splitlines()
                    ),
                    "no live picture",
                    timeout=90,
                )
                start = monotonic()
                call("swaymsg", "-q", "focus output HEADLESS-1")
                print(f"Flying for {after:g} s before pausing", flush=True)
                fly(flight, start, after, stall_ms)
                if keyboard.poll() is not None:
                    raise ValueError("Lost the private keyboard")
                key("space")
                current = mirror_pair(mirror)
                (folder / "paused.rgb").write_bytes(current)
                for step in range(FPS):
                    key("comma")
                    earlier = mirror_pair(mirror, current, may_be_still=step == 0)
                    if earlier == current:
                        break
                    current = earlier
                (folder / "earlier.rgb").write_bytes(current)
                key("F12")
                return hold(flight, report, scene, folder)
            finally:
                wayland.stop(flight)
                flight.stdin.close()
    finally:
        wayland.stop(keyboard)


def rgb(frame):
    value = bytearray(STRIDE * 3 // 4)
    for channel in range(3):
        value[channel::3] = frame[channel::4]
    return value


def check_times(rows, after, mark, stall_ms=0):
    """Check both submitted times against the pause and the earlier mark."""
    times = [[], []]
    gaps = [[], []]
    for row in rows:
        panel = int(row["panel"])
        if panel not in (0, 1) or (int(row["width"]), int(row["height"])) != SIZE:
            raise ValueError("Expected two 1080p mirrors")
        stamp = float(row["world_s"]) - OPENING
        if not math.isfinite(stamp):
            raise ValueError("Expected a finite flight time")
        side = times[panel]
        if (
            stall_ms
            and side
            and stamp > side[-1]
            and side[-1] < after / 2 + 0.25
            and stamp > after / 2 - 0.25
        ):
            gaps[panel].append((float(row["interval_ms"]), (stamp - side[-1]) * 1000))
        side.append(stamp)
    for side, intervals in zip(times, gaps, strict=True):
        if not side or abs(max(side) - after) > 1:
            raise ValueError("Missing the requested live pause")
        if stall_ms:
            gap, advance = max(intervals, default=(0, 0))
            if not math.isfinite(gap) or gap < stall_ms - 1:
                raise ValueError("Missing the requested interruption on a mirror")
            print(f"Submission gap {gap:.2f} ms, world advanced {advance:.2f} ms")
        if mark is not None:
            at = capture_time(mark)
            if abs(side[-1] - at) > 1e-8 or abs(max(side) - at - 1) > 1e-8:
                raise ValueError("The mark is not one second before the pause")
    print(f"Submitted {len(times[0])} and {len(times[1])} pictures", flush=True)


def verify(player, pack, folder, scene, after, moment, stall_ms=0):
    photo = pixels(folder / "F12.png")
    if len(photo) != STRIDE or rgb(photo) != (folder / "earlier.rgb").read_bytes():
        raise ValueError("F12 differs from the two mirrors")
    with (folder / "windows.csv").open() as file:
        check_times(
            csv.DictReader(file), after, moment.mark if moment else None, stall_ms
        )
    if moment is None:
        print("PNG only. Both mirrors match. No replayable time was returned.")
        return
    start = round(capture_time(moment.mark) * FPS)
    if pixels(folder / "same.png") != photo:
        raise ValueError("The held picture differs from F12")
    verify_timeline(probe_file(folder / "preview.mp4"), 1, [], SIZE)
    # Include the opening so the recorder starts with the same steering origin.
    times = [0, *((start + i) / FPS for i in range(FPS + 1))]
    samples = [
        "record",
        *scene.arguments(),
        "--size",
        CANVAS,
        "--sample-at",
        ",".join(map(str, times)),
    ]
    reference = memoryview(run(player, pack, samples))
    raw = (folder / "preview.rgba").read_bytes()
    if (
        len(reference) != (FPS + 2) * STRIDE
        or reference[STRIDE:-STRIDE] != raw
        or raw[:STRIDE] != photo
        or rgb(reference[-STRIDE:].tobytes()) != (folder / "paused.rgb").read_bytes()
    ):
        raise ValueError("The held second differs from an independent recording")
    print("The pause and 30 encoder inputs match a flight from launch", flush=True)
    del reference
    saved = folder / "scene.json"
    saved.write_bytes(run(player, pack, moment.opening()))
    actual = run(
        player,
        pack,
        [
            "record",
            "--replay",
            str(saved),
            "--at-mark",
            "--size",
            CANVAS,
            "--frames",
            "1",
        ],
    )
    if actual != photo:
        raise ValueError("The saved scene differs from F12")
    other = replace(scene, fixed=not scene.fixed)
    pair = run(
        player,
        pack,
        [
            "record",
            *other.arguments(),
            "--size",
            CANVAS,
            "--sample-at",
            f"0,{times[1]}",
        ],
    )
    if len(pair) != 2 * STRIDE or pair[STRIDE:] != pixels(folder / "other.png"):
        raise ValueError("The opposite camera differs from a fresh approach")
    print(
        "Both cameras and the scene match. RGBA SHA-256",
        hashlib.sha256(raw).hexdigest(),
    )


def trial(player, pack, output, view, after=None, stall_ms=0):
    if after is None:
        after = PAUSE[view]
    if not 2 <= after <= 1197:
        raise ValueError("Choose a pause between 2 and 1197 seconds")
    if not 0 <= stall_ms <= 1000:
        raise ValueError("Choose a stall between 0 and 1000 milliseconds")
    output = output.resolve()
    scene = opening(view)
    build = {"player": sha(player), "pack": sha(pack), "view": view, "pause_s": after}
    if stall_ms:
        build["stall_ms"] = stall_ms
    output.mkdir(mode=0o700)
    (output / "flight.json").write_text(json.dumps(build, indent=2) + "\n")
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        # Keep the encoder wrapper out of the evidence folder.
        copy = encoder_copy(tmp / "preview.rgba")
        copy["INPUT"] = str(output / "preview.rgba")
        with wayland.desktop(tmp, tmp) as env:
            env.update(
                HOME=directory,
                XDG_CONFIG_HOME=str(tmp / "settings"),
                XDG_STATE_HOME=str(tmp / "state"),
                XDG_CACHE_HOME=str(tmp / "cache"),
                DBUS_SESSION_BUS_ADDRESS=f"unix:path={tmp}/no-bus",
                **copy,
            )
            moment = watch(player, pack, output, scene, after, env, stall_ms)
    verify(player, pack, output, scene, after, moment, stall_ms)
    return moment is not None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("player", "pack", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--view", choices=PAUSE, required=True)
    parser.add_argument("--after", type=float, help="seconds in motion before pausing")
    parser.add_argument(
        "--stall-ms",
        type=int,
        default=0,
        help="stop the private player halfway to the pause",
    )
    if not trial(**vars(parser.parse_args())):
        raise SystemExit(3)
