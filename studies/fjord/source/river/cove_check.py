import cv2 as cv
import numpy as np
from air_check import ASPECTS, margin
from glide_check import Silhouette
from scope import DRAFTS, Scope
from skerries import ORIGIN, STEP, WIDTH

SEEDS = [1, 6, 12, 43, 57, 71, 208, 225, 607, 1580, 9801, 55169, 311884]


def rocks():
    tex = cv.imread(str(DRAFTS / "skerries.webp"), cv.IMREAD_COLOR)
    height = (tex[:, :, 2].astype("f") * 256 + tex[:, :, 1]) / 24576.0 - 0.1875
    return cv.dilate(height, np.ones((3, 3), "u1"))


def clearance(shot, field, points, y):
    x, y0, w, h = shot["uWorld"]
    east, north, altitude, _ = shot["uTravel"]
    px = east + (x + w * (points[:, 0] - 0.5)) * y / 2.85
    py = north + y
    pz = 5.3 + altitude + (0.786 - y0 - h * (points[:, 1] - 0.5)) * y / 2.85
    _, phase, side, offset = shot["uShallows"]
    col = np.int32(np.rint(px * side / STEP)) + WIDTH // 2
    row = np.int32(np.rint((py - ORIGIN) / STEP))
    valid = (col >= 0) & (col < field.shape[1]) & (row >= 0) & (row < field.shape[0])
    barrier = field[row[valid], col[valid]]
    a = 0.0063 * np.sin(0.878 * px + 3.121 * py + 106 * phase)
    b = 0.0047 * np.sin(-1.79 * px + 2.43 * py + 82 * phase)
    c = 0.00152 * np.sin(0.596 * px + 8.871 * py + 144 * phase)
    surface = offset + (a + b + c) * (0.617 + 0.916 * shot["uAir"][3])
    return (pz - surface).min(), (pz[valid] - barrier).min(initial=10)


def release(camera, seed):
    moment = 28940
    shot = camera.fetch(0, moment, "cove", seed)
    at = shot["skimming"]["site"]["at"] - moment
    for q in np.arange(-5, 12, 0.5):
        frame = camera.fetch(at + q, moment, "cove", seed, locked=True)
        for crow in frame["cast"]:
            if crow["uPassing"][0] == 0:
                return at + q - crow["uPassing"][3]
    raise AssertionError(seed)


def channel_test(camera, body, starts):
    ground = rocks()
    lowest = np.full(2, 99.0)
    across = 0.0
    camera.size = (11520, 2160)
    for seed, start in starts.items():
        nearest = np.full(2, 99.0)
        bank = []
        last = None
        for q in np.arange(0.4, 3.3, 1 / 60):
            shot = camera.fetch(start + q, 28940, "cove", seed)
            cast = [b for b in shot["cast"] if b["uPassing"][0] == 0]
            if not cast:
                continue
            [bird] = cast
            view, _, _, _ = body.measure(camera, shot, bird)
            y = np.frombuffer(body.buffer.read(), "f").reshape(-1, 5)[:, 3]
            gap = clearance(shot["common"], ground, view, y)
            if min(gap) < min(nearest):
                last = q
            nearest = np.minimum(nearest, gap)
            bank.append(bird["uPassing"][3])
        assert len(bank) > 90
        lowest = np.minimum(lowest, nearest)
        across = max(across, min(bank))
        print(seed, np.round(nearest, 4), round(last, 3), len(bank), flush=True)
    print("Minimum clearance above water and rock", lowest.round(4), flush=True)
    print("Latest entry", round(across, 4), flush=True)
    assert lowest[0] > 0.05 and lowest[1] > 0.08, lowest
    assert across < 0.7, across


def views(camera, body, starts):
    for size in ASPECTS:
        camera.size = size
        edge = np.ones(4)
        worst = None
        centre = 1.0
        for seed, start in starts.items():
            for q in (1.16, 1.29, 1.42, 1.66, 1.74, 1.82):
                for locked in [False, True]:
                    shot = camera.fetch(start + q, 28940, "cove", seed, locked=locked)
                    cast = [b for b in shot["cast"] if b["uPassing"][0] == 0]
                    if not cast:
                        worst = (seed, q, locked)
                        edge = np.full(4, -1.0)
                        continue
                    points, eye, ice, _ = body.measure(camera, shot, cast[0])
                    minimum = margin(points)
                    if minimum.min() < edge.min():
                        worst = (seed, q, locked)
                    edge = np.minimum(edge, minimum)
                    if q > 1.5 and size[0] in (7680, 11520):
                        for x in range(3840, size[0], 3840):
                            centre = min(
                                centre,
                                abs(eye[0] - x / size[0]),
                                abs(ice[0] - x / size[0]),
                            )
        print(size, edge.round(3), round(centre, 3), worst, flush=True)
        assert edge.min() > 0.025 and centre > 0.023, (size, edge, centre, worst)


def boundaries(camera):
    field = rocks()
    far = ORIGIN + (field.shape[0] - 1) * STEP
    top = float(field.max())
    low = 1
    for size in ASPECTS:
        camera.size = size
        for seed in SEEDS:
            channel = camera.fetch(0, 28940, "cove", seed)["skimming"]["site"]
            for q in (-43.99, 43.99):
                t = channel["at"] - 28940 + q * channel["stride"]
                common = camera.fetch(t, 28940, "cove", seed)["common"]
                _, y, _, height = common["uWorld"]
                _, north, up, _ = common["uTravel"]
                edge = 0.786 + 2.85 * (5.3 + up - top) / (far - north)
                low = min(low, (edge - y) / height - 0.5)
    print(
        "Closest approach to bottom edge during transitions",
        round(float(low), 4),
        flush=True,
    )
    assert low > 0.01


def phases(camera):
    def frame(shot, first, second, swell):
        common = shot["common"]
        common["uDrizzle"] = [first, second, first, second]
        common["uShallows"][1] = swell
        camera.paint(shot, "quiet")
        return camera.read().astype("i2")

    for moment in (-682.5, 0.0, 3177.0):
        shot = camera.fetch(0, moment, "cove", 9801, locked=True)
        shot["common"]["uLight"][2] = 0.837
        a = frame(shot, 1.0, 4095.0, 1.43)
        b = frame(shot, 0.0, 0.0, 1.43)
        c = frame(shot, 0.0, 0.0, 1.43 + 2 * np.pi)
        for name, diff in [("rain", abs(a - b)), ("waves", abs(b - c))]:
            print(
                "Boundary",
                moment,
                name,
                round(float(diff.mean()), 5),
                diff.max(),
                flush=True,
            )
            assert diff.mean() < 0.02 and diff.max() < 16, (name, moment)


def main():
    camera = Scope(896, 504)
    try:
        phases(camera)
        boundaries(camera)
        body = Silhouette(camera.ctx)
        camera.size = (11520, 2160)
        starts = {seed: release(camera, seed) for seed in SEEDS}
        views(camera, body, starts)
        channel_test(camera, body, starts)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
