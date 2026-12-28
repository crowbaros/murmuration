"""Revisit the cloud and the low banks with one baked Fjord source tree."""

import argparse
import csv
import lzma
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

SECONDS = (21, 34, 42, 57, 72, 83, 97, 109, 150, 215, 240, 263, 279, 293, 307)
CROSSINGS = (
    (383600, 44, 8053),
    (7632, 50, 7102),
    (383600, 312, 7663),
    (10776, 12, 19732),
    (37992, 12, 18916),
    (30048, 12, 21564),
    (84584, 12, 22977),
    (95, 516, 12675),
)

# A separate integration grid for the comparison. Use the same 576
# midpoints in both editions. Keep the density, sun, terrain, wind and
# final colour calculation from the source tree under test.
DENSE = """
    float span = min(6810., 419. / max(.02, abs(vertical)));
    float remaining = 1.;
    vec3 colour = vec3(0.);
    float centre = 0.;
    const int layers = 576;
    for (int i = 0; i < layers; i++) {
        float inv = 1. / float(layers);
        float q = float(i) * inv;
        float begin = near + q * (.067 + .933 * q) * span;
        if (begin >= far) break;
        float stepSize = min(far - begin, (.067 + .933 * (2. * q + inv)) * span * inv);
        float y = begin + stepSize * .5;
"""


def dense(camera, shader):
    source = shader("stratus.frag")
    start = "    float lengthRay = length(ray);"
    end = "        vec3 world = start + ray * y;"
    assert source.count(start) == source.count(end) == 1
    body = source[: source.index(start)] + start + DENSE + source[source.index(end) :]
    program = camera.ctx.program(
        vertex_shader=shader("screen.vert"), fragment_shader=body
    )
    program["uRelief"] = 8
    program["uPeaks"] = 13
    return program, camera.ctx.vertex_array(program, [])


def compare(camera, shader):
    original = camera.stratus, camera.draw_stratus
    fine = dense(camera, shader)

    def draw(program, shot):
        camera.stratus, camera.draw_stratus = program
        camera.paint(shot, "quiet")
        return camera.read().astype("f") @ np.float32([0.0722, 0.7152, 0.2126])

    def difference(shot):
        return draw(original, shot) - draw(fine, shot)

    return difference


def clouds(camera, shader, writer):
    difference = compare(camera, shader)
    writer.writerow(
        (
            "second",
            "camera",
            "visible",
            "interior",
            "all_rms",
            "inside_rms",
            "edge_rms",
            "grain_rms",
            "bands_rms",
        )
    )
    for second in SECONDS:
        for locked in (False, True):
            shot = camera.fetch(second, 990, "divide", 9801, locked=locked)
            error = difference(shot)
            alpha = np.frombuffer(camera.shelf.read(), "u1").reshape(1080, 1920, 4)[
                ::-1, :, 3
            ]
            # Leave the silhouettes out of the grain and ripple measurements,
            # but include the soft fringes for the whole-cloud comparison.
            inside = cv.erode(np.uint8(alpha > 160), np.ones((9, 9), "u1")) > 0
            visible = cv.dilate(np.uint8(alpha > 1), np.ones((11, 11), "u1")) > 0
            edges = visible & ~inside
            assert visible.any() and not (inside & ~visible).any()

            def blur(x, y, image=error):
                return cv.GaussianBlur(image, (0, 0), x, sigmaY=y)

            def rms(field, mask):
                if not mask.any():
                    return ""
                return f"{np.sqrt(np.mean(np.square(field[mask]))):.4f}"

            grain = error - blur(1, 1)
            bands = blur(10, 0.83) - blur(10, 6)
            writer.writerow(
                (
                    second,
                    "Shore" if locked else "Moving",
                    visible.sum(),
                    inside.sum(),
                    rms(error, visible),
                    rms(error, inside),
                    rms(error, edges),
                    rms(grain, inside),
                    rms(bands, inside),
                )
            )


def motion(camera, shader, writer):
    difference = compare(camera, shader)
    writer.writerow(("view", "second_or_seed", "error", "change"))

    def sequence(name, poses):
        last = None
        for mark, shot in poses:
            error = difference(shot)
            alpha = np.frombuffer(camera.shelf.read(), "u1").reshape(540, 960, 4)[
                ::-1, :, 3
            ]
            visible = cv.dilate(np.uint8(alpha > 1), np.ones((7, 7), "u1")) > 0
            assert visible.any()

            def rms(field, mask=visible):
                return f"{np.sqrt(np.mean(np.square(field[mask]))):.4f}"

            change = "" if last is None or name == "seeds" else rms(error - last)
            writer.writerow((name, mark, rms(error), change))
            last = error

    for name, moment, seed, cue, start, length in (
        ("fringe", 990, 9801, "divide", 55, 4),
        ("rain", 91280, 11322, None, 15, 2),
        ("return", 165900, 9801, None, 140, 2),
    ):
        times = [start + i / 60 for i in range(length * 60 + 1)]
        sequence(
            name,
            [
                (t, camera.fetch(t, moment, cue, seed, natural=cue is None))
                for t in times
            ],
        )

    poses = []
    for seed in (1, 2, 4, 5, 13, 47, 83, 142, 571, 1137, 816, 77018, 1337, 365, 5712):
        flight = camera.fetch(0, 990, "divide", seed)
        t = 0.3 * flight["crossing"]["duration"]
        poses.append((seed, camera.fetch(t, 990, "divide", seed)))
    sequence("seeds", poses)


