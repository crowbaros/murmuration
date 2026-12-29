"""Inspect the visible lower arc in two native 1080p RGBA takes of The Passage."""

import argparse
import csv
from pathlib import Path

import numpy as np

LEFT, TOP, WIDTH, HEIGHT = 744, 686, 960, 270
ROW, COL = slice(TOP, TOP + HEIGHT), slice(LEFT, LEFT + WIDTH)
BINS = 10


def light(frame):
    rgb = frame[ROW, COL, :3].astype(np.int32)
    return (54 * rgb[..., 0] + 183 * rgb[..., 1] + 19 * rgb[..., 2] + 128) // 256


def contour(here, other):
    """Follow pixels that are dark in this take and lighter in the other one."""
    mask = other - here >= 16
    counts = mask.reshape(HEIGHT, BINS, WIDTH // BINS).sum(axis=2).cumsum(axis=0)
    support = counts[-1]
    enough = support >= 100

    def rows(percent):
        reached = counts * 100 >= support * percent
        return np.argmax(reached, axis=0) + TOP

    inside = rows(95)
    edge = rows(99)
    bend, tail = "", ""
    if enough.all():
        x = np.arange(BINS) - (BINS - 1) / 2
        slope = (x @ edge) / (x @ x)
        bend = round(float(np.std(edge - slope * x)), 6)
        tail = float(np.median(edge - inside))
    return [
        int(mask.sum()),
        int(enough.sum()),
        bend,
        tail,
        *(int(value) if ok else "" for value, ok in zip(edge, enough, strict=True)),
    ]


def frames(path, n):
    if path.stat().st_size != n * 1920 * 1080 * 4:
        raise ValueError(f"Expected {n} 1920 × 1080 RGBA pictures in {path.name}")
    return np.memmap(path, "u1", "r").reshape(n, 1080, 1920, 4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weather", choices=["Clearing", "Rain"])
    parser.add_argument("earlier", type=Path)
    parser.add_argument("revised", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    count = 1080 if args.weather == "Clearing" else 900
    one = frames(args.earlier, count)
    two = frames(args.revised, count)
    with args.output.open("x") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "frame",
                "take",
                "pixels",
                "strips",
                "contour",
                "tail",
                *(f"row_{k}" for k in range(1, BINS + 1)),
            ]
        )
        for number in range(count):
            a, b = light(one[number]), light(two[number])
            writer.writerow([number, "earlier", *contour(a, b)])
            writer.writerow([number, "revised", *contour(b, a)])


if __name__ == "__main__":
    main()
