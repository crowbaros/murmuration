"""Measure the same ripples with the moving camera and from shore."""

import argparse
import subprocess

import numpy as np

SIZE = (816, 459)
FPS = 120
FRAMES = FPS // 2 + 1
# Opening, start in the flight and an optional directed visit.
FLIGHTS = (
    ("Inlet", 383600, 67, None),
    ("Sunset", 1150, 0, None),
    ("Moon", 7632, 35, None),
    ("Cove", 28940, 23, "cove"),
    ("Bank", 383600, 53, "crosswind"),
)


def crops(name, locked):
    # Stay below the bank and between the foreground rocks. Hold the
    # same screen rectangle for the whole half second.
    if name == "Cove" and not locked:
        yield name, 330, 363, 404, 6
    elif name == "Bank":
        if locked:
            yield name, 300, 326, 418, 9
        else:
            yield name, 284, 418, 459, 9
    else:
        yield name, 245, 413, 459, 9
        if name == "Moon":
            yield "Moonlight", 441, 413, 459, 9


def water(pictures, x, top, bottom, columns):
    # A short horizontal reflection can tear even when whole-frame luma
    # barely changes. Average along a crest, keeping every row separate.
    pitch = 24
    crop = pictures[:, top:bottom, x : x + columns * pitch, :3]
    luma = crop.astype("f") @ np.array([0.2126, 0.7152, 0.0722], "f")
    crests = luma.reshape(FRAMES, bottom - top, columns, pitch).mean(axis=-1)

    def error(step):
        # Difference between an actual intermediate pose and the
        # midpoint of the two surrounding images. Try every phase.
        endpoints = crests[: -2 * step] + crests[2 * step :]
        return np.abs(crests[step:-step] - endpoints * 0.5).mean()

    return np.array(
        [
            luma.mean(),
            np.abs(np.diff(luma, axis=1)).mean(),
            np.abs(np.diff(luma, axis=2)).mean(),
            np.abs(luma[-1] - luma[0]).mean(),
            error(1),
            error(2),
        ]
    )


def check(record):
    print("Water luma, detail across/along crests, change, 60/30 fps error", flush=True)
    for name, moment, start, cue in FLIGHTS:
        for locked in (False, True):
            pictures = record(moment, start, cue, locked)
            for region, *area in crops(name, locked):
                sample = water(pictures, *area)
                label = f"{region} {'shore' if locked else 'moving'}"
                print(label, *np.round(sample, 3), flush=True)
                mean, across, along, change, at60, at30 = sample
                # Lower bounds keep freezing the surface, flattening the
                # highlights or simply blurring the frame from passing.
                if region in ("Moon", "Moonlight"):
                    assert 16 < mean < 50 and across > 1.1 and along > 0.4, label
                    assert change > 1.3, label
                elif region == "Bank" and not locked:
                    # The fast turn has very shallow depth of field.
                    assert 85 < mean < 155 and across > 0.7 and along > 0.33, label
                    assert change > 8, label
                else:
                    assert 50 < mean < 160 and across > 5 and along > 1.2, label
                    assert change > 2.8, label
                if locked:
                    assert at60 < 0.12 and at30 < 0.17, label
                elif region == "Cove":
                    assert at60 < 0.8 and at30 < 1.8, label
                elif region in ("Inlet", "Bank"):
                    assert at60 < 0.45 and at30 < 1.2, label
                else:
                    assert at60 < 0.22 and at30 < 0.45, label


def reference(camera):
    assert camera.size == SIZE

    def record(moment, start, cue, locked):
        frames = []
        for j in range(FRAMES):
            shot = camera.fetch(
                start + j / FPS, moment, cue, natural=cue is None, locked=locked
            )
            camera.paint(shot, "quiet")
            frames.append(camera.read()[:, :, ::-1])
        return np.stack(frames)

    check(record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary")
    parser.add_argument("pack")
    args = parser.parse_args()

    def record(moment, start, cue, locked):
        w, h = SIZE
        command = [
            args.binary,
            "record",
            "--pack",
            args.pack,
            "--weather",
            "changing",
            "--flock",
            "0",
            "--seed",
            "9801",
            "--size",
            f"{w}x{h}",
            "--fps",
            str(FPS),
            "--frames",
            str(FRAMES),
            "--moment",
            str(moment),
            "--at",
            str(start),
        ]
        command += ["--cue", cue] if cue else ["--natural"]
        if locked:
            command.append("--locked")
        data = subprocess.check_output(command, timeout=90)
        return np.frombuffer(data, "u1").reshape(FRAMES, h, w, 4)

    check(record)


if __name__ == "__main__":
    main()
