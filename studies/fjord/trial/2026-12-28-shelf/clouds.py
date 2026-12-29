"""Compare high cloud across detail levels using uncompressed Vulkan frames."""

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

import numpy as np

SIZES = [(1920, 1080), (1920, 1200), (2560, 1440), (3840, 2160)]
MARKS = (0, 20, 39, 57, 97, 109, 150, 304)
FRAMES = 60


def frames(
    player, pack, size, fixed, detail, motion, *, panels=None, start=97, length=FRAMES
):
    width, height = size
    args = [
        player,
        "record",
        "--pack",
        pack,
        "--cue",
        "divide",
        "--moment",
        "990",
        "--seed",
        "9801",
        "--weather",
        "changing",
        "--flock",
        "0",
        "--size",
        f"{width}x{height}",
        "--detail",
        detail,
    ]
    if fixed:
        args.append("--locked")
    if panels:
        args += ["--panels", panels]
    if motion:
        args += ["--at", str(start), "--fps", "60", "--frames", str(length)]
    else:
        args += ["--sample-at", ",".join(map(str, MARKS))]
    count = length if motion else len(MARKS)
    with subprocess.Popen(args, stdout=subprocess.PIPE) as process:
        try:
            for _ in range(count):
                rgb = process.stdout.read(width * height * 4)
                if len(rgb) != width * height * 4:
                    raise ValueError("Truncated frame")
                yield np.frombuffer(rgb, "u1").reshape(height, width, 4)
            if process.stdout.read(1) or process.wait(timeout=60):
                raise ValueError("Unexpected recording length or exit status")
        finally:
            if process.poll() is None:
                process.kill()


def luma(image):
    return image[..., :3].astype("f") @ np.float32([0.2126, 0.7152, 0.0722])


def rms(values):
    return float(np.sqrt(np.mean(values * values, dtype="d")))


def inspect(args, size, fixed, save):
    width, height = size
    info = {"width": width, "height": height, "camera": "shore" if fixed else "moving"}
    changed = size in ((1920, 1200), (3840, 2160))
    for detail in ("full", "medium", "low"):
        inputs = [
            frames(p, args.pack, size, fixed, detail, False)
            for p in (args.earlier, args.current)
        ]
        for second, before, after in zip(MARKS, *inputs, strict=True):
            same = np.array_equal(before, after)
            # From shore the camera is already above the cloud on frame zero.
            if not same and (
                not changed or detail != "low" or (second == 0 and not fixed)
            ):
                raise ValueError(f"Unexpected difference at {info} {detail} {second}")
            if same and changed and detail == "low" and second == 97:
                raise ValueError("The previous and revised cloud are identical")
            save(
                "pictures",
                {
                    **info,
                    "detail": detail,
                    "second": second,
                    "earlier_rgba": hashlib.sha256(before).hexdigest(),
                    "current_rgba": hashlib.sha256(after).hexdigest(),
                },
            )
    if not changed:
        return

    # A fixed crop of the deck beneath the ridge. Match the same area as
    # the 960 x 540 regression check at the start of the moving take.
    x, y, w, h = (120, 483, 408, 51) if fixed else (240, 384, 426, 57)
    rows = slice(round(y * height / 540), round((y + h) * height / 540))
    cols = slice(round(x * width / 960), round((x + w) * width / 960))
    clips = [
        frames(p, args.pack, size, fixed, d, True)
        for p, d in (
            (args.current, "full"),
            (args.earlier, "low"),
            (args.current, "low"),
        )
    ]
    previous = {}
    for i, images in enumerate(zip(*clips, strict=True)):
        ref, before, after = [luma(im[rows, cols]) for im in images]
        for build, crop in (("earlier", before), ("current", after)):
            diff = crop - ref
            change = rms(diff - previous[build]) if i else None
            previous[build] = diff
            save(
                "motion",
                {
                    **info,
                    "frame": i,
                    "build": build,
                    "error": round(rms(diff), 6),
                    "change": round(change, 6) if change is not None else "",
                    "contrast": round(float(crop.std(dtype="d")), 6),
                    "full_contrast": round(float(ref.std(dtype="d")), 6),
                },
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("earlier", "current", "pack", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    writers = {}
    with (
        (args.output / "pictures.csv").open("x") as pictures,
        (args.output / "motion.csv").open("x") as motion,
    ):

        def save(name, row):
            if name not in writers:
                stream = pictures if name == "pictures" else motion
                writers[name] = csv.DictWriter(
                    stream, fieldnames=list(row), lineterminator="\n"
                )
                writers[name].writeheader()
            writers[name].writerow(row)

        for size in SIZES:
            for fixed in (False, True):
                inspect(args, size, fixed, save)
                pictures.flush()
                motion.flush()
                print(*size, "shore" if fixed else "moving", "checked", flush=True)


if __name__ == "__main__":
    main()
