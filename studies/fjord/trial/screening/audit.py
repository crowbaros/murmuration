import argparse
import csv
import json
import subprocess
from contextlib import ExitStack, contextmanager
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

import numpy as np

from measure import sha

from .build import media
from .capture import verify
from .shots import LIBRARY, RATE, renderers, selected

WIDTH, HEIGHT = 480, 270


def timing(time_base, packets, count):
    step = Fraction(1, RATE) / Fraction(time_base)
    if len(packets) != count or step.denominator != 1:
        raise ValueError("Unexpected packet count or time base")
    keys = []
    for index, packet in enumerate(sorted(packets, key=lambda p: p["pts"])):
        if packet["pts"] != index * step or packet["duration"] != step:
            raise ValueError(f"Unexpected display time or duration at frame {index}")
        if "K" in packet["flags"]:
            keys.append(index)
    if not keys or keys[0] != 0:
        raise ValueError("Missing opening keyframe")
    return len(keys), max(b - a for a, b in pairwise([*keys, count]))


def describe(path, count):
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "packet=pts,duration,flags:stream=time_base,width,height",
            "-of",
            "json",
            path,
        ],
        timeout=120,
    )
    data = json.loads(probe)
    (stream,) = data["streams"]
    keys, longest = timing(stream["time_base"], data["packets"], count)
    return {
        "file": path.name,
        "pixels": f"{stream['width']}x{stream['height']}",
        "frames": count,
        "keyframes": keys,
        "max_gop_frames": longest,
        "bytes": path.stat().st_size,
        "sha256": sha(path),
    }


@contextmanager
def decode(path, width=WIDTH, height=HEIGHT):
    command = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-hwaccel",
        "none",
        "-threads",
        "4",
        "-i",
        path,
        "-map",
        "0:v:0",
        "-an",
        "-filter_threads",
        "2",
        "-vf",
        f"scale={width}:{height}:in_color_matrix=bt709:flags=area+accurate_rnd+full_chroma_int:out_range=full,format=rgb24",
        "-fps_mode",
        "passthrough",
        "-c:v",
        "rawvideo",
        "-threads",
        "1",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        try:
            yield process.stdout
            if process.wait(timeout=15):
                raise RuntimeError(f"Decode failed for {path.name}")
        finally:
            if process.poll() is None:
                process.kill()


def decoded_frames(streams, count, sizes):
    for index in range(count):
        frames = []
        for stream, length in zip(streams, sizes, strict=True):
            frame = stream.read(length)
            if len(frame) != length:
                raise ValueError(f"Incomplete decode at frame {index}")
            frames.append(frame)
        yield frames
    if any(stream.read(1) for stream in streams):
        raise ValueError("Extra frames after the end of the shot")


def compare(streams, count, size=WIDTH * HEIGHT * 3):
    changes = np.empty((count - 1, len(streams)))
    pairs = np.empty((count, len(streams) - 1))
    previous = None
    for i, images in enumerate(decoded_frames(streams, count, [size] * len(streams))):
        current = np.stack([np.frombuffer(v, dtype=np.uint8) for v in images]).astype(
            np.int16
        )
        if previous is not None:
            changes[i - 1] = np.abs(current - previous).mean(axis=1)
        pairs[i] = np.abs(current[0] - current[1:]).mean(axis=1)
        previous = current
    return changes, pairs


def compare_windows(streams, count, views):
    if len(views) < 3 or len(views) != len(streams):
        raise ValueError("Missing panel films")
    (_, _, width, height), *panels = views
    for x, y, w, h in panels:
        if x < 0 or y < 0 or min(w, h) < 1 or x + w > width or y + h > height:
            raise ValueError("Panel outside canvas")
    sizes = [w * h * 3 for _, _, w, h in views]
    changes = np.empty((count - 1, len(streams)))
    pairs = np.empty((count, len(panels)))
    prior = None
    for i, frames in enumerate(decoded_frames(streams, count, sizes)):
        current = [
            np.frombuffer(frame, dtype=np.uint8).astype(np.int16) for frame in frames
        ]
        whole = current[0].reshape(height, width, 3)
        for j, (x, y, w, h) in enumerate(panels):
            crop = whole[y : y + h, x : x + w]
            pairs[i, j] = np.abs(crop - current[j + 1].reshape(h, w, 3)).mean()
        if prior is not None:
            changes[i - 1] = [
                np.abs(a - b).mean() for a, b in zip(current, prior, strict=True)
            ]
        prior = current
    if pairs.max() > 2:
        raise ValueError(
            f"Panel differs from overview at frame {pairs.max(axis=1).argmax()}"
        )
    return changes, pairs


def audit(paths, count, windows=None, *, size=(WIDTH, HEIGHT)):
    print("Checking", *(p.name for p in paths), flush=True)
    rows = [describe(path, count) for path in paths]
    with ExitStack() as stack:
        if windows:
            if any(n % 8 for rect in windows.values() for n in rect):
                raise ValueError("Panel bounds must align at one eighth scale")
            views = [[n // 8 for n in rect] for rect in windows.values()]
            streams = [
                stack.enter_context(decode(path, w, h))
                for path, (_, _, w, h) in zip(paths, views, strict=True)
            ]
            changes, pairs = compare_windows(streams, count, views)
        else:
            streams = [stack.enter_context(decode(path, *size)) for path in paths]
            changes, pairs = compare(streams, count, size[0] * size[1] * 3)
    for index, (row, dist) in enumerate(zip(rows, changes.T, strict=True)):
        pair = pairs[:, index - 1] if index else None
        row.update(
            identical=int((dist == 0).sum()),
            mean_change=round(float(dist.mean()), 6),
            peak_change=round(float(dist.max()), 6),
            biggest_step_to=int(dist.argmax()) + 1,
            paired_to=rows[0]["file"] if index else "",
            mean_pair="" if pair is None else round(float(pair.mean()), 6),
            peak_pair="" if pair is None else round(float(pair.max()), 6),
            pair_step="" if pair is None else int(pair.argmax()),
        )
    return rows


def review(root, include):
    digests = set()
    for film in selected(root, include):
        variants = film.windows or renderers(root, film)
        for fixed in (False, True):
            paths = [
                root / media(root, film, engine, fixed, digests)["src"]
                for engine in variants
            ]
            if len(digests) != 1:
                raise ValueError("Different scene packs in the film set")
            yield from audit(paths, film.frames, film.windows)
        reference = root / "films/cycles.mp4"
        if film.name == "encounter" and reference.exists():
            verify(reference, (3840, 2160), film.frames)
            yield from audit([reference], film.frames)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("screening", type=Path)
    cli.add_argument("csv", type=Path)
    cli.add_argument("--films", nargs="+", choices=[m.name for m in LIBRARY])
    args = cli.parse_args()
    records = list(review(args.screening, args.films))
    with args.csv.open("x", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print("Films", len(records), "frames", sum(r["frames"] for r in records))
