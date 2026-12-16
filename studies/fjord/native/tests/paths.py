import argparse
import json
import math
import subprocess
from pathlib import Path


def track(args, cue, start, gentle):
    command = [
        args.binary.resolve(),
        "track",
        "--pack",
        args.pack,
        "--cue",
        cue,
        "--at",
        str(start),
        "--fps",
        "12",
        "--frames",
        "97",
        "--size",
        "3840x2160",
    ]
    if gentle:
        command.append("--gentle")
    output = subprocess.check_output(command, text=True, timeout=45)
    (args.output / f"{cue}{'-gentle' if gentle else ''}.jsonl").write_text(output)
    frames = [json.loads(line) for line in output.splitlines()]
    assert len(frames) == 97
    return frames


def test(args, cue, start, count, kind, gentle=False):
    frames = track(args, cue, start, gentle)
    centres = []
    last = {}
    prior_time = frames[0]["time"]
    velocity = []
    for frame in frames:
        bands = [
            b
            for b in frame["bands"]
            if (b["shape"] == 8 if cue == "gathering" else b["kind"] == kind)
        ]
        assert sum(b["count"] for b in bands) == count
        centres.append(sum(b["centres"] for b in bands))
        positions = {}
        for band in bands:
            for sample in band["samples"]:
                i, x, y, z, u, v, h = sample
                assert all(map(math.isfinite, sample))
                identity = tuple(band["seed"]) + (i, h)
                point = (x, y, z)
                assert identity not in positions
                positions[identity] = point
                if last and 0 < u < 1 and 0 < v < 1:
                    dt = frame["time"] - prior_time
                    velocity.append(math.dist(last[identity], point) / dt)
        if last:
            assert last.keys() == positions.keys()
        last = positions
        prior_time = frame["time"]
    assert max(centres) > count * 0.94
    assert max(velocity) < 38
    print(
        cue,
        "gentle" if gentle else "full",
        "identities",
        len(last),
        "peak in frame",
        max(centres),
        "of",
        count,
        "fastest sample",
        round(max(velocity), 2),
    )


def uneven_pair(args):
    for name, size, panel, other in (
        ("top", "5568x3072", "3840x2160+0+0", "1728x3072+3840+0"),
        ("bottom", "3424x2560", "1920x1080+0+1480", "1440x2560+1984+0"),
    ):
        command = [
            args.binary.resolve(),
            "track",
            "--pack",
            args.pack,
            "--cue",
            "great",
            "--moment",
            "691",
            "--at",
            "8.6",
            "--size",
            size,
            "--panels",
            f"{panel},{other}",
            "--portrait-area",
            panel,
            "--fps",
            "12",
            "--frames",
            "25",
        ]
        output = subprocess.check_output(command, text=True, timeout=45)
        (args.output / f"joined-{name}.jsonl").write_text(output)
        frames = [json.loads(row) for row in output.splitlines()]
        assert len(frames) == 25
        for frame in frames:
            (band,) = [b for b in frame["bands"] if b["kind"] == 1]
            assert band["count"] == band["centres"] > 30000
            assert sum(frame["views"]) == frame["centres"]
            selected = frame["views"][int(name == "bottom")]
            assert selected >= band["count"]
        print(name, len(frames), "views with all formation centres on screen")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("binary", "pack", "output"):
        parser.add_argument(name, type=Path)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    test(options, "gathering", 36, 100000, 0)
    test(options, "gathering", 38, 23000, 0, True)
    test(options, "great", 5.6, 38170, 1)
    test(options, "awakening", 18.8, 38170, 8)
    uneven_pair(options)
