import numpy as np

from air_check import ASPECTS
from gathering_check import Tracks
from scope import DRAFTS, Scope

atlas = np.fromfile(DRAFTS / "school.bin", "<i2").reshape(-1, 20)
x, y, z, part = (atlas[:, 16:] / [120000, 120000, 120000, 32000]).T
eye = part > 0.54
brow = part < -0.2
mandibles = (part > 0.25) & (part < 0.53)
bill = (x > 0.171) & mandibles
crow = atlas[:, :4] / 28000
socket = (crow[:, 3] < 0.17) & (
    np.sum(((crow[:, :2] - [0.274, 0.0689]) / [0.0217, 0.0158]) ** 2, axis=1) < 1
)
tip = (crow[:, 0] > 0.433) & (crow[:, 3] < 0.17)


def flock(camera, seed, locked, q, kind=8):
    if kind == 8:
        shot = camera.fetch(22.4 + q, 1083, "awakening", seed, locked=locked)
    else:
        shot = camera.fetch(9.6 + q, 691, "great", seed, locked=locked)
    band = next(g for g in shot["flocks"] if g["uWind"][1] == kind)
    return shot, band


def extent(values):
    a, b = np.quantile(values, [0.05, 0.95])
    return b - a


def blink(tracks):
    camera = tracks.camera
    for t in [0.43, 1.78, 2.5]:
        shot, band = flock(camera, 9801, False, t)
        uv, _ = tracks.positions(shot["common"], band)
        camera.paint(shot)
        light = camera.read().mean(axis=2)
        for side in [-1, 1]:
            pupil = uv[eye & (side * y > 0)]
            u, v = np.rint(np.median(pupil, axis=0) * camera.size).astype(int)
            patch = light[v - 23 : v + 23, u - 31 : u + 31]
            visible = t == 0.43 or (t == 2.5 and side < 0)
            if visible:
                assert np.percentile(patch, 99.9) > 179
            else:
                assert patch.max() < 179


def clearance(size, points):
    low, high = np.quantile(points, [0.035, 0.965], axis=0)
    margin = min(*low, *(1 - high))
    if size == (3840, 4320):
        margin = min(margin, low[1] - 0.5)
    if size == (5344, 2560):
        margin = min(margin, 3840 / 5344 - high[0])
    if size[0] in (7680, 11520):
        for edge in range(3840, size[0], 3840):
            u = edge / size[0]
            margin = min(margin, max(u - high[0], low[0] - u))
    return margin


def profile(tracks, seed, locked):
    margins = []
    for q in [-1.0, 0.0, 1.0]:
        shot, band = flock(tracks.camera, seed, locked, q, 1)
        uv, _ = tracks.project(shot["common"], band)
        pupil = uv[socket[: len(uv)]]
        beak = uv[tip[: len(uv)]]
        margins.append(clearance(tracks.camera.size, np.vstack([pupil, beak])))
        if q == 0.0:
            u, v = (pupil * shot["common"]["uWorld"][2:]).T
            assert extent(v) < 0.88 * extent(u)
            assert np.median(pupil[:, 1]) > np.median(beak[:, 1]) + 0.005
    return min(margins)


def turn(tracks, seed, locked):
    margins = []
    depths = []
    near = eye & (y < 0)
    heights = []
    for q in [-2.95, -2.45, 0.43, 1.78, 2.51, 3.15]:
        shot, band = flock(tracks.camera, seed, locked, q)
        uv, depth = tracks.project(shot["common"], band)
        margins.append(clearance(tracks.camera.size, uv[eye | bill]))
        if q in [-2.45, 2.51]:
            depths.append(np.median(depth[near]) - np.median(depth[eye & (y > 0)]))
        if q in [0.43, 1.78, 2.51]:
            heights.append(extent(uv[near, 1]))
        if q != 0.43:
            continue
        coords = uv * shot["common"]["uWorld"][2:]
        for side in [-1, 1]:
            mask = side * y > 0
            u, v = coords[mask & eye].T
            assert 0.38 < extent(v) / extent(u) < 0.71
            assert np.median(v) > np.median(coords[bill, 1]) + 0.1
            a, b = coords[mask & brow].T
            outward = side * band["uBand"][3] * a
            assert np.cov(outward, b)[0, 1] > 0.51 * np.var(outward)
    assert depths[0] > 10 and depths[1] < -10, depths
    assert heights[1] < 0.61 * min(heights[0], heights[2]), heights
    return min(margins)


def dynamics(tracks):
    samples = []
    for size in [(1080, 1920), (3840, 4320), (1920, 1080), (7680, 2160)]:
        tracks.camera.size = size
        for seed in [221, 7123, 9801]:
            shot, band = flock(tracks.camera, seed, True, 0)
            for q in np.arange(-13.0, 13.1, 0.375):
                band["uBand"][0] = float(q)
                values = tracks.passage(shot["common"], band)
                if values is not None:
                    samples.append(values)
    stats = np.asarray(samples)
    assert np.isfinite(stats).all()
    print(
        "Peak median, p95 and top speeds, acceleration and minimum height",
        np.round(np.r_[stats[:, :4].max(0), stats[:, 4].min()], 2),
        flush=True,
    )
    assert stats[:, 1].max() < 28 and stats[:, 2].max() < 43
    assert stats[:, 3].max() < 56 and stats[:, 4].min() > 7.0


def main():
    camera = Scope(1920, 1080)
    try:
        tracks = Tracks(camera)
        blink(tracks)
        for size in [*ASPECTS, (1024, 1024), (5344, 2560)]:
            camera.size = size
            gaps = []
            for seed in [9801, 221, 7123, 69]:
                for locked in [False, True]:
                    gaps.append(
                        (profile(tracks, seed, locked), turn(tracks, seed, locked))
                    )
            print(
                size,
                "Great Crow and Awakening clearance",
                np.round(np.min(gaps, axis=0), 3),
                flush=True,
            )
            assert np.min(gaps) > 0.012
        dynamics(tracks)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
