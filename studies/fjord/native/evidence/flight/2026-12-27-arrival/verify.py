"""Check which idle openings add a crossing, and where those birds appear."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryFile

import numpy as np

SECONDS = tuple(range(16))
CROSSINGS = (169498, 209076, 225267, 237860, 250453)
FILMS = (209076, 250453)
BUSY = (174895, 246855)
LANDSCAPE = (1920, 1080)
PORTRAIT = (1080, 1920)
WIDE = (3840, 1080)


def tracks(command, moment):
    data = subprocess.check_output(command, timeout=180)
    frames = [json.loads(row) for row in data.splitlines()]
    for offset, frame in zip(SECONDS, frames, strict=True):
        if frame["frame"] != offset or frame["time"] != moment + offset:
            raise ValueError("Different opening time")
    return [f["bands"] for f in frames]


def crossing(player, args, moment):
    """Remove only the extra flight, then compare every other sampled path."""
    normal = tracks([player, "track", *args], moment)
    visit = tracks([player, "track", *args, "--idle"], moment)
    path = []
    for old, new in zip(normal, visit, strict=True):
        if old[-1]["kind"] != 9 or old[-1]["count"] != 2048:
            raise ValueError("Missing steering flock")
        if len(new) == len(old) + 1:
            added = new.pop(-2)
            if added["kind"] != 0 or len(added["samples"]) != 12:
                raise ValueError("Unexpected flight")
            path.append(added)
        if old != new:
            raise ValueError("A previous flight changed")
    if len(path) not in (0, len(SECONDS)):
        raise ValueError("Crossing cut short")
    return path


def positions(path):
    """Compare identities and 3D positions, leaving out projected coordinates."""
    return [
        (
            b["seed"],
            b["count"],
            [(i, x, y, z, tag) for i, x, y, z, _, _, tag in b["samples"]],
        )
        for b in path
    ]


def pixels(player, args, size):
    """Read a pair at a time, keeping the first sequence in a temporary file."""
    w, h = size
    length = w * h * 4
    command = [player, "record", *args]
    with TemporaryFile() as control:
        subprocess.run(command, stdout=control, check=True, timeout=180)
        control.seek(0)
        # Run the two players in sequence. Only raw, pre-encode pixels count.
        with TemporaryFile() as visit:
            subprocess.run(command + ["--idle"], stdout=visit, check=True, timeout=180)
            visit.seek(0)
            for _ in SECONDS:
                old = np.frombuffer(control.read(length), np.uint8).reshape(h, w, 4)
                new = np.frombuffer(visit.read(length), np.uint8).reshape(h, w, 4)
                if not np.array_equal(old[:, :, 3], new[:, :, 3]):
                    raise ValueError("Alpha changed")
                diff = np.abs(new[:, :, :3].astype(np.int16) - old[:, :, :3]).max(
                    axis=2
                )
                yield int(diff.max()), int((diff >= 16).sum()), int((diff >= 32).sum())
            if visit.read(1) or control.read(1):
                raise ValueError("Unexpected extra picture")


def inspect(player, pack, moment, fixed=False):
    reference = None
    sizes = [LANDSCAPE, PORTRAIT, WIDE] if moment in CROSSINGS + BUSY else [LANDSCAPE]
    if fixed:
        sizes = [LANDSCAPE if moment == FILMS[0] else PORTRAIT]
    for size in sizes:
        label = "x".join(map(str, size))
        args = [
            "--pack",
            pack,
            "--moment",
            str(moment),
            "--seed",
            "9801",
            "--natural",
            "--flock",
            "2048",
            "--sample-at",
            ",".join(map(str, SECONDS)),
            "--size",
            label,
        ]
        if fixed:
            args.append("--locked")
        path = crossing(player, args, moment)
        if bool(path) != (not fixed and moment in CROSSINGS):
            raise ValueError(f"Unexpected choreography at {moment}")
        if reference is None:
            reference = positions(path)
        if positions(path) != reference:
            raise ValueError("A sampled bird moved with the screen")
        camera = "shore" if fixed else "moving"
        if not path and not fixed and moment not in BUSY:
            yield moment, camera, label, "", 0, 0, "", "", ""
            continue
        changes = list(pixels(player, args, size))
        if bool(max(row[1] for row in changes)) != bool(path):
            raise ValueError(f"Check visibility at {moment} in {label}")
        for index, (peak, d16, d32) in enumerate(changes):
            total = path[index]["count"] if path else 0
            centres = path[index]["centres"] if path else 0
            yield moment, camera, label, index, total, centres, peak, d16, d32


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--sweep", action="store_true", help="Check all 48 starts")
    options = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        ["moment", "camera", "size", "second", "added", "centres", "peak", "d16", "d32"]
    )
    moments = [165900 + 1799 * i for i in range(48)] if options.sweep else FILMS
    for moment in moments:
        for fixed in [False, True] if moment in FILMS else [False]:
            writer.writerows(
                inspect(options.player.resolve(), options.pack, moment, fixed)
            )
            sys.stdout.flush()


if __name__ == "__main__":
    main()
