import argparse
import json
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

from windows import measured_panels, presented_frames


def overlap(*tracks):
    if len(tracks) < 2:
        raise ValueError("Choose at least two panels")
    for frames in tracks:
        if len(frames) < 2 or any(a[0] >= b[0] for a, b in pairwise(frames)):
            raise ValueError("Expected increasing presentation times on each panel")
    streams = [iter(frames) for frames in tracks]
    visible = [next(stream) for stream in streams]
    upcoming = [next(stream) for stream in streams]
    start = max(frame[0] for frame in visible)
    while True:
        end = min(frame[0] for frame in upcoming)
        if start < end:
            yield end - start, *visible
            start = end
        for i, frame in enumerate(upcoming):
            if frame[0] == end:
                visible[i] = frame
                upcoming[i] = next(streams[i], None)
                if upcoming[i] is None:
                    return


def separation(*tracks):
    holds = Counter()
    for length, *pictures in overlap(*tracks):
        times = [picture[1] for picture in pictures]
        gap = round((max(times) - min(times)) * 1000, 7)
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


def presented_tracks(folder, modes, warmup, seconds):
    windows, _, callbacks = measured_panels(
        folder / "windows.csv", modes, warmup, seconds, folder / "feedback.csv"
    )
    return [
        [
            (time, float(row["world_s"]))
            for row, time, _, _ in presented_frames(w, callbacks)
        ]
        for w in windows
    ]


def measure(folder, modes, warmup, seconds):
    return separation(*presented_tracks(folder, modes, warmup, seconds))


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
