"""Compare shared programmes in two trusted copies of the offline review kit."""

import argparse
import csv
import hashlib
import json
import lzma
import sys
from contextlib import ExitStack
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from compare_clip import decode
from long_visit import FPS, verify_file
from selections import films_for

COLUMNS = ("first", "frames", "changed", "pixels", "sum_abs", "peak")
IDENTITIES = ("programme", "film")
SHARED = (
    "ridge",
    "water",
    "quiet",
    "weather",
    "ten",
    "light",
    "last",
    "passage",
    "evening",
)
VIEWS = ("open-shore", "open-moving", "evening-shore", "evening-moving")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def same_scene(a, b):
    versions = []
    for path in (a, b):
        data = json.loads(path.read_bytes())
        del data["flight"]
        versions.append(data)
    if versions[0] != versions[1]:
        raise ValueError(f"Different directions for {a.name}")


def timeline(programme, before, after):
    if programme == "evening":
        for view in VIEWS:
            for root in (before, after):
                verify_file(root / f"{view}.mp4", view.split("-")[0])
            same_scene(before / f"{view}.json", after / f"{view}.json")
            yield view, 36000, 0
        return
    for film in films_for(programme)[1]:
        for root in (before, after):
            film.check(root / f"{film.name}.mp4")
        identical = 0
        for cut in film.cuts:
            stem = cut.opening.name
            scene = Path("scenes") / f"{stem}.json"
            same_scene(before / scene, after / scene)
            if programme != "last":
                png = Path("pictures") / f"{stem}.png"
                identical += digest(before / png) == digest(after / png)
        yield film.name, len(film.cuts) * film.seconds * FPS, identical


def compare(before, after, frames):
    with ExitStack() as stack:
        left = decode(stack, before, 0, frames)
        right = decode(stack, after, 0, frames)
        pairs = zip(left, right, strict=True)
        for first in range(0, frames, FPS):
            changed = pixels = total = peak = 0
            for _ in range(FPS):
                a, b = next(pairs)
                if np.array_equal(a, b):
                    continue
                delta = np.subtract(a, b, dtype=np.int16)
                np.abs(delta, out=delta)
                changed += 1
                pixels += int(np.count_nonzero(delta))
                total += int(delta.sum(dtype=np.int64))
                peak = max(peak, int(delta.max()))
            yield first, FPS, changed, pixels, total, peak
        if next(pairs, None) is not None:
            raise ValueError("Unexpected extra pictures")


def run(before, after, output):
    output.mkdir()
    with (
        (output / "copies.csv").open("x", newline="") as report,
        lzma.open(output / "luma.csv.xz", "xt", newline="") as blocks,
    ):
        index = csv.writer(report, lineterminator="\n")
        data = csv.writer(blocks, lineterminator="\n")
        index.writerow(
            (
                *IDENTITIES,
                "frames",
                "identical_pngs",
                "earlier_sha256",
                "revised_sha256",
            )
        )
        data.writerow((*IDENTITIES, *COLUMNS))
        for programme in SHARED:
            a, b = before / programme, after / programme
            for name, frames, same in timeline(programme, a, b):
                left, right = a / f"{name}.mp4", b / f"{name}.mp4"
                sha1, sha2 = digest(left), digest(right)
                index.writerow((programme, name, frames, same, sha1, sha2))
                report.flush()
                if sha1 == sha2:
                    print(programme, name, "same file", flush=True)
                    continue
                count = peak = 0
                for row in compare(left, right, frames):
                    data.writerow((programme, name, *row))
                    count += row[2]
                    peak = max(peak, row[-1])
                print(
                    programme,
                    name,
                    "changed frames",
                    count,
                    "peak luma",
                    peak,
                    flush=True,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("earlier", type=Path)
    parser.add_argument("revised", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.earlier, args.revised, args.output)
