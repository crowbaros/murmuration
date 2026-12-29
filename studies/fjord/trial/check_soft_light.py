"""Measure The Eclipse and The Passage before video compression."""

import argparse
import csv
import hashlib
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from crossing import delta
from replay_pixels import COLUMNS, blocks, recording

FPS = 30
FRAMES = 20 * FPS
WIDTH, HEIGHT = 960, 540
SHOTS = {
    "eclipse": "--moment 7632 --weather fair --cue eclipse",
    "passage": "--moment 691 --weather clearing --cue passage",
    "scheduled-eclipse": "--moment 170264 --weather changing",
    # Follow Long evening from its original opening so the bank also matches.
    "scheduled-passage": "--moment 165900 --weather changing --from-launch --at 47",
}
JOIN = 417
TIMES = (0, 3, 6, 9.6, 10.4, 10.5, 12.6, 13, 15.2, 19.5, 28, 75)


CODES = np.arange(256)
NORMAL = CODES / 255
LINEAR = np.where(NORMAL <= 0.04045, NORMAL / 12.92, ((NORMAL + 0.055) / 1.055) ** 2.4)


def brightness(rgba):
    """Whole picture and four quadrants, in code values and linear sRGB."""
    height, width, _ = rgba.shape
    patches = rgba.reshape(2, height // 2, 2, width // 2, 4)
    # The same channel histograms let us measure encoded luma (0–255)
    # and relative luminance (0–1), linearizing before the spatial mean.
    histograms = np.array(
        [
            np.bincount(patches[y, :, x, :, c].ravel(), minlength=256)
            for y in range(2)
            for x in range(2)
            for c in range(3)
        ]
    ).reshape(4, 3, 256)

    def means(levels):
        totals = (histograms @ levels) @ [2126, 7152, 722]
        quadrants = totals / (10000 * (height // 2) * (width // 2))
        return np.r_[quadrants.mean(), quadrants]

    return means(CODES), means(LINEAR)


def command(player, pack, shot, locked, soft):
    args = [
        player.resolve(),
        "record",
        "--pack",
        pack,
        "--size",
        f"{WIDTH}x{HEIGHT}",
        "--fps",
        str(FPS),
        "--frames",
        str(FRAMES),
        "--seed",
        "9801",
        "--flock",
        "2048",
        *SHOTS[shot].split(),
    ]
    if locked:
        args.append("--locked")
    if soft:
        args.append("--soft-light")
    return args


def readings(player, pack, shot, locked, soft):
    digest = hashlib.sha256()
    samples = []
    with recording(command(player, pack, shot, locked, soft)) as stream:
        for _ in range(FRAMES):
            data = stream.read(HEIGHT * WIDTH * 4)
            if len(data) != HEIGHT * WIDTH * 4:
                raise ValueError("Incomplete RGBA picture")
            digest.update(data)
            pixels = np.frombuffer(data, "uint8").reshape(HEIGHT, WIDTH, 4)
            samples.append(brightness(pixels))
        if stream.read(1):
            raise ValueError("Expected exactly twenty seconds of RGBA pictures")
    return np.array(samples), digest.hexdigest()


def summary(samples):
    whole = samples[:, 0]
    step = np.abs(np.diff(whole))
    second = np.abs(samples[FPS:] - samples[:-FPS])
    return (
        whole.min(),
        whole.max(),
        step.max(),
        second[:, 0].max(),
        int(second[:, 0].argmax()),
        second[:, 1:].max(),
    )


def compare(players, pack, output, *, moonlight=False):
    """Compare a repeat and a third take against the first one second at a time."""
    output.writerow(COLUMNS)
    mismatch = False
    for shot in ("scheduled-passage",) if moonlight else SHOTS:
        for locked in (False, True):
            view = shot + ("-shore" if locked else "-moving")
            with ExitStack() as stack:
                streams = [
                    stack.enter_context(
                        recording(command(p, pack, shot, locked, moonlight and i == 2))
                    )
                    for i, p in enumerate(players)
                ]
                shape = WIDTH, HEIGHT, FPS, FRAMES // FPS, FPS
                for row in blocks(streams, view, shape):
                    output.writerow(row)
                    mismatch |= row[-2] != row[-1]
                sys.stdout.flush()
    if mismatch:
        sys.exit("The raw pictures differ. See the per-second counts.")


def panel_delta(whole, split):
    """Use the crossing trial's limits at the join. Count the rest separately."""
    if not np.array_equal(whole[:, :, 3], split[:, :, 3]):
        raise ValueError("Panel alpha changed")
    band = slice(JOIN - 64, JOIN + 64)
    edge = delta(whole[:, band], split[:, band])
    rgb = np.abs(whole[:, :, :3].astype(np.int16) - split[:, :, :3]).max(axis=2)
    peak = rgb.max()
    y, x = np.unravel_index(rgb.argmax(), rgb.shape)
    return {
        "changed_pixels": np.count_nonzero(rgb),
        "peak_rgb": peak,
        "peak_x": x if peak else "",
        "peak_y": y if peak else "",
        "strip_mean": f"{edge['mean']:.9f}",
        "edge_mean": edge["edge_mean"],
        "edge_peak": edge["edge_peak"],
        "edge_over_5": edge["edge_over_5"],
    }


def panels(player, pack, output):
    def take(*args):
        raw = subprocess.check_output(
            [
                player.resolve(),
                "record",
                "--pack",
                pack,
                "--size",
                f"{WIDTH}x{HEIGHT}",
                "--flock",
                "2048",
                "--sample-at",
                ",".join(map(str, TIMES)),
                *args,
            ],
            timeout=180,
        )
        return np.frombuffer(raw, "uint8").reshape(len(TIMES), HEIGHT, WIDTH, 4)

    layout = f"{JOIN}x{HEIGHT}+0+0,{WIDTH - JOIN}x{HEIGHT}+{JOIN}+0"
    cameras = {
        "moving": "",
        "shore": "--locked",
        "winter": "--season winter --speed 50 --highlights 61 --locked --framing 160,47,33",
    }
    header = False
    for shot in ("eclipse", "passage"):
        for camera, settings in cameras.items():
            for light in ("original", "soft"):
                args = [*SHOTS[shot].split(), *settings.split()]
                if light == "soft":
                    args.append("--soft-light")
                whole = take(*args)
                split = take(*args, "--panels", layout)
                for time, a, b in zip(TIMES, whole, split, strict=True):
                    label = shot, camera, light, time
                    try:
                        result = panel_delta(a, b)
                    except (AssertionError, ValueError) as error:
                        raise ValueError(f"{label} {error}") from error
                    ceiling = max(a[:, :, :3].max(), b[:, :, :3].max())
                    if camera == "winter" and ceiling > 155:
                        raise ValueError(f"{label} exceeded the 61% highlight limit")
                    if not header:
                        output.writerow(
                            ["shot", "camera", "light", "second", *result, "max_rgb"]
                        )
                        header = True
                    output.writerow([*label, *result.values(), ceiling])
                sys.stdout.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--compare",
        type=Path,
        metavar="EARLIER",
        help="Instead compare original light on two copies of the player and an earlier one",
    )
    mode.add_argument(
        "--panels", action="store_true", help="Compare an uneven split with one canvas"
    )
    mode.add_argument(
        "--moonlight",
        action="store_true",
        help="Compare the moonlit Passage with a repeat and a softer take",
    )
    args = parser.parse_args()
    output = csv.writer(sys.stdout, lineterminator="\n")
    if args.compare or args.moonlight:
        players = args.player, args.player, args.compare or args.player
        compare(players, args.pack, output, moonlight=args.moonlight)
        return
    if args.panels:
        panels(args.player, args.pack, output)
        return
    output.writerow(
        [
            "shot",
            "camera",
            "light",
            "min_y",
            "max_y",
            "max_frame_delta",
            "max_second_delta",
            "second_start_frame",
            "max_quadrant_second_delta",
            "min_luminance",
            "max_luminance",
            "max_frame_luminance_delta",
            "max_second_luminance_delta",
            "luminance_second_start_frame",
            "max_quadrant_second_luminance_delta",
            "rgba_sha256",
        ]
    )
    for shot in SHOTS:
        for locked in (False, True):
            camera = "shore" if locked else "moving"
            for soft in (False, True):
                samples, digest = readings(args.player, args.pack, shot, locked, soft)
                values = [
                    n if isinstance(n, int) else f"{n:.9f}"
                    for series in samples.transpose(1, 0, 2)
                    for n in summary(series)
                ]
                light = "soft" if soft else "original"
                output.writerow([shot, camera, light, *values, digest])
                sys.stdout.flush()


if __name__ == "__main__":
    main()
