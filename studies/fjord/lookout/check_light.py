import importlib
import sys
from pathlib import Path

import numpy as np

import gaze
from choreography import CAMERAS, FPS, SECONDS, membrane


def sample(image, position):
    height, width = image.shape[:2]
    u, v, r = position
    y, x = np.ogrid[:height, :width]
    x = (x + 0.5 - u * width) / (r * width)
    y = (y + 0.5 - v * height) / (r * width)
    light = image @ gaze.LUMA
    pupil = light[x * x + y * y < 0.62**2]
    brow = light[(abs(x) < 2) & (y < -0.75) & (y > -1.87)]
    return gaze.eye(image, position), pupil.mean(), brow.mean(), pupil.max()


def exposure(rows):
    blink, eye, brow, peak = np.asarray(rows).T
    blinks = gaze.blinks(blink)
    clear = np.array([not membrane(i / FPS) for i in range(len(rows))])
    steps = abs(np.diff(eye))[clear[1:] & clear[:-1]]
    report = {
        "blinks": blinks,
        "eye_above_brow": float(np.median((eye - brow)[clear])),
        "reflection": float(np.median(peak[clear])),
        "peak": float(peak[clear].max()),
        "step": float(steps.max()),
    }
    if not (
        report["eye_above_brow"] > 5
        and report["reflection"] > 80
        and report["peak"] < 240
        and report["step"] < 10
    ):
        raise ValueError(f"Check the eye and brow in the open frames {report}")
    return report


def portrait(scope, track):
    width, height = scope.size
    rows = []
    cue = "profile" if track == "detail" else "lookout"
    for i in range(SECONDS * FPS):
        t = i / FPS
        scope.paint(scope.fetch(t, 387108, cue, locked=track == "fixed"))
        x, y, radius = gaze.project(t, track)
        side = int(np.ceil(5 * radius * width))
        left = round(x * width - side / 2)
        top = round(y * height - side / 2)
        rect = (left, height - top - side, side, side)
        raw = scope.resolved.read(rect, components=3, alignment=1)
        crop = np.frombuffer(raw, "u1").reshape(side, side, 3)[::-1]
        position = (x * width - left, y * height - top, radius * width)
        rows.append(sample(crop, np.array(position) / side))
    print(scope.size, track, exposure(rows), flush=True)


def contrast(clear, crow, side):
    start = side * clear.shape[1] // 2
    stop = start + clear.shape[1] // 2
    sky = clear[:, start:stop] @ gaze.LUMA
    bird = crow[:, start:stop] @ gaze.LUMA
    return float(np.maximum(sky - bird, 0).mean())


def silhouettes(scope):
    for panel in [None, [0, 0, 0.5, 1], [0.5, 0, 0.5, 1]]:
        side = int(bool(panel and panel[0]))
        for start, frames in [(267, (1026, 2018)), (25409, (923, 1934))]:
            for frame in frames:
                shot = scope.fetch(frame / FPS, start, portrait=panel)
                scope.paint(shot)
                crow = scope.read()[:, :, ::-1]
                shot["vigil"]["uDeparture"][3] = 1
                scope.paint(shot)
                clear = scope.read()[:, :, ::-1]
                difference = contrast(clear, crow, side)
                print(panel, start, frame, "sky covered", round(difference, 3))
                assert difference > 1, (panel, start, frame, difference)


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/river"))
    river = importlib.import_module("scope")
    for size in [(1920, 540), (1920, 800), (3840, 1600)]:
        scope = river.Scope(*size)
        try:
            if size == (1920, 540):
                silhouettes(scope)
            else:
                for track in CAMERAS:
                    portrait(scope, track)
        finally:
            scope.close()


if __name__ == "__main__":
    main()
