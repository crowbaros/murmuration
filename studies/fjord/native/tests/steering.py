"""Check the same steering bank in a Vulkan survey and rendered SDR views."""

import argparse
import json
import math
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np


def check_stroke(binary, pack):
    """Isolate one westbound bird in profile against the clearing sky."""
    crop = [
        "--size",
        "7680x4320",
        "--panels",
        "192x96+3408+1808",
        "--panel-size",
        "576x288",
        "--fps",
        "30",
        "--frames",
        "10",
        "--moment",
        "383600",
        "--seed",
        "42",
        "--weather",
        "clearing",
        "--natural",
        "--locked",
    ]

    def record(count):
        data = subprocess.check_output(
            [binary, "record", "--pack", pack, "--flock", str(count), *crop],
            timeout=90,
        )
        return np.frombuffer(data, dtype=np.uint8).reshape(10, 288, 576, 4)[:, :, :, 1]

    # Subtract the same flight without the crow. Find its spine by the
    # widest row and follow the wing from there to both ends of the beat.
    silhouettes = record(0).astype(np.int16) - record(1) > 50
    profiles = []
    for mask in silhouettes:
        spine = mask.sum(axis=1).argmax()
        y, x = np.nonzero(mask)
        assert x.size, "lost the crow during its wingbeat"
        profiles.append((y - spine, x))
    for direction in (-1, 1):
        poses = ((direction * offset, x) for offset, x in profiles)
        height, x = max(poses, key=lambda pair: pair[0].max())
        span = height.max()
        assert span >= 20, "incomplete stroke"
        # In this view the bill points left. At full reach the outer
        # primaries sweep back behind a broad wrist on both strokes.
        wrist = x[(height > 0.38 * span) & (height < 0.65 * span)]
        tips = x[height > 0.84 * span]
        assert np.ptp(wrist) > 17 and tips.mean() - wrist.mean() > 3.5, (
            "straight wing in profile",
            direction,
            np.ptp(wrist),
            tips.mean() - wrist.mean(),
        )


def check_moonlight(binary, pack):
    """Look for light on a few wings and a broken reflection underneath."""
    crop = [
        "--size",
        "1920x1080",
        "--panels",
        "680x640+632+428",
        "--panel-size",
        "680x640",
        "--fps",
        "1",
        "--frames",
        "26",
        "--moment",
        "165900",
        "--seed",
        "9801",
        "--natural",
        "--locked",
    ]

    def record(count):
        data = subprocess.check_output(
            [binary, "record", "--pack", pack, "--flock", str(count), *crop],
            timeout=90,
        )
        return np.frombuffer(data, np.uint8).reshape(26, 640, 680, 4)[..., 1].copy()

    delta = np.subtract(record(2048), record(0), dtype=np.int16)
    flight = delta[:, :288]
    bright = np.count_nonzero(flight > 7, axis=(1, 2))
    dark = np.count_nonzero(flight < -7, axis=(1, 2))
    print("Moonlit wing pixels by second", bright, "peak change", flight.max())
    assert not bright[0] and np.count_nonzero(bright[17:] > 4) >= 3
    assert bright.sum() < 0.1 * dark.sum() and flight.max() < 96

    water = delta[:, 464:]
    reflected = np.count_nonzero(water < -7, axis=(1, 2))
    print("Reflected wing pixels by second", reflected)
    assert np.count_nonzero(reflected[10:20] > 60) >= 6
    assert reflected[:6].mean() < 0.1 * reflected[10:20].mean()
    assert water.max() < 4


