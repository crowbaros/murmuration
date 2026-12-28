"""Compare continuous and sampled pictures around The Stillness from shore."""

import argparse
import csv
import hashlib
import tempfile
from dataclasses import replace
from pathlib import Path

from check_guide import EVENING, SIZE, flight_frames
from replay_pixels import differences

WINDOW = range(13632, 13783)
STOPS = (0, 1709, 7304, *WINDOW, 13859)
STRIDE = SIZE[0] * SIZE[1] * 4


def record(player, pack, folder, continuous):
    scene = replace(EVENING, fixed=True)
    command = [
        player,
        "--pack",
        pack,
        "record",
        "--size",
        "1920x1080",
        *scene.arguments(),
    ]
    for n, picture in flight_frames(command, STOPS, STRIDE, continuous):
        if n in WINDOW:
            (folder / f"{n}.rgba").write_bytes(picture)


def changes(index, left, right):
    """Skip equal spans. Emit a row for each changed channel in raster order."""
    for start in range(0, len(left), 4096):
        a, b = left[start : start + 4096], right[start : start + 4096]
        if a == b:
            continue
        for i, (p, q) in enumerate(zip(a, b, strict=True), start):
            if p != q:
                pixel, channel = divmod(i, 4)
                y, x = divmod(pixel, SIZE[0])
                yield index, x, y, "RGBA"[channel], p, q


def compare(full, samples, output):
    output.mkdir(mode=0o700)
    count = 0
    with (
        (output / "stillness.csv").open("x") as log,
        (output / "stillness-pixels.csv").open("x") as detail,
    ):
        rows = csv.writer(log, lineterminator="\n")
        pixels = csv.writer(detail, lineterminator="\n")
        rows.writerow(
            ["frame", "pixels", "peak_rgb", "alpha", "left_sha256", "right_sha256"]
        )
        pixels.writerow(["frame", "x", "y", "channel", "left", "right"])
        for n in WINDOW:
            a, b = [(folder / f"{n}.rgba").read_bytes() for folder in (full, samples)]
            if len(a) != STRIDE or len(b) != STRIDE:
                raise ValueError(f"Wrong size at frame {n}")
            delta = (0, 0, 0)
            if a != b:
                count += 1
                delta = differences(a, b)
                pixels.writerows(changes(n, a, b))
            hashes = [hashlib.sha256(data).hexdigest() for data in (a, b)]
            rows.writerow([n, *delta, *hashes])
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="new folder for both tables")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output folder")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as work:
        first, second = Path(work) / "full", Path(work) / "sample"
        for folder in (first, second):
            folder.mkdir()
            record(args.player.resolve(), args.pack.resolve(), folder, folder == first)
        count = compare(first, second, args.output)
        print(f"{count} of {len(WINDOW)} pictures differed")
        raise SystemExit(int(count != 0))
