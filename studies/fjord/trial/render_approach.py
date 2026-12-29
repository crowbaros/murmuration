"""Follow The Last Bird from a Studio time mark and from the opening."""

import argparse
import csv
import hashlib
import subprocess
import sys
import tempfile
from dataclasses import replace
from itertools import islice
from pathlib import Path

from check_guide import EVENING, TAKES, Scene, capture_time, flight_frames
from long_visit import FPS, SIZE, probe_file, verify_timeline
from render_selections import pins
from replay_pixels import changed_pixels, differences, recording

SECONDS = 30
COUNT = SECONDS * FPS
STRIDE = SIZE[0] * SIZE[1] * 4
SMALL = (960, 540)


def encode(frames, folder, camera):
    size = f"{SIZE[0]}x{SIZE[1]}"
    convert = (
        "in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
        "setsar=1,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    )
    # fmt: off
    args = [
        "ffmpeg", "-v", "error", "-xerror", "-nostdin", "-n",
        "-f", "rawvideo", "-pixel_format", "rgba", "-video_size", size,
        "-framerate", str(FPS), "-i", "pipe:0", "-filter_threads", "2",
    ]
    films = (folder / "original.mp4", folder / f"{camera}.mp4")
    for movie, scale, quality in zip(
        films, ["", "960:540:flags=lanczos:"], ["16", "21"], strict=True
    ):
        args += [
            "-map", "0:v:0", "-map_metadata", "-1", "-an",
            "-vf", f"scale={scale}{convert}", "-c:v", "libx264",
            "-threads", "4", "-crf", quality, "-movflags", "+faststart", movie,
        ]
    # fmt: on
    frames.seek(0)
    subprocess.run(args, stdin=frames, timeout=600, check=True)
    for movie, shape in zip(films, [SIZE, SMALL], strict=True):
        verify_timeline(probe_file(movie), SECONDS, [], shape)


def samples(original, picture):
    """Limit the trace even for a completely different shot. Count the full frame separately."""
    for index, left, right in islice(changed_pixels(original, picture), 64):
        y, x = divmod(index, SIZE[0])
        for channel, a, b in zip("RGBA", left, right, strict=True):
            if a != b:
                yield x, y, channel, a, b


def compare(folder, camera, saved, flight, marks, first, *, continuous):
    """Compare the 30-second excerpt before encoding. Also log every guide stop."""
    wanted = set(range(first, first + COUNT)) | set(marks)

    def progress(index, total):
        print(f"{index}/{total}", file=sys.stderr, flush=True)

    pictures = flight_frames(flight, wanted, STRIDE, continuous, progress=progress)
    table = folder / "frames.csv"
    stills = folder / "stops"
    stills.mkdir()
    mismatch = 0
    saved.seek(0)
    with (
        table.open("x") as handle,
        (folder / "guide.csv").open("x") as log,
        (folder / "pixels.csv").open("x") as trace,
    ):
        pixels = csv.writer(trace, lineterminator="\n")
        pixels.writerow(
            ["camera", "frame", "flight_frame", "x", "y", "channel", "flight", "marked"]
        )
        stops = csv.writer(log, lineterminator="\n")
        stops.writerow(["camera", "name", "mark", "frame", "reference_sha256"])
        output = csv.writer(handle, lineterminator="\n")
        output.writerow(
            [
                "camera",
                "frame",
                "flight_frame",
                "changed_pixels",
                "peak_rgb",
                "changed_alpha",
                "flight_sha256",
                "marked_sha256",
            ]
        )
        for number, original in pictures:
            digest = hashlib.sha256(original).hexdigest()
            if number in marks:
                # Stops outside the clip also need pixels for a later comparison.
                (stills / f"{number}.rgba").write_bytes(original)
                stops.writerow([camera, *marks[number], number, digest])
                log.flush()
            i = number - first
            if not 0 <= i < COUNT:
                continue
            picture = saved.read(STRIDE)
            if len(picture) != STRIDE:
                raise ValueError("Incomplete comparison")
            delta = (0, 0, 0)
            if original != picture:
                delta = differences(original, picture)
                for sample in samples(original, picture):
                    pixels.writerow([camera, i, number, *sample])
                # Retain the first differing pair for a full-resolution inspection.
                if not mismatch:
                    (folder / f"flight-{i}.rgba").write_bytes(original)
                    (folder / f"marked-{i}.rgba").write_bytes(picture)
                mismatch += 1
            output.writerow(
                [
                    camera,
                    i,
                    first + i,
                    *delta,
                    digest,
                    hashlib.sha256(picture).hexdigest(),
                ]
            )
        if saved.read(1):
            raise ValueError("Uncompared frames")
    return mismatch


def cut(native, folder, camera, *, continuous):
    def query(*args):
        return subprocess.check_output([*native, *args], timeout=30)

    guide = EVENING.spectacle_times(query(*EVENING.spectacle_query()))
    [(name, mark)] = [pair for pair in guide if pair[0] == "last"]
    if mark != "13:36:10":
        raise ValueError("Unexpected time for The Last Bird")
    start = EVENING.approach_time(mark, 6)
    first = round(capture_time(start) * FPS)
    take = replace(EVENING, fixed=camera == "Shore")
    shown = take.spectacle_times(query(*take.spectacle_query()))
    marks = {round(capture_time(t) * FPS): (key, t) for key, t in shown}
    expected = [
        (number, key)
        for number, key in TAKES["evening"][1]
        if not (take.fixed and key == name)
    ]
    if [(n, key) for n, (key, _) in marks.items()] != expected or first != 24310:
        raise ValueError("Unexpected guide or approach")

    folder.mkdir(mode=0o700)
    opening = folder / f"{camera}.json"
    scene = replace(take, mark=start)
    opening.write_bytes(query(*scene.opening()))
    replay = ["--replay", opening]
    original = opening.read_bytes()
    if query("scene", *replay) != original or Scene.from_opening(original) != scene:
        raise ValueError("The chosen time did not survive replay")
    size = f"{SIZE[0]}x{SIZE[1]}"
    record = [*native, "record", "--size", size]
    marked = [*record, *replay, "--at-mark", "--fps", str(FPS), "--frames", str(COUNT)]
    flight = [*record, *take.arguments()]

    with tempfile.TemporaryFile(dir=folder) as saved:
        with recording(marked) as frames:
            for _ in range(COUNT):
                data = frames.read(STRIDE)
                if len(data) != STRIDE:
                    raise ValueError("The marked recording ended early")
                saved.write(data)
            if frames.read(1):
                raise ValueError("Long marked recording")
        mismatch = compare(
            folder, camera, saved, flight, marks, first, continuous=continuous
        )
        encode(saved, folder, camera)
    # Bind the full film to its camera before anyone moves the two recordings.
    (folder / "SHA256SUMS").write_text(pins(folder, (opening, folder / "original.mp4")))
    print(f"{camera} at {start} · {mismatch} of {COUNT} frames differed")
    return int(bool(mismatch))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("camera", choices=("Moving", "Shore"))
    parser.add_argument(
        "--continuous",
        action="store_true",
        help="draw from launch through the last stop",
    )
    args = parser.parse_args()
    native = [args.player.resolve(), "--pack", args.pack.resolve()]
    raise SystemExit(
        cut(native, args.folder.resolve(), args.camera, continuous=args.continuous)
    )
