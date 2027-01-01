"""Compare native flights a picture at a time, before any video encoding."""

import argparse
import csv
import hashlib
import struct
import subprocess
import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from long_visit import SIZE, direction
from shots import FLOCK_TAKES

# The two opening flights use the standalone idle profile, which is not
# saved in a scene file. The longer pair travels the full steering history.
IDLE = {"ridge": (209076, 1280, 720), "sound": (250453, 720, 1280)}
EVENINGS = ("evening", "open")
COLUMNS = (
    "view",
    "player",
    "width",
    "height",
    "fps",
    "first_frame",
    "frames",
    "changed_frames",
    "changed_pixels",
    "peak_rgb",
    "changed_alpha",
    "reference_sha256",
    "player_sha256",
)


def size(name):
    """Width, height, frames per second, time in seconds and frames per block."""
    if name in IDLE:
        _, width, height = IDLE[name]
        return width, height, 30, 18, 30
    return *SIZE, 2, FLOCK_TAKES[name].seconds, 60


def launch(players, name, locked, folder):
    if name in IDLE:
        return [
            "--idle",
            "--natural",
            "--moment",
            str(IDLE[name][0]),
            "--seed",
            "9801",
            "--flock",
            "2048",
            *(["--locked"] if locked else []),
        ]
    path = folder / "opening.json"
    settings = subprocess.check_output(
        [*players[0], *direction(name, locked)], timeout=30
    )
    path.write_bytes(settings)
    replay = ["--replay", path]
    for player in players:
        if subprocess.check_output([*player, "scene", *replay], timeout=30) != settings:
            raise ValueError("The players disagree on the saved opening")
    return replay


@contextmanager
def recording(command, log=None):
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log) as child:
        try:
            yield child.stdout
            if child.wait(timeout=30) != 0:
                raise ValueError("Recording failed")
        finally:
            if child.poll() is None:
                child.kill()


def changed_pixels(left, right):
    """Yield the pixel offset and both RGBA values in scan order."""
    if len(left) != len(right) or len(left) % 4:
        raise ValueError("Expected two complete RGBA pictures of equal size")
    # A change can cover a few pixels in an entire film. Skip equal spans
    # in bulk and unpack just the affected parts, on RGBA boundaries.
    for start in range(0, len(left), 4096):
        a, b = left[start : start + 4096], right[start : start + 4096]
        if a == b:
            continue
        pairs = zip(
            struct.iter_unpack("4B", a), struct.iter_unpack("4B", b), strict=True
        )
        for offset, (p, q) in enumerate(pairs, start // 4):
            if p != q:
                yield offset, p, q


def differences(left, right):
    """Count affected pixels once, even if more than one channel changed."""
    pixels = peak = alpha = 0
    for _, p, q in changed_pixels(left, right):
        pixels += 1
        peak = max(peak, *(abs(p[i] - q[i]) for i in range(3)))
        alpha += p[3] != q[3]
    return pixels, peak, alpha


def blocks(streams, view, shape):
    width, height, fps, seconds, length = shape
    total = fps * seconds
    count = width * height * 4
    for start in range(0, total, length):
        hashes = [hashlib.sha256() for _ in streams]
        changed = [[0, 0, 0, 0] for _ in streams[1:]]
        frames = min(length, total - start)
        for frame in range(start, start + frames):
            for n, stream in enumerate(streams):
                data = stream.read(count)
                if len(data) != count:
                    raise ValueError(f"{view} frame {frame} short on player {n + 1}")
                hashes[n].update(data)
                if n == 0:
                    original = data
                elif data != original:
                    pixels, peak, alpha = differences(original, data)
                    stats = changed[n - 1]
                    stats[0] += 1
                    stats[1] += pixels
                    stats[2] = max(stats[2], peak)
                    stats[3] += alpha
        for player, stats in enumerate(changed, 2):
            yield (
                view,
                player,
                width,
                height,
                fps,
                start,
                frames,
                *stats,
                hashes[0].hexdigest(),
                hashes[player - 1].hexdigest(),
            )
    for n, stream in enumerate(streams, 1):
        if stream.read(1):
            raise ValueError(f"{view} trailing data on player {n}")


def compare(players, name, locked):
    view = name + ("-shore" if locked else "-moving")
    width, height, fps, seconds, _ = shape = size(name)
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        args = [
            "record",
            *launch(players, name, locked, Path(tmp)),
            "--size",
            f"{width}x{height}",
            "--fps",
            str(fps),
            "--frames",
            str(fps * seconds),
        ]
        streams = [
            stack.enter_context(recording([*player, *args])) for player in players
        ]
        yield from blocks(streams, view, shape)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("players", type=Path, nargs="+")
    parser.add_argument("--take", choices=(*IDLE, *EVENINGS))
    parser.add_argument(
        "--camera", choices=("moving", "shore"), help="default: both cameras"
    )
    args = parser.parse_args(argv)
    players = [
        [path.resolve(), "--pack", args.pack.resolve()]
        for path in (args.reference, *args.players)
    ]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    mismatch = False
    cameras = (False, True) if args.camera is None else (args.camera == "shore",)
    for name in [args.take] if args.take else (*IDLE, *EVENINGS):
        for locked in cameras:
            for row in compare(players, name, locked):
                writer.writerow(row)
                sys.stdout.flush()
                mismatch |= row[-2] != row[-1]
    if mismatch:
        sys.exit("The raw pictures differ. See the per-block counts.")


if __name__ == "__main__":
    main()
