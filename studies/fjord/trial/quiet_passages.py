"""Find a quieter half-minute in each four minutes of the four offline films."""

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path
from statistics import fmean

import numpy as np

from check_viewer import PASSAGES, VIEWS
from long_visit import FPS, SIZE, verify_file

WIDTH, HEIGHT = (side // 6 for side in SIZE)
PERIOD = 30
BLOCK = PERIOD * FPS
BLOCKS = 40
GROUP = 8


def pictures(stream, count, width=WIDTH, height=HEIGHT):
    for _ in range(count):
        data = stream.read(width * height * 3)
        if len(data) != width * height * 3:
            raise ValueError("Incomplete decoded picture")
        rgb = np.frombuffer(data, dtype=np.uint8).reshape(height, width, 3)
        r, g, b = rgb.astype(np.float32).transpose(2, 0, 1)
        yield 0.2126 * r + 0.7152 * g + 0.0722 * b
    if stream.read(1):
        raise ValueError("Extra pictures after the last frame")


def measure(frames, block=BLOCK):
    """Score only intervals inside a block. Track bright runs across boundaries."""
    steps, means, blocks = [], [], []
    previous = None
    longest = {"bright_frames": 0, "first_frame": None, "column": None, "row": None}
    peak = 0
    for index, frame in enumerate(frames):
        if index == 0:
            streak = np.zeros(frame.shape, dtype=np.uint32)
        bright = frame > 204
        peak = max(peak, np.count_nonzero(bright))
        streak += 1
        streak *= bright
        duration = int(streak.max())
        if duration > longest["bright_frames"]:
            y, x = divmod(int(streak.argmax()), frame.shape[1])
            longest = {
                "bright_frames": duration,
                "first_frame": index + 1 - duration,
                "column": x,
                "row": y,
            }
        means.append(float(frame.mean()))
        if previous is not None:
            steps.append(float(np.abs(frame - previous).mean()))
        previous = frame
        if len(means) == block:
            first = index + 1 - block
            blocks.append(
                {
                    "start_frame": first,
                    "mean_luma": fmean(means),
                    "mean_step": fmean(steps),
                    "peak_step": max(steps),
                    "peak_frame": first + 1 + int(np.argmax(steps)),
                }
            )
            previous = None
            steps.clear()
            means.clear()
    if not blocks or means:
        raise ValueError("Expected whole half-minutes")
    return blocks, {"peak_bright_cells": peak, **longest}


def passages(views):
    if set(views) != set(VIEWS):
        raise ValueError("Use both cameras for each flight")
    matches = []
    for index, blocks in enumerate(zip(*(views[v] for v in VIEWS), strict=True)):
        start = index * BLOCK
        if any(b["start_frame"] != start for b in blocks):
            raise ValueError("Mismatched time in four-view comparison")
        scores = [b["mean_step"] for b in blocks]
        matches.append(
            {
                "start_s": start // FPS,
                **dict(zip(VIEWS, scores, strict=True)),
                "joint": fmean(scores),
                "selected": 0,
            }
        )
    if len(matches) != BLOCKS:
        raise ValueError("Expected four twenty-minute films")
    for i in range(0, BLOCKS, GROUP):
        quiet = min(matches[i : i + GROUP], key=lambda row: row["joint"])
        quiet["selected"] = 1
    return matches


def inspect(path):
    name, _ = path.stem.split("-")
    verify_file(path, name)
    command = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "4",
        "-filter_threads",
        "2",
        "-i",
        path,
        "-map",
        "0:v:0",
        "-vf",
        f"scale={WIDTH}:{HEIGHT}:flags=area,format=rgb24",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as player:
        with player.stdout as pipe:
            blocks, light = measure(pictures(pipe, BLOCKS * BLOCK))
        if player.wait():
            raise ValueError("FFmpeg could not decode the film")
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    return blocks, {"film": path.stem, "sha256": digest, **light}


def save(path, rows):
    with path.open("x", newline="") as out:
        writer = csv.DictWriter(out, rows[0], lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
            )


def review(films, output):
    output.mkdir(parents=True)
    views, light, detail = {}, [], []
    for view in VIEWS:
        rows, run = inspect(films / f"{view}.mp4")
        light.append(run)
        views[view] = rows
        detail.extend({"film": view, **row} for row in rows)
        print(f"{view} · {len(rows) * BLOCK} frames", flush=True)
    matches = passages(views)
    save(output / "passages.csv", matches)
    save(output / "changes.csv", detail)
    save(output / "light.csv", light)
    chosen = tuple(r["start_s"] * FPS for r in matches if r["selected"])
    if chosen != PASSAGES:
        print("This render selects different stops from the review player.")
    print("Selected seconds", *(f // FPS for f in chosen))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("films", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    review(args.films.resolve(), args.output)
