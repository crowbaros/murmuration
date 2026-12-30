from itertools import product

import cv2 as cv
import numpy as np

from awakening_check import Tracks, bill, brow, eye, mandibles, socket, tip
from awakening_check import y as cheek
from glide_check import Silhouette
from scope import DRAFTS, Scope


def layouts():
    for width, height, gap in [(5568, 3072, 0), (5344, 2560, 64), (6400, 3200, 160)]:
        w, h = 3840 / width, 2160 / height
        other = 1 - w - gap / width
        for x, side in [(0, 1 - other), (1 - w, 0)]:
            for y in [0, (1 - h) / 2, 1 - h]:
                yield (width, height), [x, y, w, h], [side, 0, other, 1]
    for left, side in [(0, 0.625), (0.375, 0)]:
        yield (3840, 1350), [left, 0, 0.625, 1], [side, 0, 0.375, 1]
    for gap in (0, 120, 216):
        h = 2160 / (4320 + gap)
        for top, other in [(0, 1 - h), (1 - h, 0)]:
            yield (3840, 4320 + gap), [0, top, 1, h], [0, other, 1, h]

    for w, h, gap, peer_w, peer_h in [
        (1920, 1080, 64, 1440, 2560),
        (2560, 1440, 0, 2160, 3840),
        (2304, 1296, 0, 1280, 1440),
        (5120, 1440, 48, 1440, 2560),
    ]:
        width = w + gap + peer_w
        for left, other in [(0, width - peer_w), (width - w, 0)]:
            for top in [0, (peer_h - h) / 2, peer_h - h]:
                panel = [left / width, top / peer_h, w / width, h / peer_h]
                yield (width, peer_h), panel, [other / width, 0, peer_w / width, 1]


def skyline():
    coast = cv.imread(str(DRAFTS / "soundings.webp"))
    halves = np.vsplit(coast[:, 32:-32, 2], 2)
    coverage = np.hstack(halves)[32:-32]
    assert coverage.shape == (2448, 12288)
    return 0.5 + (np.argmax(coverage > 127, axis=0) - 1224) / 2160


def sky_gap(points, world, ridge):
    world = np.asarray(world)
    x, y = (world[:2] + (points - 0.5) * world[2:]).T
    columns = np.rint(x * 2160 + len(ridge) / 2).astype(int)
    return ridge[columns].min() - y.max()


def inside(uv, panel):
    x, y, w, h = panel
    a, b = uv.T
    return (a >= x) & (a < x + w) & (b >= y) & (b < y + h)


def clearance(uv, panel):
    low, high = np.quantile(uv, [0.025, 0.975], axis=0)
    x, y, w, h = panel
    return min(low[0] - x, low[1] - y, x + w - high[0], y + h - high[1])


def formation(camera, tracks, frame):
    camera.back.use()
    (flock,) = [bird for bird in frame["flocks"] if bird["uWind"][1] == 1]
    uv, z = tracks.positions(frame["common"], flock)
    assert (z > 0).all()
    return uv, uv[(socket | tip)[: len(uv)]]


def witness(camera, bird, frame):
    bird.fb.use()
    (hero,) = [crow for crow in frame["cast"] if crow["uPassing"][0] == 0]
    uv, *_ = bird.measure(camera, frame, hero)
    return uv, uv[bird.eye | bird.bill]


def check_layouts(camera, tracks, bird):
    ridge = skyline()
    for cue in ("great", "still"):
        times = (-1, -0.5, 0, 0.5, 1) if cue == "great" else (-0.25, 0, 0.25)
        for size, panel, other in layouts():
            camera.size = size
            margins = []
            for seed, locked, q in product(
                (4, 9, 13, 134, 243, 9801), (False, True), times
            ):
                frame = camera.fetch(
                    9.6 + q, 691, cue, seed, locked=locked, portrait=panel
                )
                body, face = (
                    formation(camera, tracks, frame)
                    if cue == "great"
                    else witness(camera, bird, frame)
                )
                assert (inside(body, panel) | inside(body, other)).all(), (
                    cue,
                    size,
                    panel,
                    seed,
                    locked,
                    q,
                )
                gap = clearance(face, panel)
                if cue == "great":
                    gap = max(gap, clearance(face, other))
                    world = frame["common"]["uWorld"]
                    pupil = body[socket[: len(body)]]
                    assert sky_gap(face, world, ridge) > 0, (size, panel, seed, q)
                    assert sky_gap(pupil, world, ridge) > 0.02, (size, panel, seed, q)
                margins.append(gap)
            print(cue, size, panel[:2], round(min(margins), 4), flush=True)
            assert min(margins) > 0.02