def check_approach(trace, split):
    """A few birds from the Great Crow cross into the bank before the peak."""
    cue = ["--cue", "great", "--at", "-14.4"]
    solo = trace(1, 28, *cue, count=0)
    joined = trace(4, 28, *cue)
    pair = trace(1, 28, *cue, *split)

    def samples(frame, kind):
        (group,) = [b for b in frame["bands"] if b["kind"] == kind]
        return np.asarray(group["samples"])

    def separation(points, centre):
        # Compare projected centres. The two groups fly at different depths.
        pixels = (points[:, 4:6] - centre) * [1920, 1080]
        return np.linalg.norm(pixels, axis=1).mean()

    # Use the same speed limit as the other authored paths in paths.py.
    positions = np.array([samples(f, 1)[:, 1:4] for f in joined])
    assert 4 * np.linalg.norm(np.diff(positions, axis=0), axis=2).max() < 38
    frames = zip(solo, joined[::4], pair, strict=True)
    for second, (a, b, c) in enumerate(frames, -24):
        original, gathering = samples(a, 1), samples(b, 1)
        assert np.array_equal(gathering, samples(c, 1))
        if second <= -20 or second >= -4:
            assert np.array_equal(original, gathering)
        if second == -8:
            assert np.array_equal(original[:, 2], gathering[:, 2])
            changed = np.linalg.norm((gathering - original)[:, 1:4], axis=1) > 1
            assert changed.any() and not changed.all(), "no leading group"
            centre = samples(b, 9)[:, 4:6].mean(axis=0)
            before = separation(original[changed], centre)
            assert separation(gathering[changed], centre) < before - 10


