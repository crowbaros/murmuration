"""Compare the spectacle picker with a flock steered from the opening."""

import argparse
import csv
import hashlib
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from check_viewer import SPECTACLES, timecode
from long_visit import FPS, SIZE
from replay_pixels import differences, recording

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio"))
from scene import Scene, capture_time
from selections import EVENING

# Compare only the first figure in the three shorter flights.
TAKES = {
    "evening": (165900, SPECTACLES),
    "eclipse": (170264, ((407, "eclipse"),)),
    "leviathan": (11430, ((625, "leviathan"),)),
    "awakening": (39020, ((583, "awakening"),)),
}
CAMERAS = ("moving", "shore")
COLUMNS = (
    "take",
    "camera",
    "name",
    "mark",
    "frame",
    "method",
    "changed_pixels",
    "peak_rgb",
    "changed_alpha",
    "reference_sha256",
    "picture_sha256",
)


def flight_frames(command, frames, stride, continuous, *, progress=None):
    """Steer from launch. Stream the requested pictures in flight order."""
    wanted = set(frames)
    if continuous:
        numbers = range(max(wanted) + 1)
        options = ["--fps", str(FPS), "--frames", str(len(numbers))]
    else:
        numbers = sorted(wanted | {0})
        times = ",".join(str(i / FPS) if i else "0" for i in numbers)
        options = ["--sample-at", times]

    picture = bytearray(stride)
    with recording([*command, *options]) as flight:
        for index, i in enumerate(numbers, 1):
            if flight.readinto(picture) != stride:
                raise ValueError(f"Incomplete flight at frame {i}")
            if progress and (index % 1800 == 0 or index == len(numbers)):
                progress(index, len(numbers))
            if i in wanted:
                yield i, bytes(picture)
        if flight.read(1):
            raise ValueError("Long flight")


def reference(command, frames, stride, continuous):
    return dict(flight_frames(command, frames, stride, continuous))


def compare(player, pack, folder, take, camera, *, continuous):
    moment, stops = TAKES[take]
    fixed = camera == "shore"
    scene = replace(EVENING, custom_time=moment, fixed=fixed)
    expected = [
        (name, timecode(frame))
        for frame, name in stops
        if not (fixed and name == "last")
    ]

    def render(*args, timeout=600):
        return subprocess.check_output([player, "--pack", pack, *args], timeout=timeout)

    query = scene.spectacle_query()
    guide = scene.spectacle_times(render(*query, timeout=30))
    marks = guide if take == "evening" else guide[:1]
    if marks != expected:
        raise ValueError(f"Unexpected times for {take} from {camera}")

    # The 30 fps numbering refers to world time on the original flight.
    frames = [round(capture_time(mark) * FPS) for _, mark in marks]
    size = f"{SIZE[0]}x{SIZE[1]}"
    stride = SIZE[0] * SIZE[1] * 4
    flight = reference(
        [player, "--pack", pack, "record", *scene.arguments(), "--size", size],
        frames,
        stride,
        continuous,
    )

    for frame, (name, mark) in zip(frames, marks, strict=True):
        start = capture_time(mark)
        original = flight[frame]
        stem = f"{take}-{camera}-{name}"
        path = folder / f"{stem}.json"
        png = folder / f"{stem}.png"
        marked = replace(scene, mark=mark)
        path.write_bytes(render(*marked.opening(), timeout=30))
        replay = ["--replay", path]
        checked = render("scene", *replay, timeout=30)
        if checked != path.read_bytes() or Scene.from_opening(checked) != marked:
            raise ValueError("Scene did not survive replay")
        report = render("scene", *replay, "--spectacle-times", timeout=30)
        if scene.spectacle_times(report) != guide:
            raise ValueError("Saving a mark changed the guide")

        # Use the actual Studio still arguments and an independent raw replay
        # from the saved scene. Keep the recorder's first picture before H.264.
        result = subprocess.run(
            [player, "--pack", pack, *scene.still(png, start, size=size)],
            capture_output=True,
            timeout=600,
            check=True,
        )
        if result.stdout or not png.is_file():
            raise ValueError("Expected one Studio still")
        still = subprocess.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-i",
                png,
                "-pix_fmt",
                "rgba",
                "-f",
                "rawvideo",
                "-",
            ],
            timeout=30,
        )
        clip = render(
            "record",
            *replay,
            "--at-mark",
            "--fps",
            str(FPS),
            "--frames",
            "1",
            "--size",
            size,
        )
        for method, pixels in (("still", still), ("replay", clip)):
            if len(pixels) != stride:
                raise ValueError("Wrong picture size")
            yield (
                take,
                camera,
                name,
                mark,
                frame,
                method,
                *differences(original, pixels),
                hashlib.sha256(original).hexdigest(),
                hashlib.sha256(pixels).hexdigest(),
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--take", choices=TAKES)
    parser.add_argument("--camera", choices=CAMERAS)
    parser.add_argument(
        "--continuous",
        action="store_true",
        help="draw every frame from launch at 30 fps through the last chosen picture",
    )
    parser.add_argument(
        "--keep", type=Path, help="New folder for marked scenes and PNGs"
    )
    args = parser.parse_args()
    if args.keep:
        args.keep.mkdir(mode=0o700)
    report = csv.writer(sys.stdout, lineterminator="\n")
    report.writerow(COLUMNS)
    mismatch = False
    with tempfile.TemporaryDirectory() as tmp:
        for take in [args.take] if args.take else TAKES:
            for camera in [args.camera] if args.camera else CAMERAS:
                for row in compare(
                    args.player.resolve(),
                    args.pack.resolve(),
                    args.keep or Path(tmp),
                    take,
                    camera,
                    continuous=args.continuous,
                ):
                    report.writerow(row)
                    sys.stdout.flush()
                    mismatch |= row[-1] != row[-2]
    return int(mismatch)


if __name__ == "__main__":
    raise SystemExit(main())
