"""Compare decoded luma with the matching picture and its immediate neighbours."""

import argparse
import csv
import hashlib
import math
import sys
from contextlib import ExitStack
from pathlib import Path

import numpy as np
from long_visit import FPS, SIZE, probe_file, verify_timeline
from replay_pixels import recording


def length(path):
    probe = probe_file(path)
    (video,) = [v for v in probe["streams"] if v["codec_type"] == "video"]
    frames = int(video["nb_read_packets"])
    # The reference may be a chaptered visit or a single continuous excerpt.
    # Only picture timestamps matter here. Both must start at frame zero.
    verify_timeline({**probe, "chapters": []}, frames // FPS, [], SIZE)
    return frames


def decode(stack, path, start, count):
    # Seek to a whole second and discard the prefix ourselves. Subsecond
    # trimming can cause the rawvideo muxer to fill a gap with duplicates.
    seconds, skip = divmod(start, FPS)
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-xerror",
        "-nostdin",
        "-protocol_whitelist",
        "file",
        "-threads",
        "3",
        "-filter_threads",
        "1",
        "-ss",
        str(seconds),
        "-i",
        path.absolute(),
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        "extractplanes=y",
        "-fps_mode",
        "passthrough",
        "-frames:v",
        str(skip + count),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    stream = stack.enter_context(recording(command))
    size = math.prod(SIZE)

    def read():
        plane = stream.read(size)
        if len(plane) != size:
            raise ValueError("Short luma plane")
        return np.frombuffer(plane, dtype=np.uint8)

    for _ in range(skip):
        read()
    for _ in range(count):
        yield read()
    if stream.read(1):
        raise ValueError("Extra luma bytes")


def error(a, b):
    if a is None:
        return None
    diff = np.subtract(a, b, dtype=np.float32)
    np.square(diff, out=diff)
    return float(diff.mean(dtype=np.float64))


def compare(source, clip, start):
    prior = next(source) if start else None
    here = next(source)
    for index, frame in enumerate(clip, start):
        after = next(source, None)
        score = error(here, frame)
        earlier, later = error(prior, frame), error(after, frame)
        nearest = min(x for x in (earlier, later) if x is not None)
        match = "tie"
        if score != nearest:
            match = "nearer" if score < nearest else "farther"
        yield {
            "reference_frame": index,
            "clip_y_sha256": hashlib.sha256(frame).hexdigest(),
            "mse_earlier": earlier,
            "mse": score,
            "mse_later": later,
            "psnr_db": 10 * math.log10(255**2 / score) if score else math.inf,
            "match": match,
        }
        prior, here = here, after
    if next(source, None) is not None:
        raise ValueError("Extra reference picture")


def check(source, clip, first):
    total, count = length(source), length(clip)
    if not FPS <= count <= 30 * FPS or not 0 <= first <= total - count:
        raise ValueError("The complete 1–30 second clip must fit inside the reference")
    start = max(0, first - 1)
    end = min(total, first + count + 1)
    with ExitStack() as stack:
        master = decode(stack, source, start, end - start)
        saved = decode(stack, clip, 0, count)
        return list(compare(master, saved, first))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("clip", type=Path)
    parser.add_argument(
        "--first",
        type=int,
        default=0,
        help="first shared frame in the reference, counting from zero",
    )
    args = parser.parse_args()
    rows = check(args.reference, args.clip, args.first)
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