def gaze_layouts():
    yield from layouts()
    for width, height, cut in [
        (1920, 1080, 817),
        (7680, 2160, 3840),
        (10240, 1440, 5120),
    ]:
        x = cut / width
        yield (width, height), [x, 0, 1 - x, 1], [0, 0, x, 1]
    yield (1080, 3840), [0, 0, 1, 0.5], [0, 0.5, 1, 0.5]


def gaze_shots(camera, panel):
    times = (-2.95, -2.45, -1.5, -0.5, 0.43, 1.78, 2.51, 3.15)
    for seed, locked, t in product((4, 9, 13, 134, 243, 9801), (False, True), times):
        yield (
            (seed, locked, t),
            camera.fetch(
                22.4 + t, 1083, "awakening", seed, locked=locked, portrait=panel
            ),
        )
    for view, t in product((None, "lookout", "profile"), times):
        yield (
            ("dusk", view, t),
            camera.fetch(
                386543.1333717696 + t, 0, view, locked=view is not None, portrait=panel
            ),
        )


def check_gaze(camera, tracks):
    camera.back.use()
    ridge = skyline()
    features = eye | brow | mandibles
    assert features.sum() == 10440
    for size, panel, other in gaze_layouts():
        camera.size = size
        margins = []
        held = {}
        for identity, shot in gaze_shots(camera, panel):
            (band,) = [g for g in shot["flocks"] if g["uWind"][1] == 8]
            uv, depth = tracks.positions(shot["common"], band)
            face = uv[features]
            area = max((panel, other), key=lambda box: clearance(face, box))
            case = size, panel, identity
            assert (depth[features] > 0.3).all(), case
            assert inside(face, area).all(), case
            assert held.setdefault(identity[:2], area) == area, case
            margins.append(clearance(uv[eye | bill], area))
            for side in (-1, 1):
                pupil = np.median(uv[eye & (side * cheek > 0)], axis=0, keepdims=True)
                assert sky_gap(pupil, shot["common"]["uWorld"], ridge) > 0.02, case
        print("awakening", size, panel[:2], round(min(margins), 4), flush=True)
        assert min(margins) > 0.02


def arrival_layouts():
    yield from gaze_layouts()
    for gap in (0, 96):
        size = (4 * 2160 + 3 * gap, 2160)
        w = 2160 / size[0]
        yield size, *([i * (2160 + gap) / size[0], 0, w, 1] for i in (1, 2, 0, 3))
    for size, boxes in [
        ((7680, 2160), [(0, 0, 3841, 2160), (3841, 0, 3839, 2160)]),
        ((10304, 1440), [(0, 0, 5120, 1440), (5184, 0, 5120, 1440)]),
        (
            (15552, 1440),
            [(5216, 0, 5120, 1440), (0, 0, 5120, 1440), (10432, 0, 5120, 1440)],
        ),
        ((9024, 2160), [(0, 0, 3840, 2160), (3904, 720, 5120, 1440)]),
        ((3176, 1200), [(0, 0, 1600, 1200), (1664, 218, 1512, 982)]),
        ((3808, 4096), [(0, 0, 2304, 4096), (2368, 1536, 1440, 2560)]),
        ((2256, 1920), [(1176, 0, 1080, 1920), (0, 0, 1080, 1920)]),
        (
            (3440, 1920),
            [(1180, 0, 1080, 1920), (0, 0, 1080, 1920), (2360, 0, 1080, 1920)],
        ),
        (
            (4960, 2560),
            [(1520, 1480, 1920, 1080), (0, 0, 1440, 2560), (3520, 0, 1440, 2560)],
        ),
    ]:
        yield size, *((np.array(rect) / (size + size)).tolist() for rect in boxes)


