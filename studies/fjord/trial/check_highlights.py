"""Compare SDR output with an earlier player and an independent reference curve."""

import argparse
import csv
import hashlib
import subprocess
import sys
from pathlib import Path

import numpy as np

SHOTS = {
    "sunset": "--moment 386529.55 --weather clearing --natural",
    "spring": "--sky fjord --moment 5244600 --weather fair --natural",
    "eclipse": "--cue eclipse --weather fair",
    "encounter": "--cue encounter --weather fair",
    "last": "--moment 383600 --weather clearing --natural",
    "june": "--sky fjord --moment 13687500 --weather fair --natural --locked --framing 160,16,4",
    "evening": "--moment 165900 --weather changing",
    "water": "--moment 166443 --weather changing",
    "squall": "--moment 91280 --seed 11322 --weather changing --natural",
    "feather": "--moment 166127 --weather changing",
    "glare": "--sky fjord --moment 2042643900 --weather fair --natural",
    "falls": "--moment 25509 --weather clearing --natural",
    "low": "--moment 386529.55 --weather fair --locked --detail low",
    "still": "--moment 166349 --weather changing",
    "crow": "--cue great --weather clearing",
    "passage": "--cue passage --weather changing",
}
TIMES = (0, 2, 6.2, 9.6, 13.5, 19.5, 24)


def sample(player, pack, name, dim, limited):
    args = [
        player.resolve(),
        "record",
        "--pack",
        pack,
        "--size",
        "960x540",
        "--flock",
        "2048",
        "--sample-at",
        ",".join(map(str, TIMES)),
        *SHOTS[name].split(),
    ]
    if dim:
        args.append("--dim")
    if limited:
        args.extend(["--highlights", "61"])
    data = subprocess.check_output(args, timeout=180)
    return np.frombuffer(data, "uint8").reshape(len(TIMES), 540, 960, 4)


def check(original, limited):
    # A rational shoulder joins the straight part at 93 with slope one
    # and reaches 155 at 255. Compute its gains separately from the player.
    levels = np.arange(256, dtype=np.float64)
    t = np.maximum(levels - 93, 0)
    shoulder = 62 * 162 * t / (62 * 162 + 100 * t)
    mapped = np.minimum(levels, 93) + shoulder
    gains = np.floor(0.5 + 65536 * mapped / np.maximum(levels, 1)).astype("uint32")
    rgb = original[..., :3]
    peak = rgb.max(axis=-1)
    expected = (rgb * gains[peak, None] + 32768) >> 16
    if not np.array_equal(expected, limited[..., :3]):
        raise ValueError("The capture does not match the reference curve")
    if not np.array_equal(original[..., 3], limited[..., 3]):
        raise ValueError("Alpha changed")
    if limited[..., :3].max() > 155:
        raise ValueError("SDR limit exceeded")
    dark = peak <= 93
    if not np.array_equal(original[dark], limited[dark]):
        raise ValueError("Shadow values changed")
    return int(dark.sum())


def compare(player, reference, pack, name, dim):
    original = sample(reference, pack, name, dim, False)
    if not np.array_equal(original, sample(player, pack, name, dim, False)):
        raise ValueError(f"Unrestricted picture changed in {name}, dim={dim}")
    limited = sample(player, pack, name, dim, True)
    return (
        name,
        int(dim),
        check(original, limited),
        original[..., :3].max(),
        limited[..., :3].max(),
        hashlib.sha256(original).hexdigest(),
        hashlib.sha256(limited).hexdigest(),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--shot", choices=SHOTS, action="append")
    args = parser.parse_args()
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(
        [
            "shot",
            "dim",
            "shadows",
            "peak",
            "limited_peak",
            "rgba_sha256",
            "limited_sha256",
        ]
    )
    for name in args.shot or SHOTS:
        for dim in (False, True):
            output.writerow(compare(args.player, args.reference, args.pack, name, dim))
            sys.stdout.flush()


if __name__ == "__main__":
    main()
