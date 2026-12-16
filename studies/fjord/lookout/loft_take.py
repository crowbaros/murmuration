import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import finish
import gaze
from check_loft import CAMERAS
from check_motion import check
from choreography import FPS, MARKS, SECONDS

sys.path.append(str(Path(__file__).resolve().parents[1] / "trial"))
from builds import sha
from measure import wayland
from screening import capture
from windows import configure

WARNINGS = (
    "WARNING: xdg-toplevel-icon protocol not found! Cannot set window icon.",
    "WARNING: FIFO protocol not found! Frame pacing will be degraded.",
)


def flags(binary, project, size, request, script="tools/picture.gd"):
    width, height = size
    return [
        binary,
        "--path",
        project,
        "--display-driver",
        "wayland",
        "--rendering-driver",
        "vulkan",
        "--rendering-method",
        "forward_plus",
        "--render-thread",
        "safe",
        "--audio-driver",
        "Dummy",
        "--disable-vsync",
        "--resolution",
        f"{width}x{height}",
        "--fullscreen",
        "--script",
        script,
        "--",
        request,
    ]


def verify_log(text, title, count):
    lines = text.splitlines()
    if (
        not any("Vulkan " in line and "Forward+" in line for line in lines)
        or f"{title} complete · {count}" not in lines
        or "ERROR:" in text
        or any("WARNING:" in line and line not in WARNINGS for line in lines)
    ):
        raise RuntimeError("Check the Godot capture log")


def receive(directory, index, size, player):
    path = directory / f"{index:04d}.rgba"
    deadline = time.monotonic() + (120 if index == 0 else 60)
    while not path.is_file():
        if player.poll() is not None and not path.is_file():
            raise RuntimeError(f"Missing frame {index}")
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Waiting for frame {index}")
        time.sleep(0.004)
    data = path.read_bytes()
    if len(data) != size[0] * size[1] * 4:
        raise ValueError(f"Short frame {index}")
    path.unlink()
    return data


def validate_picture(data, size, track, index):
    w, h = size
    pixels = np.frombuffer(data, np.uint8).reshape(h, w, 4)[:, :, :3]
    position = gaze.project(index / FPS, track)
    u, v, r = position
    x, y = round(u * w), round(v * h)
    d = round(r * w * 2.2)
    patch = pixels[y - d : y + d + 1, x - d : x + d + 1]
    j, i = np.ogrid[-d : d + 1, -d : d + 1]
    area = np.hypot(i, j) < 0.62 * r * w
    luma = patch @ gaze.LUMA
    return [
        gaze.eye(pixels, position),
        float(luma[area].max()),
        float(luma[area].mean()),
    ]


def render(
    binary,
    project,
    env,
    folder,
    scratch,
    title,
    codec,
    steps,
    size=finish.SIZE,
    settle=2,
):
    folder.mkdir()
    name = CAMERAS[title]
    width, height = size
    path = folder / f"godot-{name}.mp4"
    request = folder / "job.json"
    job = {
        "width": width,
        "height": height,
        "destination": str(folder),
        "steps": steps,
        "stills": sorted(MARKS.keys() & set(steps)),
        "cameras": [title],
        "settle": settle,
        "scratch": str(scratch),
    }
    request.write_text(json.dumps(job) + "\n")
    log = folder / "godot.log"
    readings = []
    with log.open("x") as out, (folder / "encode.log").open("x") as err:
        player = subprocess.Popen(
            flags(binary, project, size, request), env=env, stdout=out, stderr=out
        )
        try:
            command = capture.encode(path, size, codec, "pipe:0")
            encoder = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=err)
            try:
                with encoder.stdin as stream:
                    for count, index in enumerate(steps):
                        data = receive(scratch, count, size, player)
                        readings.append(validate_picture(data, size, name, index))
                        if index in MARKS:
                            png = folder / f"{title}-{index:03d}.png"
                            raw = np.frombuffer(data, np.uint8).reshape(
                                height, width, 4
                            )
                            with Image.open(png) as still:
                                if not np.array_equal(
                                    raw[:, :, :3], np.asarray(still.convert("RGB"))
                                ):
                                    raise ValueError(
                                        f"Film and still differ at {index}"
                                    )
                        stream.write(data)
                        if (count + 1) % 120 == 0:
                            print(title, count + 1, flush=True)
                if encoder.wait(timeout=120):
                    raise RuntimeError("Check the encoding log")
            finally:
                wayland.stop(encoder)
            if player.wait(timeout=30):
                raise RuntimeError("Check the Godot capture log")
        finally:
            wayland.stop(player)
    verify_log(log.read_text(), title, len(steps))
    report = {
        "camera": title,
        "sha256": sha(path),
        "stream": finish.describe(path, size, len(steps)),
        "eye": readings,
        "stills": {i: sha(folder / f"{title}-{i:03d}.png") for i in job["stills"]},
        "draws": settle,
    }
    if steps == list(range(FPS * SECONDS)):
        report["blinks"] = gaze.blinks([item[0] for item in readings])
        if name == "fixed":
            report["bill"] = check(
                folder / f"{title}-099.png", folder / f"{title}-339.png"
            )
    (folder / "check.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(title, "verified", len(steps), "frames", flush=True)


def take(binary, project, output, title, codec, steps=None, size=finish.SIZE, settle=2):
    if steps is None:
        steps = list(range(FPS * SECONDS))
    if not (project / "Lookout.tscn").is_file():
        raise ValueError("Build the Godot scene first")
    output.mkdir(parents=True)
    with (
        TemporaryDirectory() as station,
        TemporaryDirectory() as raw,
        wayland.desktop(Path(station), output) as env,
    ):
        configure(env, [(*size, FPS, 1)])
        for key in (
            "HOME",
            "XDG_STATE_HOME",
            "XDG_CONFIG_HOME",
            "XDG_DATA_HOME",
            "XDG_CACHE_HOME",
        ):
            place = Path(station) / key
            place.mkdir()
            env[key] = str(place)
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)
        render(
            binary,
            project,
            env,
            output / CAMERAS[title],
            Path(raw),
            title,
            codec,
            steps,
            size,
            settle,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("godot", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("camera", choices=CAMERAS)
    parser.add_argument("--codec", choices=("libx264", "h264_nvenc"), default="libx264")
    args = parser.parse_args()
    take(
        args.godot.resolve(),
        args.project.resolve(),
        args.output.resolve(),
        args.camera,
        args.codec,
    )