def check_arrivals(camera, tracks, bird):
    ridge = skyline()
    visits = [
        ("great", 267 + 8174 / 60),
        ("great", 18007.069766271958),
        ("still", 267 + 67351 / 60),
        ("still", 15592.467113552171),
    ]
    for size, panel, *others in arrival_layouts():
        camera.size = size
        gaps = []
        modes = ((None, False), (None, True), ("lookout", True), ("profile", True))
        for (kind, at), (view, locked) in product(visits, modes):
            times = (-1, -0.5, 0, 0.5, 1) if kind == "great" else (-0.25, 0, 0.25)
            held = None
            for t in times:
                frame = camera.fetch(at + t, 0, view, locked=locked, portrait=panel)
                case = size, panel, kind, at, view, locked, t
                if kind == "great":
                    body, face = formation(camera, tracks, frame)
                    if size[0] / size[1] > 5.41:
                        assert np.all((body[:, 1] > 0.01) & (body[:, 1] < 0.99)), case
                    eyes = body[socket[: len(body)]]
                    assert sky_gap(eyes, frame["common"]["uWorld"], ridge) > 0.02, case
                else:
                    bird.fb.use()
                    (solo,) = [b for b in frame["cast"] if b["uPassing"][0] == 0]
                    body, *_ = bird.measure(camera, frame, solo)
                    face = body[bird.eye | bird.bill | bird.ice]
                if held is None:
                    held = max((panel, *others), key=lambda p: clearance(face, p))
                assert inside(face, held).all(), case
                gaps.append(clearance(face, held))
        print("arrival", size, panel[:2], round(min(gaps), 4), flush=True)


def check_extremes(camera, tracks):
    camera.back.use()
    features = eye | brow | mandibles
    for size in ((10240, 1440), (15360, 1440), (16384, 1440)):
        camera.size = size
        for locked, t in product((False, True), (-1, 0, 1)):
            for at in (267 + 8174 / 60, 18007.069766271958):
                frame = camera.fetch(at + t, 0, locked=locked)
                body, _ = formation(camera, tracks, frame)
                assert (body[:, 1] > 0.01).all() and (body[:, 1] < 0.99).all(), (
                    size,
                    at,
                    locked,
                    t,
                )
    for size, panel in [
        ((3840, 4320), [0, 0, 1, 0.5]),
        ((15360, 1440), None),
        ((16384, 1440), None),
    ]:
        camera.size = size
        for at, locked, t in product(
            (276043.7553020759, 351041.527106257, 386543.1333717696, 589886.3713861201),
            (False, True),
            (-2.95, -2.45, 0.43, 1.78, 2.51, 3.15),
        ):
            frame = camera.fetch(at + t, 0, locked=locked, portrait=panel)
            (group,) = [g for g in frame["flocks"] if g["uWind"][1] == 8]
            uv, depth = tracks.positions(frame["common"], group)
            box = panel or [0, 0, 1, 1]
            assert (depth[features] > 0.3).all(), (size, at, locked, t)
            assert inside(uv[features], box).all(), (size, at, locked, t)


def motion(camera, tracks):
    camera.back.use()
    readings = []
    for size, panel, _ in layouts():
        if panel[0] or (panel[1] and panel[1] + panel[3] < 1):
            continue
        camera.size = size
        for seed in (4, 9, 134, 9801):
            shot = camera.fetch(9.6, 691, "great", seed, locked=True, portrait=panel)
            (band,) = [f for f in shot["flocks"] if f["uWind"][1] == 1]
            for second in range(-40, 41):
                band["uBand"][0] = second
                values = tracks.passage(shot["common"], band)
                if values is not None:
                    readings.append(values)
    stats = np.asarray(readings)
    assert np.isfinite(stats).all()
    print(
        "Flight speed, acceleration and height",
        np.round(stats.max(0)[:4], 2),
        stats[:, 4].min(),
    )
    assert stats[:, 1].max() < 28 and stats[:, 2].max() < 37
    assert stats[:, 3].max() < 24 and stats[:, 4].min() > 9


def main():
    camera = Scope(320, 180)
    try:
        tracks = Tracks(camera)
        bird = Silhouette(camera.ctx)
        check_layouts(camera, tracks, bird)
        check_gaze(camera, tracks)
        check_arrivals(camera, tracks, bird)
        check_extremes(camera, tracks)
        motion(camera, tracks)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
