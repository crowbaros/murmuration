"""Follow an authored bank through the opening in The Passage in the OpenGL study."""

import argparse
import csv
from pathlib import Path

import numpy as np
from crossing_check import Courses
from scope import Scope


def edge(course, seed, fixed):
    """Measure the same ten strips as the crossing check. Also retain the centre."""
    axis = np.arange(10) - 4.5
    positions = []
    samples = []
    for tick in range(-12, 21):
        group = dict(course.sample("passage", seed, tick / 8, fixed))[0]
        assert np.isfinite(group).all()
        positions.append(group[:, 2].astype(float))
        visible = np.all((group[:, 3:] > 0) & (group[:, 3:] < 1), axis=1)
        x, y = group[visible, 3] * 1920, (1 - group[visible, 4]) * 1080
        strips = [y[(x >= i * 160) & (x < (i + 1) * 160)] for i in range(1, 11)]
        assert min(map(len, strips)) > 250
        inner, bottom = np.array([np.quantile(v, (0.95, 0.99)) for v in strips]).T
        slope = (axis @ bottom) / (axis @ axis)
        centre = np.hypot((x - 960) / 1080, (y - 540) / 1080)
        samples.append(
            [
                seed,
                "Shore" if fixed else "Moving",
                tick,
                len(group),
                len(x),
                np.count_nonzero(visible & (group[:, 2] < 12)),
                group[:, 2].min(),
                np.count_nonzero(centre < 0.1),
                np.std(bottom - slope * axis),
                np.median(bottom - inner),
                *inner,
                *bottom,
            ]
        )
    accel = np.abs(np.diff(positions, n=2, axis=0)).max(axis=1) * 64
    for index, row in enumerate(samples):
        yield [*row, "" if index in (0, 32) else accel[index - 1]]


def kinematics(course, seed):
    """Body speed and total acceleration of the far birds below 24 m."""
    for half in range(-40, 44):
        values = []
        for delta in (-0.086, 0, 0.086):
            group = dict(course.sample("passage", seed, half / 2 + delta, False))[0]
            values.append(group[:, :3].astype(float))
        low = values[1][:, 2] < 24
        if not low.any():
            continue
        a, b, c = [p[low] for p in values]
        speed = np.linalg.norm((c - a) / 0.172, axis=1)
        accel = np.linalg.norm((a + c - 2 * b) / 0.086**2, axis=1)
        yield [
            seed,
            half,
            low.sum(),
            b[:, 2].min(),
            speed.max(),
            np.quantile(speed, 0.95),
            accel.max(),
            np.quantile(accel, 0.95),
        ]


def write(path, fields, groups):
    with path.open("x") as stream:
        rows = csv.writer(stream, lineterminator="\n")
        rows.writerow(fields)
        for group in groups:
            for record in group:
                assert len(record) == len(fields)
                rows.writerow(
                    [
                        round(float(n), 6) if isinstance(n, (float, np.floating)) else n
                        for n in record
                    ]
                )
            stream.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    folder.mkdir()
    camera = Scope(320, 180)
    camera.size = (1920, 1080)
    try:
        course = Courses(camera)
        write(
            folder / "edge.csv",
            [
                *[
                    "seed",
                    "camera",
                    "tick",
                    "all",
                    "visible",
                    "low",
                    "floor",
                    "centre",
                    "contour",
                    "tail",
                ],
                *(f"p{p}_{i}" for p in (95, 99) for i in range(1, 11)),
                "vertical",
            ],
            (
                edge(course, seed, fixed)
                for seed in (9801, 12)
                for fixed in (False, True)
            ),
        )
        print("Recorded both contours and the opening", flush=True)
        write(
            folder / "motion.csv",
            [
                "seed",
                "half",
                "low",
                "floor",
                "speed",
                "p95",
                "acceleration",
                "p95_acceleration",
            ],
            (kinematics(course, seed) for seed in (9801, 12, 69, 82, 187, 243, 2234)),
        )
        print("Tracked seven flights through the bottom of the turn", flush=True)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
