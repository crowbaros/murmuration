import argparse
import json
import math
from bisect import bisect_left, bisect_right
from collections import Counter
from itertools import pairwise
from operator import itemgetter
from pathlib import Path

from windows import measured_panels, presented_frames


def world_pacing(track, hz):
    """Measure world speed between visible frames and steps at the requested rate."""
    if (
        not math.isfinite(hz)
        or hz <= 0
        or len(track) < 2
        or not all(math.isfinite(t) for _, t in track)
        or any(a >= c or b >= d for (a, b), (c, d) in pairwise(track))
    ):
        raise ValueError("Expected increasing presentation and world times")
    elapsed = (track[-1][0] - track[0][0]) / 1e9
    # The player logs world seconds from a nanosecond clock. Subtracting
    # two large times can push an exact half-frame boundary over the edge.
    steps_ns = (round((b - a) * 1e9) for (_, a), (_, b) in pairwise(track))
    return {
        "world_s_per_s": (track[-1][1] - track[0][1]) / elapsed,
        "uneven_steps": sum(not 0.5e9 <= step * hz <= 1.5e9 for step in steps_ns),
    }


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


def handoff(left, right, size, *, rightward):
    """Compare centres in panorama pixels over the complete held crossing."""
    width, height = size
    middle = width / 2

    def crossing(track):
        if any(not (0 <= x < width and 0 <= y < height) for _, x, y in track):
            raise ValueError("The centre went out of view")
        changes = [
            b[0] for a, b in pairwise(track) if (a[1] < middle) != (b[1] < middle)
        ]
        if len(changes) != 1 or (track[0][1] < middle) != rightward:
            raise ValueError("Expected one crossing in the specified direction")
        return changes[0]

    a, b = crossing(left), crossing(right)
    interval = 0
    gap = 0.0
    stamps = (a, b)
    for length, (t, x, y), (s, u, v) in overlap(left, right):
        if (x < middle) != (u < middle):
            interval += length
            distance = math.hypot(x - u, y - v)
            if distance > gap:
                gap = distance
                stamps = (t, s)
    if interval != abs(a - b):
        raise ValueError("The logs do not cover the entire crossing")
    departure, arrival = (a, b) if rightward else (b, a)
    return {
        "centre": "once" if a == b else "neither" if departure < arrival else "both",
        "interval_ms": interval / 1e6,
        "gap_px": gap,
        "stamps": stamps,
    }


def world_window(*tracks, bounds):
    start, end = bounds
    if not (math.isfinite(start) and math.isfinite(end) and start < end):
        raise ValueError("Choose two increasing world times")
    if len(tracks) < 2:
        raise ValueError("Choose at least two panels")
    for track in tracks:
        if (
            len(track) < 2
            or not all(math.isfinite(t) for _, t in track)
            or any(a[0] >= b[0] or a[1] >= b[1] for a, b in pairwise(track))
        ):
            raise ValueError("Expected increasing presentation and world times")
    first = tracks[0]
    if start < first[0][1] or end > first[-1][1]:
        raise ValueError("Requested window extends beyond the first panel")
    left, right = (
        next(t for t, clock in first if clock >= value) for value in (start, end)
    )
    if left >= right or any(
        track[0][0] > left or track[-1][0] < right for track in tracks
    ):
        raise ValueError("No complete presentation window across the panels")
    selected = []
    stamp = itemgetter(0)
    for track in tracks:
        begin = bisect_right(track, left, key=stamp) - 1
        stop = bisect_left(track, right, key=stamp) + 1
        selected.append(track[begin:stop])
    return selected


def spread_ms(pictures):
    times = [picture[1] for picture in pictures]
    return round((max(times) - min(times)) * 1000, 7)


def visible_gaps(*tracks, threshold_ms):
    if not math.isfinite(threshold_ms) or threshold_ms < 0:
        raise ValueError("Choose a finite, nonnegative gap in milliseconds")
    total = apart = holds = sustained = 0
    consecutive = longest = maximum = 0
    example = longest_start = None
    for length, *pictures in overlap(*tracks):
        total += length
        gap = spread_ms(pictures)
        if gap <= threshold_ms:
            consecutive = 0
            continue
        apart += length
        if not consecutive:
            holds += 1
        if consecutive <= 16_000_000 < consecutive + length:
            sustained += 1
        consecutive += length
        if consecutive > longest:
            longest = consecutive
            # total is measured from the first common presentation.
            longest_start = (total - consecutive) / 1e9
        if length > maximum:
            maximum = length
            start = max(p[0] for p in pictures)
            example = {
                "from_ns": start,
                "until_ns": start + length,
                "gap_ms": gap,
                "world_s": [p[1] for p in pictures],
            }
    if not total:
        raise ValueError("The panels have no common presentation interval")
    return {
        "threshold_ms": threshold_ms,
        "apart_pct": 100 * apart / total,
        "holds": holds,
        "over_16ms": sustained,
        "longest_ms": longest / 1e6,
        "longest_start_s": longest_start,
        "longest_picture_ms": maximum / 1e6,
        "longest_picture": example,
    }


class InvalidPair(ValueError):
    """The chosen screens cannot form a pair in this visit."""


def separation(*tracks, threshold_ms=None, between=None):
    """Measure all screens, or the common coverage of two one-based screen numbers."""
    if between is not None:
        a, b = between
        if a == b or not (1 <= a <= len(tracks) and 1 <= b <= len(tracks)):
            raise InvalidPair("Choose two different screen numbers from this visit.")
        tracks = tracks[a - 1], tracks[b - 1]
    holds = Counter()
    first_ahead = second_ahead = 0
    for length, *pictures in overlap(*tracks):
        gap = spread_ms(pictures)
        holds[gap] += length
        if between is not None and gap:
            if pictures[0][1] > pictures[1][1]:
                first_ahead += length
            else:
                second_ahead += length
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
    if between is not None:
        result["first_ahead_pct"] = 100 * first_ahead / total
        result["second_ahead_pct"] = 100 * second_ahead / total
    if threshold_ms is not None:
        result["gaps"] = visible_gaps(*tracks, threshold_ms=threshold_ms)
    return result


def presented_tracks(folder, modes, warmup, seconds):
    windows, _, callbacks = measured_panels(
        folder / "windows.csv", modes, warmup, seconds, folder / "feedback.csv"
    )
    return window_tracks(windows, callbacks)


def window_tracks(windows, callbacks):
    return [
        [
            (time, float(row["world_s"]))
            for row, time, _, _ in presented_frames(w, callbacks)
        ]
        for w in windows
    ]


def measure(folder, modes, warmup, seconds):
    return separation(*presented_tracks(folder, modes, warmup, seconds))


def from_trial(root, layout, *, bounds=None, threshold_ms=None):
    data = json.loads((root / "summary.json").read_bytes())
    modes = [p["mode"] for p in data["layouts"][layout]["panels"]]
    tracks = presented_tracks(root / layout, modes, data["warmup"], data["seconds"])
    if bounds is not None:
        tracks = world_window(*tracks, bounds=bounds)
    return separation(*tracks, threshold_ms=threshold_ms)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", type=Path)
    parser.add_argument("layout")
    parser.add_argument(
        "--window",
        nargs=2,
        type=float,
        metavar=("START", "END"),
        help="World seconds at the first panel",
    )
    parser.add_argument(
        "--gap-ms", type=float, help="Inspect holds farther apart than this threshold"
    )
    args = parser.parse_args()
    result = from_trial(
        args.trial, args.layout, bounds=args.window, threshold_ms=args.gap_ms
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
