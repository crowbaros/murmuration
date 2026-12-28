"""Compare the same cloud in a whole picture and either side of each join."""

import argparse
import csv
from itertools import pairwise
from pathlib import Path

import numpy as np

from clouds import MARKS, frames

LAYOUTS = {
    (1920, 1200): (817,),
    (3840, 2160): (1839,),
    (11520, 2160): (3840, 7680),
}


def compare(player, pack, film, fixed):
    width, height = film
    joins = LAYOUTS[film]
    panels = ",".join(
        f"{b - a}x{height}+{a}+0" for a, b in pairwise([0, *joins, width])
    )
    takes = [
        frames(player, pack, film, fixed, "low", False, panels=layout)
        for layout in (None, panels)
    ]
    for second, whole, tiled in zip(MARKS, *takes, strict=True):
        for join in joins:
            crop = np.s_[:, join - 64 : join + 64, :3]
            diff = np.abs(whole[crop].astype("i2") - tiled[crop]).max(axis=2)
            edge = diff[:, 56:72]
            if (
                edge.mean() >= 0.25
                or max(np.mean(x > 5) for x in (diff, edge)) >= 0.001
            ):
                raise ValueError(f"Different pictures at {film}, {join}, {second}")
            yield {
                "width": width,
                "height": height,
                "camera": "shore" if fixed else "moving",
                "second": second,
                "join": join,
                "mean": round(float(diff.mean()), 7),
                "peak": int(diff.max()),
                "edge_mean": round(float(edge.mean()), 7),
                "edge_peak": int(edge.max()),
                "edge_over_5": int(np.count_nonzero(edge > 5)),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("player", "pack", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with args.output.open("x") as table:
        writer = None
        for size in LAYOUTS:
            for fixed in (False, True):
                for row in compare(args.player, args.pack, size, fixed):
                    if writer is None:
                        writer = csv.DictWriter(
                            table, fieldnames=list(row), lineterminator="\n"
                        )
                        writer.writeheader()
                    writer.writerow(row)
                table.flush()
                print(*size, row["camera"], "checked", flush=True)


if __name__ == "__main__":
    main()
