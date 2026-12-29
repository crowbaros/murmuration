"""Compare the Low foreground sample counts before video encoding."""

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

MARKS = [0, 10, 14.75, 15.5, 16.683333333, 16.7, 16.716666667, 18, 24, 29]


def capture(player, pack, width, height, locked, single=False):
    command = [
        player,
        "record",
        "--pack",
        pack,
        "--flock",
        "2048",
        "--moment",
        "166050",
        "--seed",
        "9801",
        "--weather",
        "changing",
        "--natural",
        "--size",
        f"{width}x{height}",
        "--detail",
        "low",
        "--sample-at",
        ",".join(map(str, MARKS)),
    ]
    if locked:
        command.append("--locked")
    if single:
        command.append("--single-sample")
    data = subprocess.check_output(command, timeout=120)
    return np.frombuffer(data, "u1").reshape(len(MARKS), height, width, 4)


def compare(args, crops):
    for width, height in [(1920, 1080), (3840, 2160)]:
        for locked in (False, True):
            camera = "shore" if locked else "moving"

            view = (args.pack, width, height, locked)
            before = capture(args.four, *view)
            after = capture(args.player, *view)
            if not np.array_equal(after, capture(args.four, *view, single=True)):
                raise ValueError("Low disagrees with the explicit one-sample control")
            # Keep the two 1080p edge comparisons at their published positions.
            if width == 1920:
                offset, x, y = (16.7, 1461, 433) if locked else (14.75, 691, 574)
                region = (
                    MARKS.index(offset),
                    slice(y - 24, y + 24),
                    slice(x - 48, x + 48),
                    slice(3),
                )
                crops.append(np.hstack((before[region], after[region])))

            for second, a, b in zip(MARKS, before, after, strict=True):
                error = np.abs(a[:, :, :3].astype("i2") - b[:, :, :3])
                peak = error.max(axis=2)
                y, x = np.unravel_index(peak.argmax(), peak.shape)
                yield {
                    "width": width,
                    "height": height,
                    "camera": camera,
                    "world_s": f"{166050 + second:.9f}",
                    "mean_rgb": round(float(error.mean()), 7),
                    "changed_pixels": int((peak > 0).sum()),
                    "over_2": int((peak > 2).sum()),
                    "over_16": int((peak > 16).sum()),
                    "peak": int(peak[y, x]),
                    "x": x,
                    "y": y,
                    "four_rgba": hashlib.sha256(a).hexdigest(),
                    "one_rgba": hashlib.sha256(b).hexdigest(),
                }
            del before, after


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for label in ["four", "player", "pack", "output"]:
        p.add_argument(label, type=Path)
    args = p.parse_args()
    crops = []
    records = list(compare(args, crops))
    with args.output.open("x", newline="") as file:
        writer = csv.DictWriter(file, list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    with args.output.with_name("Edges.png").open("xb") as file:
        image = Image.fromarray(np.vstack(crops))
        image.resize((1152, 576), Image.Resampling.NEAREST).save(file, format="PNG")
