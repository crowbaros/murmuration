"""Check successive raw draws of the same instant in the ordinary evening."""

import argparse
import csv
import hashlib
import json
import sys
from itertools import groupby
from pathlib import Path

from long_visit import SIZE, direction
from replay_pixels import differences, recording
from shots import FLOCK_TAKES

MOMENT = FLOCK_TAKES["open"].moment
COLUMNS = (
    "camera",
    "samples",
    "first_draw",
    "draws",
    "changed_pixels",
    "peak_rgb",
    "changed_alpha",
    "rgba_sha256",
)


def offsets(draws):
    # Flight::exposure adds each offset to the opening time in binary64.
    # Keep the list strictly increasing but well below half a clock step
    # at second 165900. Check the actual times again in a native survey.
    if not 2 <= draws <= 8192:
        raise ValueError("Choose 2 to 8192 draws")
    marks = [f"{i}e-15" for i in range(draws)]
    if any(MOMENT + float(mark) != MOMENT for mark in marks):
        raise ValueError("Sample offsets would advance the clock")
    return ",".join(marks)


def verify(stream, draws):
    """Check the native clock, path counts and sampled trajectories."""
    for index in range(draws):
        line = stream.readline()
        if not line:
            raise ValueError(f"Missing survey at draw {index}")
        row = json.loads(line)
        if row.pop("frame") != index or row["time"] != MOMENT:
            raise ValueError(f"Unexpected frame or time at draw {index}")
        if index == 0:
            if not row["paths"] or not row["bands"]:
                raise ValueError("No birds in the survey")
            first = row
        elif row != first:
            raise ValueError(f"Survey changed at draw {index}")
    if stream.read(1):
        raise ValueError("Trailing survey data")


def pictures(stream, draws, size):
    for index in range(draws):
        data = stream.read(size)
        if len(data) != size:
            raise ValueError(f"Short picture at draw {index}")
        yield data
    if stream.read(1):
        raise ValueError("Trailing picture data")


def runs(stream, draws, size):
    """Report runs of equal pictures. Measure each against the first draw."""
    start = 0
    for data, group in groupby(pictures(stream, draws, size)):
        if start == 0:
            first = data
        count = sum(1 for _ in group)
        stats = (0, 0, 0) if data == first else differences(first, data)
        yield start, count, *stats, hashlib.sha256(data).hexdigest()
        start += count


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("player", type=Path)
    parser.add_argument("--camera", choices=("shore", "moving"), default="shore")
    parser.add_argument("--draws", type=int, default=4096)
    parser.add_argument("--single-sample", action="store_true")
    args = parser.parse_args(argv)
    try:
        marks = offsets(args.draws)
    except ValueError as error:
        parser.error(str(error))
    player = [args.player.resolve(), "--pack", args.pack.resolve()]
    width, height = SIZE
    options = [
        *direction("open", args.camera == "shore")[1:],
        "--size",
        f"{width}x{height}",
        "--sample-at",
        marks,
    ]
    if args.single_sample:
        options.append("--single-sample")
    with recording([*player, "track", *options]) as survey:
        verify(survey, args.draws)
    with recording([*player, "record", *options]) as pictures:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(COLUMNS)
        mismatch = False
        for row in runs(pictures, args.draws, width * height * 4):
            writer.writerow((args.camera, 1 if args.single_sample else 4, *row))
            sys.stdout.flush()
            mismatch |= row[2] != 0
    if mismatch:
        sys.exit("The held pictures differ. See the per-run counts.")


if __name__ == "__main__":
    main()
