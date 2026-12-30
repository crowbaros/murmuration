"""Watch for grain and horizontal bands in clouds and their shadows."""

import argparse
import subprocess

import cv2 as cv
import numpy as np

SIZE = (960, 540)
FPS = 60
FRAMES = 16


def measure(clip):
    luma = clip.astype("f") @ np.float32([0.2126, 0.7152, 0.0722])

    def smooth(x, y):
        return np.stack([cv.GaussianBlur(a, (0, 0), x, sigmaY=y) for a in luma])

    def rms(values):
        return float(np.sqrt(np.mean(values * values)))

    # Isolate strokes that are long in x and only a few rows tall.
    # A different sampling pattern can hide the strokes in a field
    # of dots, so check the finer detail independently.
    bands = smooth(8, 0.4) - smooth(8, 1.4)
    grain = luma - smooth(0.88, 0.88)
    shapes = smooth(4, 4)
    drift = np.abs(shapes[-1] - shapes[0]).mean()
    return shapes.std(), drift, rms(grain), rms(bands), rms(np.diff(bands, axis=0))


def check(record):
    print("Cloud contrast, drift, grain, bands and band motion", flush=True)
    # Patches of uninterrupted cloud below the rock. The last is the
    # narrow, more distant strip seen looking back across the ridge.
    for second, fixed, x, y, w, h in [
        (97, False, 240, 384, 426, 57),
        (97, True, 120, 483, 408, 51),
        (109, False, 240, 448, 432, 63),
        (150, False, 680, 448, 88, 57),
    ]:
        picture = record(second, fixed)
        values = measure(picture[:, y : y + h, x : x + w, :3])
        label = f"{second} {'shore' if fixed else 'moving'}"
        print(label, *np.round(values, 3), flush=True)
        contrast, drift, grain, bands, change = values
        assert contrast > 14 and drift > (0.08 if fixed else 0.6), label
        if second == 150:
            assert 0.7 < grain < 1.3 and 0.7 < bands < 1.35, label
        else:
            assert 0.27 < grain < 0.65 and 0.25 < bands < 0.59, label
        assert change < (0.03 if fixed else 0.09), label

    # During the descent, a flat cloud edge used to cross both banks
    # just above the water. Check the final picture as well as the cloud
    # mask, including the camera movement and light on the foreground.
    shore = record(313, False)[:, 356:420, :, :3].astype("f")
    luma = shore @ np.float32([0.2126, 0.7152, 0.0722])
    change = luma[:, :-5] - luma[:, 5:]
    edge = np.abs(change.mean(axis=2)).max()
    span = (change > 4).mean(axis=2).max()
    print("313 moving, shore edge and width", np.round([edge, span], 3), flush=True)
    assert edge < 6.5 and span < 0.62


def reference(camera):
    assert camera.size == SIZE

    def record(second, fixed):
        pictures = []
        for frame in range(FRAMES):
            shot = camera.fetch(second + frame / FPS, 990, "divide", 9801, locked=fixed)
            camera.paint(shot)
            pictures.append(camera.read()[:, :, ::-1])
        return np.stack(pictures)

    check(record)


def grazing_shadows(binary, pack):
    # Exercise the native weather volume and its sampler at the original
    # 1080p scale. At a low sun, a single fold could stripe the whole cliff.
    x = np.arange(-320, 320)
    for view, times, slope in [
        ("shore", (23, 26, 29), -0.05),
        ("moving", (180, 185, 190), -0.03),
    ]:
        command = [
            binary,
            "record",
            "--pack",
            pack,
            "--size",
            "1920x1080",
            "--sky",
            "fjord",
            "--season",
            "spring",
            "--moment",
            "9835190",
            "--weather",
            "clearing",
            "--natural",
            "--seed",
            "9801",
            "--flock",
            "0",
            "--sample-at",
            ",".join(map(str, (0, *times))),
        ]
        if view == "shore":
            command.append("--locked")
        raw = subprocess.check_output(command, timeout=90)
        frames = np.frombuffer(raw, "u1").reshape(1 + len(times), 1080, 1920, 4)
        # Follow the shadow across the spray. Compare with two parallel
        # lines six pixels away. Keep contrast along the wall as well.
        y = 720 + np.arange(-40, 41)[:, None] + np.rint(slope * x).astype(int)
        for second, frame in zip(times, frames[1:], strict=True):
            area = cv.cvtColor(frame[y, 1530 + x], cv.COLOR_RGBA2GRAY)
            line = area.mean(axis=1)
            band = np.abs(line[6:-6] - (line[:-12] + line[12:]) * 0.5).max()
            contrast = area.std()
            print(
                second, view, "shadow band and contrast", np.round([band, contrast], 3)
            )
            assert band < 2.5 and contrast > 4, (second, view)


def mountain_fade(binary, pack):
    # Include an arrival as well as a departure. Average small patches to
    # avoid counting a moving wing as a change to the entire cloud layer.
    for start in (1111.7, 5976.4, 28518.85, 30960.45):
        frames = 34
        data = subprocess.check_output(
            [
                binary,
                "record",
                "--pack",
                pack,
                "--moment",
                str(start),
                "--size",
                "1280x720",
                "--fps",
                "60",
                "--frames",
                str(frames),
                "--flock",
                "0",
            ],
            timeout=90,
        )
        rgba = np.frombuffer(data, "u1").reshape(frames, 18, 40, 32, 40, 4)
        patches = rgba[..., :3].mean(axis=(2, 4), dtype=np.float32)
        steps = np.diff(patches, axis=0)
        # Remove steady camera motion using the adjacent two steps.
        change = np.abs(steps[1:-1] - (steps[:-2] + steps[2:]) / 2)
        area = (change.max(axis=3) >= 2).mean(axis=(1, 2)).max()
        print(
            start,
            "largest jump and affected fraction",
            round(float(change.max()), 3),
            area,
        )
        assert area < 0.01, (start, area)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary")
    parser.add_argument("pack")
    args = parser.parse_args()

    def record(second, fixed):
        w, h = SIZE
        command = [
            args.binary,
            "record",
            "--pack",
            args.pack,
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
            f"{w}x{h}",
            "--fps",
            str(FPS),
            "--frames",
            str(FRAMES),
            "--at",
            str(second),
        ]
        if fixed:
            command.append("--locked")
        data = subprocess.check_output(command, timeout=90)
        return np.frombuffer(data, "u1").reshape(FRAMES, h, w, 4)

    check(record)
    grazing_shadows(args.binary, args.pack)
    mountain_fade(args.binary, args.pack)


if __name__ == "__main__":
    main()
