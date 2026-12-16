import math
from typing import NamedTuple

from choreography import FPS, SECONDS, framing, membrane

TICKS = 24000
END = SECONDS * TICKS
TRANSFORM = ("X", "Y", "Z", "Roll", "Pitch", "Yaw")
LENS = ("CurrentFocalLength", "FocusSettings.ManualFocusDistance", "CurrentAperture")
SHOTS = {"moving": "Approach", "fixed": "Shore", "detail": "Close"}


class Key(NamedTuple):
    tick: int
    value: float
    tangent: float | None = None


def between(a, b, tick):
    span = b.tick - a.tick
    u = (tick - a.tick) / span
    if a.tangent is None:
        return a.value + (b.value - a.value) * u
    p = a.value + (b.value - a.value) * u * u * (3 - 2 * u)
    return p + span * u * (1 - u) * ((1 - u) * a.tangent - u * b.tangent)


def simplify(samples, tolerance):
    def keep(start, end):
        if end <= start + 1:
            return
        a, b = samples[start], samples[end]
        error, split = max(
            (abs(samples[i].value - between(a, b, samples[i].tick)), i)
            for i in range(start + 1, end)
        )
        if error > tolerance:
            keep(start, split)
            keys.append(samples[split])
            keep(split, end)

    keys = [samples[0]]
    keep(0, len(samples) - 1)
    return [*keys, samples[-1]]


def camera(tick, track):
    view = framing(tick / TICKS, track)
    dx, dy, dz = (q - p for p, q in zip(view.eye, view.target, strict=True))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    yaw = math.degrees(math.atan2(dy, dx))
    return (*view.eye, 0.0, pitch, yaw, view.focal, view.focus, view.aperture)


def curves(track):
    channels = {name: [] for name in (*TRANSFORM, *LENS, "Blink", "Elapsed")}
    for tick in range(0, END + 1, TICKS // (2 * FPS)):
        values = camera(tick, track)
        left = camera(max(0, tick - 1), track)
        right = camera(min(END, tick + 1), track)
        for i, name in enumerate((*TRANSFORM, *LENS)):
            tangent = (right[i] - left[i]) / 2
            channels[name].append(Key(tick, values[i], tangent))
        t = tick / TICKS
        channels["Blink"].append(Key(tick, membrane(t)))
        channels["Elapsed"].append(Key(tick, t))
    limits = {"Pitch": 0.0001, "Yaw": 0.0001, "Blink": 1e-9, "Elapsed": 1e-9}
    return {
        name: simplify(data, limits.get(name, 0.001)) for name, data in channels.items()
    }
