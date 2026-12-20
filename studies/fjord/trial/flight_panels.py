"""Compare whole and tiled views after the steering flock has had time to fly."""

import argparse
import csv
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

from crossing import joined_frames
from frames import read_frames
from shots import FLOCK_TAKES, PANELS
from walls import compare


# Record from launch. A seek would start a different flock at the chosen time.
def samples(take):
    # The crest falls halfway between whole seconds.
    rate = 2 if any(t % 1 for _, t in take.poses) else 1
    marks = {}
    for name, t in take.poses:
        frame = (take.lead + t) * rate
        if not 0 <= t < take.seconds or frame % 1:
            raise ValueError(f"No recorded frame for {name} at {t} s")
        if frame in marks or name in marks.values():
            raise ValueError(f"Duplicate capture for {name} at {t} s")
        marks[int(frame)] = name
    return rate, marks


FLIGHTS = {name: samples(take) for name, take in FLOCK_TAKES.items() if take.poses}
DEFAULT_TAKES = ("headland", "split", "crow")
MOTION_FPS = 30


def rectangle(panel):
    x, y, width, height = panel
    return f"{width}x{height}+{x}+{y}"


def motion_length(take):
    return (take.lead + take.seconds) * MOTION_FPS


def command(flight, layout, locked, tiled, *, motion=False):
    (width, height), panels = PANELS[layout]
    take = FLOCK_TAKES[flight]
    if motion:
        rate = MOTION_FPS
        frames = motion_length(take)
    else:
        rate, marks = FLIGHTS[flight]
        frames = max(marks) + 1
    focus = panels[1 if layout == "triple" else 0]
    args = [
        "--size",
        f"{width}x{height}",
        "--fps",
        str(rate),
        "--frames",
        str(frames),
        *take.launch(),
        "--portrait-area",
        rectangle(focus),
    ]
    if locked:
        args.append("--locked")
    if tiled:
        args.extend(["--panels", ",".join(map(rectangle, panels))])
    return args


def moving_frames(args, flight, locked):
    launch = [args.binary.resolve(), "record", "--pack", args.pack]
    whole, tiled = [
        launch + command(flight, "dual", locked, panels, motion=True)
        for panels in (False, True)
    ]
    take = FLOCK_TAKES[flight]
    camera = "shore" if locked else "moving"
    frames = joined_frames(
        whole,
        tiled,
        PANELS["dual"][0],
        motion_length(take),
        args.output,
        f"{flight} {camera}",
    )
    for i, (change, image) in enumerate(frames):
        yield (
            {
                "flight": flight,
                "camera": camera,
                "frame": i,
                "in_film": int(i >= take.lead * MOTION_FPS),
                **change,
            },
            image,
        )


def pictures(args, flight, layout, locked, tiled):
    size, _ = PANELS[layout]
    _, marks = FLIGHTS[flight]
    folder = args.output / ("panels" if tiled else "whole")
    suffix = "-shore" if locked else ""
    paths = {name: folder / f"{name}-{layout}{suffix}.png" for name in marks.values()}
    if not args.check_only:
        cmd = [args.binary.resolve(), "record", "--pack", args.pack]
        cmd.extend(command(flight, layout, locked, tiled))
        for index, rgba in enumerate(read_frames(cmd, size, max(marks) + 1)):
            if index in marks:
                path = paths[marks[index]]
                if not cv.imwrite(str(path), cv.cvtColor(rgba, cv.COLOR_RGBA2BGR)):
                    raise OSError(f"Cannot save {path.name}")
    return paths


def picture(path):
    image = cv.imread(str(path))
    if image is None or not np.ptp(image):
        raise ValueError(f"Missing or blank capture {path.name}")
    return image


def survey(args, takes=DEFAULT_TAKES):
    for layout, (size, panels) in PANELS.items():
        for flight in takes:
            rate, marks = FLIGHTS[flight]
            for locked in (False, True):
                whole = pictures(args, flight, layout, locked, False)
                tiled = pictures(args, flight, layout, locked, True)
                for index, name in marks.items():
                    result = compare(
                        picture(whole[name]), picture(tiled[name]), size, panels
                    )
                    yield {
                        "layout": layout,
                        "flight": flight,
                        "pose": name,
                        "seconds": index / rate,
                        "camera": "shore" if locked else "moving",
                        **result,
                    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--pack", type=Path)
    cli.add_argument(
        "--take",
        choices=FLIGHTS,
        action="append",
        help="Select one flight. Repeat for more. Defaults to headland, split and crow.",
    )
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--check-only", action="store_true")
    mode.add_argument(
        "--motion", action="store_true", help="Test every frame across two 4K outputs"
    )
    args = cli.parse_args()
    takes = dict.fromkeys(args.take or DEFAULT_TAKES)
    if not args.check_only:
        if not args.binary or not args.pack:
            cli.error("Specify --binary and --pack")
        args.output.mkdir(parents=True, exist_ok=args.motion)
        if not args.motion:
            (args.output / "panels").mkdir()
            (args.output / "whole").mkdir()
    cv.setNumThreads(2)
    if args.motion:
        rows = [
            row
            for flight in takes
            for locked in (False, True)
            for row, _ in moving_frames(args, flight, locked)
        ]
    else:
        rows = list(survey(args, takes))
    writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
