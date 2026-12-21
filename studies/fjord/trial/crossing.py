import argparse
import json
import tempfile
from contextlib import nullcontext
from pathlib import Path

import numpy as np

from builds import sha
from frames import project_point, read_frames, sample_flight
from shots import Shot

WIDTH, HEIGHT = 7680, 2160
MIDDLE = WIDTH // 2
RATE = 60
BEGIN = 32.75
COUNT = 150
CROP = (MIDDLE - 1280, 128, 2560, 1440)


def project(frame):
    (bird,) = (b for b in frame["cast"] if b["uPassing"][0] == 0)
    return project_point(bird["uCentre"][:3], frame["common"]["uView"], (WIDTH, HEIGHT))


def track(scene, locked):
    shot = Shot(
        "crossing",
        "encounter",
        691,
        BEGIN,
        (WIDTH, HEIGHT),
        locked=locked,
        fps=RATE,
        frames=COUNT,
    )
    frames = sample_flight(scene, shot)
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


def joined_frames(whole, tiled, size, count, folder, name):
    """Compare the central join at each frame. The image buffer is reused."""
    width, height = size
    middle = slice(width // 2 - 64, width // 2 + 64)
    with tempfile.TemporaryFile(dir=folder) as strips:
        for image in read_frames(whole, size, count):
            strips.write(image[:, middle].tobytes())
        strips.seek(0)
        strip = np.empty((height, 128, 4), dtype=np.uint8)
        for i, image in enumerate(read_frames(tiled, size, count)):
            if strips.readinto(strip) != strip.nbytes:
                raise ValueError(f"{name} frame {i}: missing reference strip")
            try:
                change = delta(strip, image[:, middle])
            except AssertionError as error:
                raise AssertionError(f"{name} frame {i}: {error}") from error
            yield change, image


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
    tiled = [*command, "--panels", "3840x2160+0+0,3840x2160+3840+0"]
    results = []
    crop = args.output / (name + ".rgba")
    with crop.open("xb") if args.raw else nullcontext() as film:
        for change, image in joined_frames(
            command, tiled, (WIDTH, HEIGHT), COUNT, args.output, name
        ):
            results.append(change)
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
