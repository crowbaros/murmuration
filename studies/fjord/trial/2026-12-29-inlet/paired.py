"""Measure abrupt changes below two low turns, in the full inputs or stacked films."""

import argparse
import csv
import subprocess
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

SIZE = 1080, 1920, 4
COUNT = 540
GAP = 4
STEP = 24
SCALE = 10_000


def delta(image):
    # Scaled BT.709 luma fits exactly in a float32 even before division.
    weights = np.array([[2126, 7152, 722, 0]], dtype=np.float32)
    y = cv.transform(image.astype(np.float32), weights)
    return y[GAP:] - y[:-GAP]


def peak(mask, top):
    counts = np.count_nonzero(mask, axis=1)
    row = int(np.argmax(counts))
    return row + top, int(counts[row])


def measure(earlier, revised, top=0):
    before, after = delta(earlier), delta(revised)
    for this, other in ((before, after), (after, before)):
        # Keep the absolute reading. To suppress a shared shoreline, also
        # count where the step gained at least as many levels over its pair.
        step = this >= STEP * SCALE
        yield (*peak(step, top), *peak(step & (this - other >= STEP * SCALE), top))


def originals(earlier, revised):
    def images(path):
        if path.stat().st_size != COUNT * np.prod(SIZE):
            raise ValueError(f"Expected exactly {COUNT} full-size RGBA frames")
        return np.memmap(path, mode="r", dtype=np.uint8, shape=(COUNT, *SIZE))

    yield from zip(images(earlier), images(revised), strict=True)


def stacked(path, shot):
    args = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-xerror",
        "-threads",
        "3",
        "-ss",
        "18" if shot == "Dusk" else "27",
        "-i",
        path,
        "-frames:v",
        str(COUNT),
        "-filter_threads",
        "1",
        "-vf",
        "scale=in_range=tv:in_color_matrix=bt709:out_range=full,format=rgba",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        for frame in range(COUNT):
            buf = proc.stdout.read(int(np.prod(SIZE)))
            if len(buf) != np.prod(SIZE):
                raise ValueError(f"Missing data in {shot} at frame {frame}")
            yield np.frombuffer(buf, np.uint8).reshape(2, 540, 1920, 4)
        if proc.stdout.read(1) or proc.wait(timeout=45):
            raise ValueError(f"Failed to decode {path.name}")


def rows(shot, camera, raw=None, film=None):
    top = 0
    if raw:
        source = originals(*raw)
    else:
        source = stacked(film, shot)
        top = 332 if (shot, camera) == ("Dusk", "Moving") else 540
    for frame, pair in enumerate(source):
        for edition, line in zip(
            ("earlier", "revised"), measure(*pair, top), strict=True
        ):
            yield {
                "shot": shot,
                "camera": camera,
                "edition": edition,
                "frame": frame,
                "row": line[0],
                "columns": line[1],
                "paired_row": line[2],
                "paired_columns": line[3],
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shot", choices=("Dusk", "Waterfall"))
    parser.add_argument("camera", choices=("Moving", "Shore"))
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--raw", nargs=2, type=Path, metavar=("EARLIER", "REVISED"))
    inputs.add_argument(
        "--film", type=Path, help="Stacked One minute comparison for this camera"
    )
    args = parser.parse_args()
    cv.setNumThreads(1)
    results = rows(**vars(args))
    first = next(results)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(results)


if __name__ == "__main__":
    main()
