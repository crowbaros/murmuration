from pathlib import Path

import numpy as np
import OpenEXR
from scipy.interpolate import BPoly, CubicSpline

folder = Path(__file__).resolve().parents[1] / "drafts"
count = 38170
rows = 408
width = 4096
blocks = 10


def shape(p):
    x, alt, y = np.moveaxis(p, -1, 0)
    z = 5.3 + (0.786 - 0.5) / 2.85 * y + 0.956 * alt - 1.54
    z = 4.25 + np.logaddexp(0.0, (z - 4.25) / 3.3) * 3.3
    return np.stack([x, y, z], axis=-1)


peel = [
    (
        32696,
        6.4,
        [
            (10.0, (-100, 534, 56), (5, -27, -2)),
            (15.0, (-51, 391, 46), (9, -29, -4)),
            (20.0, (-25, 239, 31), (2, -30, -3)),
            (24.0, (-25, 125, 16.3), (-1, -26, -1.9)),
            (26.0, (-20, 78, 13.4), (6, -20, -1.1)),
            (28.3, (0, 46.5, 12.22), (14, -5, 1.12)),
            (30.8, (39, 58, 15.2), (16, 10, 1.3)),
            (35.0, (102, 124, 26), (12, 20, 3)),
            (39.5, (158, 215, 39), (9, 20, 2.5)),
        ],
    ),
    (
        31914,
        5.3,
        [
            (9.0, (159, 612, 68), (-16, -26, 1.1)),
            (14.0, (111, 480, 58), (-8.6, -27, -3)),
            (19.0, (75, 339, 35), (-6, -28, -4.1)),
            (24.0, (41, 194, 22), (-4.5, -28, -2.7)),
            (27.0, (29, 110, 14.4), (-4.0, -26, -2.36)),
            (29.0, (20, 61, 9.16), (-7, -19, -2)),
            (30.8, (0, 36, 8.12), (-15, -5, 1.62)),
            (32.8, (-29, 45, 14), (-13, 11, 3.9)),
            (35.5, (-61, 87, 24), (-10, 18, 3.0)),
            (39.5, (-112, 155, 32), (-12, 15, 1.9)),
        ],
    ),
]


def fairing(points):
    times, positions, speeds = zip(*(k[:3] for k in points))
    accel = CubicSpline(times, speeds, bc_type="natural")(times, 1)
    for j, k in enumerate(points):
        if len(k) > 3:
            accel[j] = k[3]
    return BPoly.from_derivatives(
        times, [[p, v, a] for p, v, a in zip(positions, speeds, accel)]
    )


def detour(P, identity, split, path):
    k = round(split * 10 + 12)
    x = P[:, identity].copy()
    start = (split, x[k], (x[k + 1] - x[k - 1]) * 5.0)
    interpolator = fairing([start, *path])
    t = (np.arange(k, len(x)) - 12) * 0.1
    x[k:] = interpolator(t)
    return x


def atlas():
    original = np.memmap(
        folder / "wide-flight.bin", mode="r", dtype="<f", shape=(rows, count, 3)
    )
    p = np.zeros((blocks, rows, width, 3), np.float32)
    for j in range(rows):
        p[:, j, :, :] = np.pad(
            shape(original[j]), [(0, width * blocks - count), (0, 0)]
        ).reshape(blocks, width, 3)
    others = []
    for num, values in enumerate(peel):
        series = detour(shape(original[:, values[0] : values[0] + 1]), 0, *values[1:])
        others.append(series)
        j = count + num
        p[j // width, :, j % width, :] = series
        print(
            "Closer crow",
            values[0],
            "lowest altitude",
            series[:, 2].min(),
            "nearest reach",
            series[:, 1].min(),
        )
    np.savez(folder / "Turns.npz", points=np.asarray(others))
    a = p.reshape(blocks * rows, width, 3)
    header = {"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}
    OpenEXR.File(header, {"RGB": np.ascontiguousarray(a[::-1])}).write(
        str(folder / "Trajectories.exr")
    )
    print(
        "Minimum flight altitude in metres",
        np.min(
            p.reshape(blocks, rows, width, 3)
            .transpose(1, 0, 2, 3)
            .reshape(rows, -1, 3)[:, :count, 2]
        ),
    )
    for t in [0.0, 7.2, 12.0, 16.0, 18.8, 21.0, 27.5, 34.3, 38.4]:
        P = shape(original[round(12 + t * 10)])
        print(
            t,
            "centre",
            np.mean(P, axis=0).round(2),
            "range",
            np.ptp(P, axis=0).round(2),
            flush=True,
        )


if __name__ == "__main__":
    atlas()
