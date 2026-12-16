import math
from typing import NamedTuple

FPS = 60
SECONDS = 12
CAMERAS = ("fixed", "moving", "detail")
MARKS = {99: "Listen", 190: "Blink", 339: "Turn", 559: "Shift", 700: "Release"}


def ease(t, a, b):
    x = min(max((t - a) / (b - a), 0), 1)
    return x * x * x * (10 + x * (-15 + 6 * x))


BLINKS = (3.165, 8.59)


def membrane(t):
    return sum(ease(t, c - 0.068, c) - ease(t, c + 0.012, c + 0.102) for c in BLINKS)


class Frame(NamedTuple):
    eye: tuple[float, float, float]
    target: tuple[float, float, float]
    focal: float
    focus: float
    aperture: float


def framing(t, track):
    if track not in CAMERAS or not 0 <= t <= SECONDS:
        raise ValueError((t, track))
    if track == "detail":
        return Frame((23.4, 103, 24.3), (9.7, 0, 30), 98.0, 99.7, 16.0)
    f = ease(t, 0.27, 10.48) if track == "moving" else 0
    return Frame(
        (12.51 + 11.24 * f, 221 - 92 * f, 2.16 + 18.67 * f),
        (-1.2 + 8.2 * f, 0, 16.71 + 10.9 * f),
        66 + 18 * f,
        218.5 - 94 * f,
        13.0,
    )


def samples(track, at, rate, count, steps):
    if (
        count < 1
        or steps < 1
        or not math.isfinite(rate)
        or rate <= 0
        or not 0 <= at <= SECONDS
        or at + (count - 1) / rate > SECONDS
    ):
        raise ValueError("Invalid camera interval")
    for i in range(1 + (count - 1) * steps):
        t = at + i / (rate * steps)
        view = framing(t, track)
        yield (
            t,
            *view.eye,
            *view.target,
            view.focal,
            view.focus,
            view.aperture,
            membrane(t),
        )


def shot(path, track, at, rate, count, steps):
    rows = samples(track, at, rate, count, steps)
    content = "".join(" ".join(f"{v:.10f}" for v in row) + "\n" for row in rows)
    with path.open("x", encoding="ascii") as target:
        target.write(content)