def rows(points):
    x, y = points[:, 3:].T
    seen = (x > 0) & (x < 1) & (y > 0) & (y < 1)
    line = ((1 - y[seen]) * 1080).astype(int)
    bins = np.bincount(line, minlength=1080)
    peak = np.max(bins[1:] + bins[:-1])
    low = np.count_nonzero(seen & (points[:, 2] < 24))
    return seen.sum(), peak, low


def crossings(test, writer):
    writer.writerow(
        (
            "moment",
            "second",
            "camera",
            "style",
            "birds",
            "in_view",
            "pair",
            "peak_pair",
            "fewest_low",
            "min_m",
            "speed_m_s",
            "accel_m_s2",
        )
    )
    for moment, at, count in CROSSINGS:
        for locked in (False, True):
            heights, counts = [], []
            for dt in np.arange(-8, 9) / 16:
                shot = test.camera.fetch(at + dt, moment, locked=locked, natural=True)
                (band,) = [
                    b
                    for b in shot["flocks"]
                    if b["uWind"][1] == 0 and b["number"] == count
                ]
                points = test.points(shot, band)
                assert np.isfinite(points).all()
                heights.append(points[:, 2])
                counts.append(rows(points))
            visible, peak, low = np.array(counts).T
            speed = np.abs(np.diff(heights, axis=0)).max() * 16
            bend = np.abs(np.diff(heights, n=2, axis=0)).max() * 16**2
            writer.writerow(
                (
                    moment,
                    at,
                    "Shore" if locked else "Moving",
                    band["uShape"][0],
                    count,
                    visible[8],
                    peak[8],
                    peak.max(),
                    low.min(),
                    f"{np.min(heights):.3f}",
                    f"{speed:.3f}",
                    f"{bend:.3f}",
                )
            )


def day(test, writer):
    writer.writerow(
        (
            "second",
            "band",
            "style",
            "birds",
            "in_view",
            "near",
            "below_6_2m",
            "pair",
            "min_m",
        )
    )
    for t in range(0, 86400, 4):
        shot = test.camera.fetch(0, t, locked=True, natural=True)
        if shot["common"]["uSilence"] > 0.8:
            continue
        for i, band in enumerate(shot["flocks"]):
            style = band["uShape"][0]
            if (
                band["uWind"][1]
                or style >= 6
                or band["number"] <= 500
                or band["uFlow"][3]
            ):
                continue
            points = test.points(shot, band)
            assert np.isfinite(points).all()
            x, y = points[:, 3:].T
            seen = (x > 0) & (x < 1) & (y > 0) & (y < 1)
            # Shore is locked. Count centres in a band around the horizon,
            # from 64 to 85 percent down the picture, before terrain occlusion.
            near = points[seen & (1 - y > 0.64) & (1 - y < 0.85)]
            if len(near):
                z = near[:, 2]
                writer.writerow(
                    (
                        t,
                        i,
                        style,
                        len(points),
                        seen.sum(),
                        len(near),
                        (z < 6.2).sum(),
                        rows(near)[1],
                        f"{z.min():.3f}",
                    )
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("river", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.river.resolve()))
    from crossing_check import Courses
    from scope import Scope, shader

    cv.setNumThreads(1)
    args.output.mkdir()
    camera = Scope(1920, 1080)
    try:
        with (args.output / "clouds.csv").open("x", newline="") as f:
            clouds(camera, shader, csv.writer(f, lineterminator="\n"))
        print("30 cloud comparisons", flush=True)
        test = Courses(camera)
        with (args.output / "crossings.csv").open("x", newline="") as f:
            crossings(test, csv.writer(f, lineterminator="\n"))
        print("16 crossings", flush=True)
        with lzma.open(args.output / "day.csv.xz", "xt", newline="") as f:
            day(test, csv.writer(f, lineterminator="\n"))
        print("21,600 poses", flush=True)
    finally:
        camera.close()

    camera = Scope(960, 540)
    try:
        with (args.output / "motion.csv").open("x", newline="") as f:
            motion(camera, shader, csv.writer(f, lineterminator="\n"))
        print("483 cloud poses and 15 seeds", flush=True)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
