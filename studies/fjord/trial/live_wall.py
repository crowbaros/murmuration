import argparse
import json
import math
import re
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

from builds import sha
from controls import keys
from measure import wayland
from opening import snapshot
from playback import prepared
from report import rows
from windows import LAYOUTS, configure

CASES = {
    "pair": ("encounter", 691, 33.715),
    "triple": ("great", 691, 9.6),
    "stacked": ("passage", 691, 10.36),
    "portrait": ("awakening", 1083, 22.8),
    "mixed": ("encounter", 691, 18.8),
    "rotated": ("gathering", 590, 40),
    "ultrawide": ("eclipse", 7632, 11.5),
    "8k": ("landing", 1275, 21.7),
}


def geometry(panels, stacked):
    scale = max(s for _, _, _, s in panels)
    left = top = 0
    boxes = []
    for w, h, _, s in panels:
        width, height = w * scale / s, h * scale / s
        if not width.is_integer() or not height.is_integer():
            raise ValueError("Expected integral crops for this comparison")
        box = left, top, left + int(width), top + int(height)
        boxes.append(box)
        if stacked:
            top = box[3]
        else:
            left = box[2]
    return (max(b[2] for b in boxes), max(b[3] for b in boxes)), boxes


def portrait_panel(size, boxes):
    width, height = size

    def order(box):
        x, y, right, bottom = box
        aperture = min(5 * (right - x), 12 * (bottom - y))
        distance = (x + right - width) ** 2 + (y + bottom - height) ** 2
        return -aperture, distance, box

    x, y, right, bottom = min(boxes, key=order)
    return [x, y, right - x, bottom - y]


def reference_flags(size, boxes):
    width, height = size
    flags = ["--size", f"{width}x{height}"]
    x, y, w, h = portrait_panel(size, boxes)
    if (x, y, w, h) != (0, 0, width, height):
        flags.extend(["--portrait-area", f"{w}x{h}+{x}+{y}"])
    return flags


def held(log, frames, count, *, paused=False):
    starts = re.findall(r"paused=true .*? submissions=(\d+)", log)
    if paused:
        starts.insert(0, "0")
    if len(starts) != 2:
        raise ValueError("Expected a pause and a change of camera")
    a, b = map(int, starts)
    times = set()
    for start, end in ((a, b), (b, math.inf)):
        pictures = [r for r in frames if start < int(r["submission"]) <= end]
        if {int(r["panel"]) for r in pictures} != set(range(count)):
            raise ValueError("Missing one or more held views")
        times.update(float(r["world_s"]) for r in pictures)
    if len(times) != 1:
        raise ValueError("The held views show different times")
    return times.pop()


