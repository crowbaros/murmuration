"""Locate quick changes of light for visual review of the four long flights."""

import argparse
import hashlib
import subprocess
from collections import deque
from pathlib import Path

import numpy as np

from check_viewer import VIEWS
from long_visit import FPS, SIZE, verify_file
from quiet_passages import BLOCK, BLOCKS, save

WIDTH, HEIGHT = (side // 12 for side in SIZE)
RADII = (1, 3, 6, 12)
DELTA = 22  # About a tenth of the 219-code limited-range luma span.


def pictures(pipe, count, width=WIDTH, height=HEIGHT):
    for _ in range(count):
        data = pipe.read(width * height)
        if len(data) != width * height:
            raise ValueError("Incomplete luma picture")
        yield (
            np.frombuffer(data, dtype=np.uint8).reshape(height, width).astype(np.int16)
        )
    if pipe.read(1):
        raise ValueError("Extra data after the final picture")


class Turns:
    """Follow alternating rises and falls at each fixed point across the film."""

    def __init__(self, first):
        self.high = first.copy()
        self.low = first.copy()
        self.direction = np.zeros(first.shape, dtype=np.int8)
        self.history = deque()
        self.count = np.zeros(first.shape, dtype=np.uint8)

    def add(self, now):
        # Count only the first crossing in each direction. While a rise
        # continues, move the peak from which a fall will be measured.
        rise = (self.direction <= 0) & (now - self.low >= DELTA)
        fall = (self.direction >= 0) & (self.high - now >= DELTA)
        self.direction[rise] = 1
        self.direction[fall] = -1
        self.high = np.where(rise, now, np.maximum(now, self.high))
        self.low = np.where(fall, now, np.minimum(now, self.low))

        if len(self.history) == FPS:
            self.count -= self.history.popleft()
        self.history.append(rise | fall)
        self.count += self.history[-1]
        return self.count


def peak(values, start):
    index = int(np.argmax(values))
    count = int(values[index])
    return (start + index if count else None), count


def measure(frames, radii=RADII):
    """Keep only two flanks of each comparison and the last second of turns."""
    recent = deque(maxlen=2 * max(radii) + 1)
    areas = {r: [] for r in radii}
    totals, repeated = [], []
    for index, frame in enumerate(frames):
        if not index:
            turns = Turns(frame)
        else:
            counts = turns.add(frame)
            if index >= FPS:
                repeated.append(np.count_nonzero(counts >= 6))
        totals.append(int(frame.sum()))
        recent.append(frame)
        for radius, samples in areas.items():
            if index < 2 * radius:
                continue
            centre = recent[-1 - radius]
            a, b = centre - recent[-1 - 2 * radius], centre - frame
            samples.append(
                (
                    np.count_nonzero((a >= DELTA) & (b >= DELTA)),
                    np.count_nonzero((a <= -DELTA) & (b <= -DELTA)),
                )
            )
    if not repeated or not all(areas.values()):
        raise ValueError("The comparison needs a full second and both flanks")

    # Include the first and last picture when measuring the largest
    # single step of the mean. Neither can centre a full window.
    steps = np.diff(totals)
    largest = int(np.abs(steps).argmax())
    end, cells = peak(repeated, FPS)
    summary = {
        "pictures": len(totals),
        "step_frame": largest + 1,
        "mean_step": float(steps[largest]) / frame.size,
        "second_end_frame": end,
        "repeated_cells": cells,
    }
    peaks = []
    for radius, samples in areas.items():
        rise, fall = np.asarray(samples).T
        row = {"radius": radius, "centres": len(samples)}
        for name, values in (("rise", rise), ("dip", fall), ("either", rise + fall)):
            row[name + "_frame"], row[name + "_cells"] = peak(values, radius)
        peaks.append(row)
    return summary, peaks


def inspect(path):
    verify_file(path, path.stem.split("-")[0])
    scale = f"scale={WIDTH}:{HEIGHT}:flags=area:in_range=tv:out_range=tv"
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "3",
        "-filter_threads",
        "1",
        "-i",
        path,
        "-map",
        "0:v:0",
        "-vf",
        f"{scale},format=yuv420p,extractplanes=y",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        with proc.stdout as stream:
            summary, peaks = measure(pictures(stream, BLOCK * BLOCKS))
        if proc.wait():
            raise ValueError("FFmpeg could not decode the film")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"film": path.stem, "sha256": digest, **summary}, [
        {"film": path.stem, **row} for row in peaks
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("films", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    options.output.mkdir(parents=True)
    results, areas = [], []
    for name in VIEWS:
        summary, rows = inspect(options.films.resolve() / f"{name}.mp4")
        results.append(summary)
        areas.extend(rows)
        print(name, summary["repeated_cells"], "cells changed repeatedly", flush=True)
    save(options.output / "changes.csv", results)
    save(options.output / "areas.csv", areas)
