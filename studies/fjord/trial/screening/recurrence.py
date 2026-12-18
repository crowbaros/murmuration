import argparse
import csv
from itertools import combinations_with_replacement
from pathlib import Path

import numpy as np
from PIL import Image

from builds import sha

from .clock import COLUMNS, LENGTH, MODES, ROWS, load


def thumbnails(sheet, size=(32, 18)):
    w, h = size
    reduced = sheet.convert("RGB").resize((COLUMNS * w, ROWS * h), Image.Resampling.BOX)
    pixels = np.asarray(reduced).reshape(ROWS, h, COLUMNS, w, 3)
    return pixels.transpose(0, 2, 1, 3, 4).reshape(LENGTH, -1)


def visit(folder, sheets):
    pictures = []
    for digest in sheets:
        with Image.open(folder / (digest + ".webp")) as image:
            pictures.append(thumbnails(image))
    return np.concatenate(pictures)


def closest(a, b, length, *, same):
    n, m = len(a), len(b)
    if length < 1 or min(n, m) < length or (same and n < 2 * length):
        raise ValueError("Need two complete, separate intervals")
    first = a.astype(np.float64)
    second = b.astype(np.float64)
    squares = first @ second.T
    squares *= -2
    squares += np.square(first).sum(axis=1)[:, None]
    squares += np.square(second).sum(axis=1)[None, :]
    sums = np.zeros((n + 1, m + 1))
    for i in range(n):
        sums[i + 1, 1:] = sums[i, :-1] + squares[i]
    windows = sums[length:, length:] - sums[:-length, :-length]
    if same:
        indices = np.triu_indices(len(windows), k=length)
        scores = windows[indices]
        best = scores.argmin()
        x, y = indices[0][best], indices[1][best]
    else:
        scores = windows.ravel()
        x, y = np.unravel_index(scores.argmin(), windows.shape)
    errors = np.sqrt(scores / (length * first.shape[1]))
    return {
        "comparisons": int(scores.size),
        "identical": int(np.count_nonzero(scores == 0)),
        "first_s": int(x),
        "second_s": int(y),
        "minimum_rmse": round(float(errors.min()), 7),
        "median_rmse": round(float(np.median(errors)), 7),
    }


def compare(root, pack):
    clock = load(root, sha(pack))
    visits = {"first": clock, **clock["returns"]}
    for mode in MODES:
        previews = {}
        for key, data in visits.items():
            folder = root / "clock"
            if key != "first":
                folder /= key
            previews[key] = visit(folder, data["sheets"][mode])
        for first, second in combinations_with_replacement(visits, 2):
            row = closest(previews[first], previews[second], 60, same=first == second)
            yield {"mode": mode, "first": first, "second": second, **row}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("screening", type=Path)
    cli.add_argument("report", type=Path)
    cli.add_argument("--pack", type=Path, required=True)
    args = cli.parse_args()
    data = list(compare(args.screening, args.pack))
    with args.report.open("x", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    print("Pairs", sum(r["comparisons"] for r in data))
    print("Exact repeats at 32 × 18", sum(r["identical"] for r in data))
