import argparse
import json
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

from windows import measured_panels, presented_frames


def overlap(left, right):
    for frames in (left, right):
        if len(frames) < 2 or any(a[0] >= b[0] for a, b in pairwise(frames)):
            raise ValueError("Expected increasing presentation times on each panel")
    a = b = 0
    while a + 1 < len(left) and b + 1 < len(right):
        start = max(left[a][0], right[b][0])
        end_a, end_b = left[a + 1][0], right[b + 1][0]
        end = min(end_a, end_b)
        if start < end:
            yield end - start, left[a], right[b]
        if end_a <= end_b:
            a += 1
        if end_b <= end_a:
            b += 1


def separation(left, right):
    holds = Counter()
    for length, a, b in overlap(left, right):
        gap = round(abs(a[1] - b[1]) * 1000, 7)
        holds[gap] += length
    if not holds:
        raise ValueError("The panels have no common presentation interval")
    total = holds.total()
    result = {
        "duration_s": total / 1e9,
        "same_pct": 100 * holds[0] / total,
        "mean_ms": math.fsum(k * v for k, v in holds.items()) / total,
        "maximum_ms": max(holds),
    }
    elapsed = 0
    for gap, length in sorted(holds.items()):
        elapsed += length
        for pct in (50, 95, 99):
            if elapsed * 100 >= pct * total:
                result.setdefault(f"p{pct}_ms", gap)
    return result


def measure(folder, modes, warmup, seconds):
    if len(modes) != 2:
        raise ValueError("Choose a two-panel layout")
    windows, _, callbacks = measured_panels(
        folder / "windows.csv", modes, warmup, seconds, folder / "feedback.csv"
    )
    tracks = [
        [
            (time, float(row["world_s"]))
            for row, time, _, _ in presented_frames(w, callbacks)
        ]
        for w in windows
    ]
    return separation(*tracks)


def from_trial(root, layout):
    data = json.loads((root / "summary.json").read_bytes())
    modes = [p["mode"] for p in data["layouts"][layout]["panels"]]
    return measure(root / layout, modes, data["warmup"], data["seconds"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", type=Path)
    parser.add_argument("layout")
    args = parser.parse_args()
    print(json.dumps(from_trial(args.trial, args.layout), indent=2))


if __name__ == "__main__":
    main()
