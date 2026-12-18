import argparse
from pathlib import Path

import numpy as np
from PIL import Image


def bill(path):
    with Image.open(path) as source:
        if source.width * 5 != source.height * 12:
            raise ValueError("Expected a 2.4 to 1 camera")
        frame = np.array(
            source.convert("L").resize((1200, 500), Image.Resampling.LANCZOS)
        )
    patch = frame[45:145, 716:858]
    mask = patch < 86
    masks = np.logical_or.accumulate(~mask, axis=1)
    lengths = (~masks).sum(axis=1)
    return int(716 + lengths.max()), int(45 + np.argmax(lengths))


def check(a, b):
    profile, gaze = map(bill, (a, b))
    shift = profile[0] - gaze[0]
    if not 18 <= shift <= 46:
        raise ValueError(
            f"Check the head turn at 1.65 and 5.65 seconds. Bill moved {shift} pixels at 1200 wide"
        )
    return profile, gaze


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("profile", type=Path)
    cli.add_argument("gaze", type=Path)
    args = cli.parse_args()
    print(check(args.profile, args.gaze))