def compare(whole, picture, box):
    crop = whole.crop(box)
    exact = picture.size == crop.size
    if not exact:
        size = tuple(max(1, n // 8) for n in picture.size)
        crop = crop.resize(size, Image.Resampling.BOX)
        picture = picture.resize(size, Image.Resampling.BOX)
    delta = np.abs(np.asarray(crop, dtype=np.int16) - np.asarray(picture))
    peak = delta.max(axis=2)
    error = float(delta.mean())
    outside = float(np.mean(peak > 12))
    if error >= (0.6 if exact else 1.5) or outside >= 0.01:
        raise ValueError(
            f"Unexpected live image at {box}, error {error}, above 12 {outside}"
        )
    return {
        "compared": picture.size,
        "mean": error,
        "peak": int(peak.max()),
        "over_12": outside,
    }


def panel_reference(command, path, picture, box):
    left, top, right, bottom = box
    width, height = picture.size
    subprocess.run(
        [
            *command,
            "--panels",
            f"{right - left}x{bottom - top}+{left}+{top}",
            "--panel-size",
            f"{width}x{height}",
            "--output",
            path,
        ],
        check=True,
        timeout=90,
    )
    with Image.open(path) as reference:
        if reference.size != picture.size:
            raise ValueError("Panel reference does not match the output resolution")
        return compare(reference.convert("RGB"), picture, (0, 0, width, height))


def collect(env, runtime, panels, folder, target, log, player):
    def ready():
        if player.poll() is not None:
            raise RuntimeError("The flight closed before the first turn")
        text = log.read_text()
        if target is None:
            return all(f"panel={i} frame=1 " in text for i in range(len(panels)))
        return re.search(r"panel=0 frame=60 time=([.0-9]+)", text)

    wayland.wait(ready, "No live panorama", timeout=45)
    if target is None:
        time.sleep(0.4)
    else:
        wait = round(1000 * (target - float(ready()[1])))
        if not 0 < wait < 2000:
            raise ValueError("Missed the target time")
        subprocess.run(
            ["wtype", "-s", str(wait), "-k", "space", "-s", "400"],
            env=env,
            timeout=5,
            check=True,
        )
    for camera in ("moving", "shore"):
        if camera == "shore":
            keys(env, "c")
        for index, (width, height, _, scale) in enumerate(panels):
            with snapshot(env, runtime, index + 1, scale) as image:
                if image.size != (width, height):
                    raise ValueError(f"Unexpected panel size {image.size}")
                image.save(folder / f"{camera}-{index}.png", compress_level=1)
    keys(env, "Escape")
    if player.wait(timeout=6):
        raise RuntimeError("The flight failed to close")


def exercise(args, name):
    folder = args.output / name
    folder.mkdir()
    cue, moment, at = CASES[name]
    outputs = (
        [(1920, 1080, 60, 1), (2560, 1440, 60, 1.25)]
        if name == "rotated"
        else LAYOUTS[name][1]
    )
    log = folder / "runtime.log"
    timings = folder / "windows.csv"
    if args.steering:
        cue, moment, at = None, 383600, 0
        flags = ["--flock", "2048", "--natural", "--weather", "fair"]
        start = ["--paused"]
    else:
        flags = ["--cue", cue]
        start = ["--at", str(at - 2)]
    flight = ["--pack", args.pack, *flags, "--moment", str(moment)]
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), folder) as env,
    ):
        configure(env, outputs, layout=name)
        if name == "rotated":
            subprocess.run(
                ["swaymsg", "-q", "output HEADLESS-2 transform 90"],
                env=env,
                check=True,
                timeout=5,
            )
            w, h, hz, scale = outputs[1]
            outputs[1] = h, w, hz, scale
        size, boxes = geometry(outputs, name == "stacked")
        command = [
            args.binary,
            *flight,
            *start,
            "--span",
            "--stats",
            "--timings",
            timings,
        ]
        with (
            log.open("w") as stream,
            subprocess.Popen(command, env=env, stdout=stream, stderr=stream) as player,
        ):
            try:
                target = None if args.steering else moment + at
                collect(env, Path(tmp), outputs, folder, target, log, player)
            finally:
                wayland.stop(player)
    runtime = log.read_text()
    prepared(runtime)
    frames = list(rows(timings))
    first = frames[: len(outputs)]
    if len({r["submission"] for r in first}) != 1 or sorted(
        (int(r["panel"]), int(r["width"]), int(r["height"])) for r in first
    ) != [(i, w, h) for i, (w, h, _, _) in enumerate(outputs)]:
        raise ValueError("First submission missed the requested native panel sizes")
    instant = held(runtime, frames, len(outputs), paused=args.steering)
    if args.steering and (
        instant != moment or runtime.count("steering=2048 tick=0") < len(outputs)
    ):
        raise ValueError("Expected the opening pose of the steering bank")
    if abs(instant - moment - at) > 0.2:
        raise ValueError("The held views miss the target time")
    result = {"cue": cue, "world_s": instant, "canvas": size, "boxes": boxes}
    if args.steering:
        result["steering"] = 2048
    for camera in ("moving", "shore"):
        path = folder / f"{camera}-whole.png"
        flags = ["--locked"] if camera == "shore" else []
        command = [
            args.binary,
            "still",
            *flight,
            "--at",
            str(instant - moment),
            *reference_flags(size, boxes),
            *flags,
        ]
        subprocess.run([*command, "--output", path], check=True, timeout=90)
        result[camera] = []
        with Image.open(path) as image:
            whole = image.convert("RGB")
        for index, box in enumerate(boxes):
            with Image.open(folder / f"{camera}-{index}.png") as image:
                picture = image.convert("RGB")
                check = {"output": picture.size, **compare(whole, picture, box)}
                if args.native_panels:
                    panel = folder / f"{camera}-{index}-native.png"
                    check["native"] = panel_reference(command, panel, picture, box)
                result[camera].append(check)
        print(name, camera, instant, result[camera], flush=True)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for field in ("binary", "pack", "output"):
        cli.add_argument(field, type=lambda value: Path(value).resolve())
    cli.add_argument("--layouts", choices=list(CASES), nargs="+", default=list(CASES))
    cli.add_argument(
        "--steering",
        action="store_true",
        help="Hold the same opening pose of 2,048 steering birds on every layout",
    )
    cli.add_argument(
        "--native-panels",
        action="store_true",
        help="Also check each panel against an independent render at its exact output size",
    )
    options = cli.parse_args()
    options.output.mkdir(parents=True)
    summary = {
        "executable": sha(options.binary),
        "pack": sha(options.pack),
        "layouts": {},
    }
    for layout in options.layouts:
        summary["layouts"][layout] = exercise(options, layout)
        (options.output / "summary.json").write_text(
            json.dumps(summary, indent=2) + "\n"
        )
