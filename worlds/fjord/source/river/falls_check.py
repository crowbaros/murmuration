import cv2 as cv
import numpy as np
from air_check import ASPECTS, margin
from glide_check import Silhouette
from scope import Scope
from terrain_check import bounds

SEEDS = [
    9801,
    4112802992,
    1580456731,
    1638830793,
    2167094081,
    4225012195,
    2571154579,
    157163001,
    2,
    7,
    10,
    20,
    27,
    31,
    33,
]
JOINS = {
    (7680, 2160): [(0, 0.5)],
    (11520, 2160): [(0, 1 / 3), (0, 2 / 3)],
    (3840, 4320): [(1, 0.5)],
    (5344, 2560): [(0, 3872 / 5344)],
}


def picture(camera, t, seed=9801, **opts):
    return camera.fetch(float(t), 1080, "falls", seed, **opts)


def framing(camera, silhouette, turns, locked):
    minimum = join = dorsal = 1
    for seed, turn in turns.items():
        for offset in np.linspace(-0.49, 0.49, 9):
            scene = picture(camera, turn + offset, seed, locked=locked)
            (crow,) = [b for b in scene["cast"] if b["uPassing"][0] == 0]
            assert crow["quality"]
            pts, eye, ice, angle = silhouette.measure(camera, scene, crow)
            minimum = min(minimum, margin(pts).min())
            dorsal = min(dorsal, angle)
            for axis, line in JOINS.get(camera.size, []):
                join = min(join, abs(eye[axis] - line), abs(ice[axis] - line))
    print(
        "Shore" if locked else "Spray",
        camera.size,
        "margin, join, dorsal",
        np.round([minimum, join, dorsal], 4),
        flush=True,
    )
    assert minimum > 0.034 and join > 0.038 and dorsal > 0.282


def mountainside():
    low, high = bounds("cliff.bin", "groves.bin")
    centre = np.array([256, 16])
    left = np.int32(np.floor(low[:, [0, 2]])) + centre
    right = np.int32(np.floor(high[:, [0, 2]])) + centre
    assert np.all(left >= 0) and np.all(right < [512, 288])
    grid = np.full((512, 288), 1e3)
    for dz in range(1 + (right[:, 1] - left[:, 1]).max()):
        band = np.flatnonzero(left[:, 1] + dz <= right[:, 1])
        for dx in range(1 + (right[band, 0] - left[band, 0]).max()):
            idx = band[left[band, 0] + dx <= right[band, 0]]
            np.minimum.at(grid, (left[idx, 0] + dx, left[idx, 1] + dz), low[idx, 1])
    return cv.erode(grid, np.ones((5, 5), "u1"))


def clearance(camera):
    bank = mountainside()
    closest = np.full(4, np.inf)
    for seed in [
        *SEEDS,
        1,
        21,
        23,
        84,
        112,
        120,
        141,
        149,
        161,
        189,
        273,
        290,
        315,
        367,
        564,
        843,
        1016,
        1332831041,
    ]:
        camera.size = (11520, 2160)
        paths = []
        for t in np.arange(0.0, 232.0, 0.29):
            paths.extend(picture(camera, t, seed, riverPaths=True))
        x, y, z, radius = np.asarray(paths).T
        cols = np.clip(np.floor(x).astype(int) + 256, 0, 511)
        rows = np.clip(np.floor(z).astype(int) + 16, 0, 287)
        gap = bank[cols, rows] - y - radius
        water = z - radius
        for j, mask in enumerate((radius == 0, radius > 0)):
            closest[j] = min(closest[j], gap[mask].min())
            closest[j + 2] = min(closest[j + 2], water[mask].min())
        assert gap.min() > 2.0 and water.min() > 3.0, (
            seed,
            paths[gap.argmin()],
            paths[water.argmin()],
        )
    print(
        "Clearance from cliff, then water, camera and crows",
        closest.round(2),
        flush=True,
    )


def feather(camera):
    for seed in (9801, 4112802992, 7):
        turn = picture(camera, 0, seed)["river"]["turn"]
        for locked in (False, True):
            for offset in (-0.49, 0, 0.49):
                scene = picture(camera, turn + offset, seed, locked=locked)
                (crow,) = [b for b in scene["cast"] if b["uPassing"][0] == 0]
                scene["cast"] = [crow]
                camera.paint(scene, "alone")
                witness = camera.read().astype(np.int16)
                crow["uPassing"][0] = 1
                camera.paint(scene, "alone")
                other = camera.read().astype(np.int16)
                diff = (witness - other).max(axis=2)
                b, g, r = witness.transpose(2, 0, 1)
                cyan = (diff > 29) & (b - r > 52) & (g - r > 39) & (b > 110)
                _, _, stats, _ = cv.connectedComponentsWithStats(np.uint8(cyan))
                areas = stats[1:, cv.CC_STAT_AREA]
                assert cyan.sum() > (36 if locked else 142), (
                    seed,
                    offset,
                    locked,
                    cyan.sum(),
                )
                assert areas.max() > 0.91 * cyan.sum(), areas


def flow(camera):
    w, h = camera.size
    rate = 60
    for eye, look, zoom in [
        ((-26, -158, 118), (5, -3, 131), 1.16),
        ((-12, -144, 85), (-9, -13, 94), 1.12),
        ((11, -174, 49), (-14, -19, 57), 1.24),
        ((-24, -480, 31), (-10, -18, 77), 1.04),
    ]:
        dx, dy, dz = np.subtract(look, eye)
        view = [dx * 2.85 / dy, 0.786 - dz * 2.85 / dy, w / h / zoom, 1 / zoom]

        def frame(t, eye=eye, view=view):
            scene = camera.fetch(t, 1192, None, 9801, locked=True, natural=True)
            common = scene["common"]
            common["uFalls"] = [*eye, 1]
            common["uView"] = common["uWorld"] = view
            common["uCoast"][0] = 0.55
            camera.paint(scene, "quiet")
            return cv.cvtColor(camera.read(), cv.COLOR_BGR2GRAY)[
                88:-88, 404:-404
            ].astype("f")

        frames = np.stack([frame(j / rate) for j in range(126)])
        mean = frames.mean(axis=0)
        mask = mean > np.percentile(mean, 89)
        bright = frames[:, mask]
        step = np.percentile(abs(np.diff(bright, axis=0)), 99)
        energy = abs(np.fft.rfft(bright, axis=0)) ** 2
        above = np.fft.rfftfreq(len(bright), 1 / rate) > 18
        assert energy[1:].sum() > 0
        fraction = energy[above].sum() / energy[1:].sum()
        print(
            "Spray",
            eye,
            "mean, step, power above 18 Hz",
            round(float(mean[mask].mean()), 2),
            step,
            round(float(fraction), 4),
            flush=True,
        )
        assert mean[mask].mean() > 112 and 4 < step < 42 and fraction < 0.04
        for period in [7.367, 19.497, 10.911, 31.381]:
            wrap = round(1192 / period) * period - 1192
            jump = abs(frame(wrap - 0.00001) - frame(wrap + 0.00001))
            assert jump.mean() < 0.036 and (jump > 9).mean() < 0.0002, (
                eye,
                period,
                jump.mean(),
                jump.max(),
            )


def main():
    camera = Scope(1280, 720)
    try:
        feather(camera)
        flow(camera)
        clearance(camera)
        turns = {seed: picture(camera, 0, seed)["river"]["turn"] for seed in SEEDS}
        test = Silhouette(camera.ctx)
        for size in [*ASPECTS, (5344, 2560)]:
            camera.size = size
            framing(camera, test, turns, False)
            framing(camera, test, turns, True)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
