"""Measure the motion of the ripples in the most reflective parts of the frame."""

import argparse
import csv
import hashlib
import importlib.util
import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WATER = HERE.parent / "2026-12-28-water" / "sample.py"
spec = importlib.util.spec_from_file_location("water_samples", WATER)
water = importlib.util.module_from_spec(spec)
spec.loader.exec_module(water)

# Frame in Water or Openings (June), shot, second and position in each camera.
# June from shore uses an unzoomed camera so the water stays in view.
# Coordinates are the upper left of four adjacent strips at 1080p.
PATCHES = {
    1210: ("Cove", 21, (640, 842), (720, 868)),
    1435: ("Cove", 28, (1040, 896), (720, 868)),
    1548: ("Crosswind", 56, (1248, 516), (936, 660)),
    1620: ("Crosswind", 58, (200, 640), (832, 864)),
    1701: ("Crosswind", 61, (128, 880), (128, 880)),
    6033: ("June", 21, (688, 944), (848, 912)),
    6265: ("June", 28, (1160, 948), (848, 912)),
    6484: ("June", 36, (1100, 808), (848, 912)),
    6618: ("June", 40, (948, 736), (848, 912)),
    6945: ("June", 51, (984, 824), (848, 912)),
    7104: ("June", 56, (1036, 886), (848, 912)),
}


def visit(player, pack, frame, fixed, scale):
    view, start, moving, shore = PATCHES[frame]
    if view == "June":
        moment = 13687500
        weather = "fair"
        direction = ["--natural", "--sky", "fjord"]
    else:
        moment, _, cue = water.SHOTS[view]
        weather = "changing"
        direction = ["--cue", cue]
    x, y = (v * scale for v in (shore if fixed else moving))
    width, height = 1920 * scale, 1080 * scale
    pitch = round(width / 34)
    w, h = pitch * 4, 112 * scale
    args = [
        player,
        "record",
        "--pack",
        pack,
        "--size",
        f"{width}x{height}",
        "--panels",
        f"{w}x{h}+{x}+{y}",
        "--panel-size",
        f"{w}x{h}",
        "--flock",
        "0",
        "--weather",
        weather,
        "--seed",
        "9801",
        "--moment",
        str(moment),
        *direction,
        "--at",
        str(start),
        "--fps",
        str(water.RATE),
        "--frames",
        str(water.RATE),
    ]
    if fixed:
        args.append("--locked")
    rgba = subprocess.check_output(args, timeout=240, stdin=subprocess.DEVNULL)
    frames = np.frombuffer(rgba, "u1").reshape(water.RATE, h, w, 4)
    weights = np.array([0.2126, 0.7152, 0.0722], "f")
    strips = np.empty((water.RATE, h, 4), "f")
    details = []
    for i, image in enumerate(frames):
        assert image[:, :, 3].min() == 255
        light = image[:, :, :3].astype("f") @ weights
        strips[i] = light.reshape(h, 4, pitch).mean(-1)
        details.append(np.abs(np.diff(light, axis=0)).mean())
    power = water.spectrum(strips)
    sample = dict(
        frame=frame,
        view=view,
        second=start,
        camera="Shore" if fixed else "Moving",
        width=width,
        height=height,
        x=x,
        y=y,
        pitch=pitch,
        rows=h,
        mean=float(strips.mean()),
        detail=float(np.mean(details)),
        **water.metrics(strips, power),
        rgba=hashlib.sha256(rgba).hexdigest(),
    )
    return sample, power


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--frames", type=int, nargs="+", choices=PATCHES, default=list(PATCHES)
    )
    options = parser.parse_args()
    player = options.player.resolve(strict=True)
    pack = options.pack.resolve(strict=True)
    options.output.mkdir()
    with (
        (options.output / "samples.csv").open("x") as stream,
        (options.output / "power.csv").open("x") as bins,
    ):
        data = None
        spectrum = csv.writer(bins, lineterminator="\n")
        spectrum.writerow(["frame", "camera", "width", *range(121)])
        for frame in options.frames:
            for fixed in (False, True):
                for scale in (1, 2):
                    row, power = visit(player, pack, frame, fixed, scale)
                    if data is None:
                        data = csv.DictWriter(stream, list(row), lineterminator="\n")
                        data.writeheader()
                    data.writerow(
                        {
                            k: round(v, 6) if isinstance(v, float) else v
                            for k, v in row.items()
                        }
                    )
                    spectrum.writerow(
                        [
                            frame,
                            row["camera"],
                            row["width"],
                            *(f"{p:.11g}" for p in power),
                        ]
                    )
                    print(
                        frame,
                        row["camera"],
                        row["width"],
                        round(row["above30"], 4),
                        flush=True,
                    )
                    stream.flush()
                    bins.flush()


if __name__ == "__main__":
    main()
