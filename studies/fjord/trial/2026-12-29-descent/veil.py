"""Measure the two cloud shaders across the four seconds in the review films."""

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

import numpy as np


def blocks(player, pack, locked):
    command = [
        player,
        "record",
        "--pack",
        pack,
        "--moment",
        "166064",
        "--seed",
        "9801",
        "--weather",
        "changing",
        "--natural",
        "--flock",
        "2048",
        "--detail",
        "low",
        "--size",
        "1280x720",
        "--fps",
        "60",
        "--frames",
        "240",
    ]
    if locked:
        command.append("--locked")
    digest = hashlib.sha256()
    sequence = []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as child:
        for _ in range(240):
            frame = child.stdout.read(1280 * 720 * 4)
            digest.update(frame)
            rgba = np.frombuffer(frame, "u1").reshape(18, 40, 32, 40, 4)
            sequence.append(rgba[..., :3].mean(axis=(1, 3), dtype=np.float32))
        if child.stdout.read() or child.wait():
            raise ValueError("Unexpected recording")
    return np.stack(sequence), digest.hexdigest()


def check(args):
    for locked in [False, True]:
        previous = None
        previous_digest = None
        for name, player in [("shelf", args.shelf), ("main", args.player)]:
            patches, digest = blocks(player, args.pack, locked)
            # Apply the same block and neighbour test as stratus_check.mountain_fade.
            steps = np.diff(patches, axis=0)
            change = np.abs(steps[1:-1] - (steps[:-2] + steps[2:]) / 2)
            area = (change.max(axis=3) >= 2).mean(axis=(1, 2))
            if name == "main" and area.max() >= 0.01:
                raise ValueError("A sudden change covers at least 1% of the picture")
            if locked and previous_digest is not None and digest != previous_digest:
                raise ValueError("The two shaders disagree outside the mountain flight")
            yield {
                "camera": "shore" if locked else "moving",
                "shader": name,
                "max_jump": round(float(change.max()), 4),
                "max_fraction": round(float(area.max()), 6),
                "max_block_delta": (
                    round(float(np.abs(patches - previous).max()), 4)
                    if previous is not None
                    else None
                ),
                "rgba": digest,
            }
            previous = patches
            previous_digest = digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ["shelf", "player", "pack", "output"]:
        parser.add_argument(label, type=Path)
    args = parser.parse_args()
    records = list(check(args))
    with args.output.open("x", newline="") as file:
        writer = csv.DictWriter(file, list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
