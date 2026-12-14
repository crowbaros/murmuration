import argparse
import json
import math
import subprocess
import tempfile
from contextlib import nullcontext
from pathlib import Path

import numpy as np

from measure import sha, wayland

WIDTH, HEIGHT = 7680, 2160
MIDDLE = WIDTH // 2
RATE = 60
BEGIN = 32.75
COUNT = 150
CROP = (MIDDLE - 1280, 128, 2560, 1440)


def project(frame):
    (bird,) = (b for b in frame["cast"] if b["uPassing"][0] == 0)
    x, y, z, _ = bird["uCentre"]
    a, b, w, h = frame["common"]["uView"]
    if y <= 0 or not all(map(math.isfinite, (x, y, z, a, b, w, h))):
        raise ValueError("Invalid projection")
    return [
        WIDTH * (0.5 + (2.85 * x / y - a) / w),
        HEIGHT * (0.5 + (0.786 + 2.85 * (5.3 - z) / y - b) / h),
    ]


def track(scene, locked):
    request = {
        "width": WIDTH,
        "height": HEIGHT,
        "view": "encounter",
        "moment": 691,
        "seed": 9801,
        "options": {"locked": locked},
    }
    queries = "".join(
        json.dumps({**request, "time": BEGIN + i / RATE}) + "\n" for i in range(COUNT)
    )
    data = subprocess.check_output(
        ["node", scene / "source/river/sampler.mjs"],
        input=queries,
        text=True,
        timeout=90,
    )
    frames = [json.loads(line) for line in data.splitlines()]
    if len(frames) != COUNT:
        raise ValueError("Missing flight sample")
    locations = [
        project(f) if any(b["uPassing"][0] == 0 for b in f["cast"]) else None
        for f in frames
    ]
    crossings = [
        i
        for i in range(1, COUNT)
        if locations[i]
        and locations[i - 1]
        and locations[i - 1][0] < MIDDLE <= locations[i][0]
    ]
    if len(crossings) != 1:
        raise ValueError("Expected one crossing by the Witness")
    centre = crossings[0]
    if not 7 <= centre < COUNT - 6:
        raise ValueError("Insufficient flight before or after the join")
    for i in range(centre - 6, centre + 7):
        if not locations[i - 1] or not locations[i] or not 0 < locations[i][1] < HEIGHT:
            raise ValueError("The Witness disappeared at the join")
        if not 0 < locations[i][0] - locations[i - 1][0] < 60:
            raise ValueError("Abrupt movement at the join")
    return {"crossing": centre, "time": BEGIN + centre / RATE, "centres": locations}


def delta(whole, tiled):
    if whole.shape != tiled.shape or whole.shape[1] != 128 or whole.shape[2] != 4:
        raise ValueError("Expected matching RGBA strips")
    diff = np.abs(whole[:, :, :3].astype(np.int16) - tiled[:, :, :3]).max(axis=2)
    edge = diff[:, 56:72]
    result = {
        "mean": float(diff.mean()),
        "peak": int(diff.max()),
        "edge_mean": float(edge.mean()),
        "edge_peak": int(edge.max()),
        "edge_over_5": int(np.count_nonzero(edge > 5)),
    }
    if (
        result["edge_mean"] >= 0.25
        or result["edge_over_5"] >= edge.size * 0.001
        or np.mean(diff > 5) >= 0.001
    ):
        raise AssertionError(f"Moving seam diverges: {result}")
    return result


def samples(command):
    with subprocess.Popen(command, stdout=subprocess.PIPE) as player:
        try:
            pixels = np.empty((HEIGHT, WIDTH, 4), dtype=np.uint8)
            for index in range(COUNT):
                if player.stdout.readinto(pixels) != pixels.nbytes:
                    raise ValueError(f"Incomplete capture at {index}")
                yield pixels
            if player.stdout.read(1) or player.wait(timeout=15):
                raise RuntimeError("Unexpected recording output")
        finally:
            wayland.stop(player)


def crossing(args, locked):
    name = "shore" if locked else "moving"
    result = track(args.scene, locked)
    command = [
        args.binary.resolve(),
        "record",
        "--pack",
        args.pack,
        "--cue",
        "encounter",
        "--size",
        f"{WIDTH}x{HEIGHT}",
        "--seed",
        "9801",
        "--moment",
        "691",
        "--at",
        str(BEGIN),
        "--fps",
        str(RATE),
        "--frames",
        str(COUNT),
    ]
    if locked:
        command.append("--locked")
    middle = slice(MIDDLE - 64, MIDDLE + 64)
    with tempfile.TemporaryFile(dir=args.output) as strips:
        for image in samples(command):
            strips.write(image[:, middle].tobytes())
        strips.seek(0)
        tiled = [*command, "--panels", "3840x2160+0+0,3840x2160+3840+0"]
        strip = np.empty((HEIGHT, 128, 4), dtype=np.uint8)
        results = []
        crop = args.output / (name + ".rgba")
        with crop.open("xb") if args.raw else nullcontext() as film:
            for i, image in enumerate(samples(tiled)):
                if strips.readinto(strip) != strip.nbytes:
                    raise ValueError("Missing reference strip")
                try:
                    results.append(delta(strip, image[:, middle]))
                except AssertionError as error:
                    raise AssertionError(f"{name} frame {i}: {error}") from error
                if film is not None:
                    x, y, w, h = CROP
                    film.write(image[y : y + h, x : x + w].tobytes())
    result["frames"] = results
    result["worst"] = {key: max(r[key] for r in results) for key in results[0]}
    print(name, "crossing", round(result["time"], 4), "s", result["worst"], flush=True)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for name in ("binary", "pack", "scene", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--raw", action="store_true")
    args = cli.parse_args()
    args.output.mkdir(parents=True)
    results = {
        "executable": sha(args.binary),
        "pack": sha(args.pack),
        "fps": RATE,
        "begin": BEGIN,
        "crop": CROP,
    }
    for locked in (False, True):
        results["shore" if locked else "moving"] = crossing(args, locked)
    (args.output / "crossing.json").write_text(json.dumps(results, indent=2) + "\n")
