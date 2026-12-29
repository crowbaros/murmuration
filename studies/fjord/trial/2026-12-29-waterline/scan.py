"""Look for wide, dark horizontal strokes in decoded 1080p Fjord films."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

TOP = 378
STOP = 1008
WIDTH = 1920
HEIGHT = STOP - TOP + 20
SPAN = WIDTH // 10
FIELDS = (
    "frame",
    "row",
    "columns",
    "step_row",
    "step_count",
    "band_row",
    "left",
    "support",
)


def crossings(plane):
    """Look for a dark stroke, then find the densest tenth of a row."""
    centre = plane[12:-8]

    def brighter(other, by):
        delta = cv.subtract(other, centre)
        return cv.threshold(delta, by - 1, 1, cv.THRESH_BINARY)[1]

    def counts(mask):
        return cv.reduce(mask, 1, cv.REDUCE_SUM, dtype=cv.CV_32S)[:, 0]

    def peak(sums):
        row = sums.argmax()
        return int(row) + TOP, int(sums[row])

    step = brighter(plane[16:-4], 21)
    upper = brighter(plane[:-20], 13)
    lower = brighter(plane[20:], 18)
    stroke = cv.bitwise_and(cv.bitwise_and(step, upper), lower)
    totals = counts(stroke)

    # Sum every 192-column window. Zero padding lies outside the search.
    boxes = cv.boxFilter(
        stroke,
        cv.CV_16U,
        (SPAN, 1),
        anchor=(0, 0),
        normalize=False,
        borderType=cv.BORDER_CONSTANT,
    )
    _, support, _, (left, row) = cv.minMaxLoc(boxes[:, : WIDTH - SPAN + 1])
    return (*peak(totals), *peak(counts(step)), row + TOP, left, int(support))


def check(path):
    """Require the same geometry and code range without a scaling or RGB conversion."""
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-of",
            "json",
            "-show_entries",
            "stream=width,height,pix_fmt,color_range,color_space",
            path,
        ],
        timeout=15,
    )
    if json.loads(probe)["streams"] != [
        {
            "width": WIDTH,
            "height": 1080,
            "pix_fmt": "yuv420p",
            "color_range": "tv",
            "color_space": "bt709",
        }
    ]:
        raise ValueError("Expected a 1920 × 1080 limited-range BT.709 film")


def samples(path, start=0, count=None):
    check(path)
    cv.setNumThreads(1)
    options = ["-ss", str(start)] if start else []
    limit = ["-frames:v", str(count)] if count is not None else []
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-filter_threads",
        "1",
        "-threads",
        "2",
        *options,
        "-i",
        path,
        "-an",
        "-map",
        "0:v:0",
        "-vf",
        f"extractplanes=y,crop={WIDTH}:{HEIGHT}:0:{TOP - 12}",
        *limit,
        "-pix_fmt",
        "gray",
        "-fps_mode",
        "passthrough",
        "-threads",
        "1",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    n = 0
    with subprocess.Popen(
        args, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL
    ) as player:
        try:
            while data := player.stdout.read(WIDTH * HEIGHT):
                plane = np.frombuffer(data, dtype=np.uint8).reshape(HEIGHT, WIDTH)
                yield (n, *crossings(plane))
                n += 1
            if player.wait(timeout=10) != 0:
                raise ValueError("Could not decode the film")
        finally:
            if player.poll() is None:
                player.kill()
    if not n or (count is not None and n != count):
        raise ValueError(f"Unexpected duration of {n} frames")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=Path)
    parser.add_argument("--start", type=int, default=0, help="First second")
    parser.add_argument("--frames", type=int, help="Number of frames to decode")
    args = parser.parse_args()
    if args.start < 0 or (args.frames is not None and args.frames < 1):
        parser.error("Choose a nonnegative start and a positive frame count")
    path = args.film.resolve(strict=True)
    if not path.is_file():
        parser.error("Choose a local recording")
    table = csv.writer(sys.stdout, lineterminator="\n")
    table.writerow(FIELDS)
    table.writerows(samples(path, args.start, args.frames))


if __name__ == "__main__":
    main()