def main(binary, pack, output):
    output.mkdir(parents=True, exist_ok=True)
    common = [
        "--pack",
        pack,
        "--size",
        "1920x1080",
        "--moment",
        "691",
        "--seed",
        "9801",
    ]
    split = ["--panels", "817x1080+0+0,1103x1080+817+0"]
    steady = ["--locked", "--natural"]

    def trace(fps, seconds, *flags, count=2048):
        result = subprocess.check_output(
            [
                binary,
                "track",
                *common,
                "--flock",
                str(count),
                "--frames",
                str(fps * seconds + 1),
                "--fps",
                str(fps),
                *flags,
            ],
            text=True,
            timeout=120,
        )
        frames = [json.loads(line) for line in result.splitlines()]
        assert len(frames) == fps * seconds + 1
        return frames

    def bank(frame):
        (live,) = [b for b in frame["bands"] if b["kind"] == 9]
        return live

    def render(name, *flags, count=2048):
        path = output / f"{name}.png"
        subprocess.run(
            [binary, "still", *common, "--flock", str(count), *flags, "--output", path],
            check=True,
            timeout=90,
        )
        image = cv.imread(str(path))
        assert image.shape == (1080, 1920, 3)
        return image

    cv.setNumThreads(2)
    check_stroke(binary, pack)
    check_moonlight(binary, pack)
    check_approach(trace, split)
    # Hold the time, seed and view geometry constant while changing both the
    # display rate and the number of panels. Compare all samples at shared times.
    full = trace(60, 3, *steady)
    pair = trace(30, 28, *steady, *split)
    slow = trace(1, 28, *steady)
    previous = {}
    crossings = set()
    for frame in full:
        b = bank(frame)
        assert b["count"] == 2048 and 0 <= b["centres"] <= b["count"]
        for i, x, y, z, u, v, variation in b["samples"]:
            assert all(map(math.isfinite, [x, y, z, u, v, variation])) and z > 0
            if i in previous:
                p, side, key = previous[i]
                assert key == variation
                assert 5.98 <= 60 * math.dist((x, y, z), p) <= 20.01
                if side and u * 1920 >= 817 and 0 <= v < 1:
                    crossings.add(i)
            previous[i] = ((x, y, z), u * 1920 < 817, variation)
    for index, a in enumerate(full[::2]):
        b = pair[index]
        assert bank(a) == bank(b)
        assert a["centres"] == sum(b["views"])
    for a, b in zip(slow, pair[::30], strict=True):
        assert bank(a) == bank(b)
        assert a["centres"] == sum(b["views"])

    # Follow the first birds back across the same join after the split.
    # The trailing birds should still be coming round from the far side.
    left, right = set(), set()
    for i, _, _, _, u, v, _ in bank(pair[-1])["samples"]:
        if 0 <= u < 1 and 0 <= v < 1:
            (left if u * 1920 < 817 else right).add(i)
    returned = crossings & left
    assert returned and right - crossings, "no fold back across the display join"
    print(
        "Identical sampled paths at 1, 30 and 60 fps, returning identities",
        sorted(returned),
    )

    for density in [1, 8192]:
        assert bank(trace(1, 0, *steady, count=density)[0])["count"] == density
    for front in ["fair", "rain"]:
        samples = [
            bank(frame)["samples"] for frame in trace(1, 3, *steady, "--weather", front)
        ]
        if front == "fair":
            fair = samples
        else:
            assert fair[0] == samples[0] and fair[-1] != samples[-1]

    # A formation leaves clear sky around its silhouette. The extra bank
    # keeps its course out of view, even when the camera takes a different path.
    directed = trace(1, 19, "--cue", "great", count=64)
    ordinary = trace(1, 19, "--cue", "great", "--natural", count=64)
    for second, (a, b) in enumerate(zip(directed, ordinary, strict=True)):
        if abs(second - 9.6) <= 4:
            assert all(group["kind"] != 9 for group in a["bands"])
        else:
            assert [s[:4] for s in bank(a)["samples"]] == [
                s[:4] for s in bank(b)["samples"]
            ]

    # Keep the bank solid until the arriving Great Crow reaches the inlet.
    # Silhouettes and shadows share a shorter approach than the return.
    groups = trace(1, 36, "--cue", "great", "--at", "-8.4", count=64)
    for second, frame in enumerate(groups, -18):
        if abs(second) <= 4:
            assert all(b["kind"] != 9 for b in frame["bands"])
            continue
        state = bank(frame)["visibility"]
        assert sum(state.values()) == 64
        if second <= -10 or second == 18:
            assert state["full"] == 64
        elif second == -7:
            assert min(state.values()) > 0 and state["partial"] < 32
        elif second == 11:
            assert min(state["full"], state["hidden"]) >= 24
            assert state["partial"] > 0
    for start in [groups[:14], reversed(groups[-14:])]:
        hidden = [bank(frame)["visibility"]["hidden"] for frame in start]
        assert hidden == sorted(hidden)

    # The incoming edge is in the inlet, even when we move the camera
    # or the join. Compare every common pose through the six-second sweep.
    arrival = ["--cue", "great", "--at", "-0.4"]
    wide = trace(30, 6, *arrival, count=64)
    shore = trace(60, 6, *arrival, "--locked", *split, count=64)
    for moving, fixed in zip(wide[:-1], shore[:-1:2], strict=True):
        assert bank(moving)["visibility"] == bank(fixed)["visibility"]
    for frame in (wide[-1], shore[-1]):
        assert all(b["kind"] != 9 for b in frame["bands"])
    hidden = [bank(frame)["visibility"]["hidden"] for frame in shore[:-1]]
    assert hidden == sorted(hidden)

    pause = trace(12, 1, "--cue", "still", "--at", "9.1")
    positions = [bank(f)["samples"] for f in pause]
    assert all(
        [s[:4] for s in sample] == [s[:4] for s in positions[0]] for sample in positions
    )
    # The Last Bird withdraws every bank together on the inlet-wide curve.
    early = trace(1, 0, "--cue", "last", "--at", "8.8", count=64)[0]
    assert bank(early)["visibility"]["partial"] == 64
    last = trace(1, 0, "--cue", "last", "--at", "30.8")[0]
    assert not last["bands"]

    original = render("study", *steady, count=0)
    live = render("steering", *steady)
    pair = render("pair", *steady, *split)
    changed = int(np.count_nonzero(cv.absdiff(live, original).max(axis=2) > 5))
    error = cv.absdiff(live, pair).max(axis=2)
    seam = error[:, 815:819]
    assert changed > 1000
    assert (
        np.mean(error > 5) < 0.001 and seam.mean() < 0.25 and np.mean(seam > 5) < 0.001
    )
    print(
        "Changed pixels",
        changed,
        "join mean",
        float(seam.mean()),
        "join peak",
        int(seam.max()),
    )
    for name, peak in [
        ("great", 9.6),
        ("passage", 9.6),
        ("eclipse", 9.6),
        ("leviathan", 23.8),
        ("awakening", 22.4),
    ]:
        centre = ["--cue", name, "--at", str(peak)]
        assert np.array_equal(
            render(name + "-study", *centre, count=0), render(name, *centre)
        ), f"live bank interrupts {name}"
    silent = ["--cue", "last", "--at", "30.8"]
    assert np.array_equal(
        render("solitude", *silent, count=0), render("empty", *silent)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("binary", "pack", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    main(args.binary.resolve(), args.pack, args.output)
