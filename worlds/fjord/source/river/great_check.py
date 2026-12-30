import numpy as np
from awakening_check import crow, extent, flock, socket, tip
from gathering_check import Tracks
from scope import Scope

primary = (abs(crow[:, 3] - 0.926) < 0.012) & (abs(crow[:, 2]) > 0.938)
far = primary & (crow[:, 2] > 0)
near = primary & (crow[:, 2] < 0)


def motion(tracks):
    samples = []
    flights = [
        (221, None),
        (243, None),
        (7123, None),
        (9801, None),
        (9801, (0.8, 0.5)),
        (221, (0.0, 0.95)),
    ]
    for size in [(1080, 1920), (1920, 1080), (11520, 2160)]:
        tracks.camera.size = size
        for seed, wind in flights:
            shot, band = flock(tracks.camera, seed, True, 0, 1)
            if wind is not None:
                following, gust = wind
                band["uFlow"][1:3] = [following * band["uBand"][3], gust]
            for q in np.arange(-16, 34.1, 0.5):
                band["uBand"][0] = float(q)
                values = tracks.passage(shot["common"], band)
                if abs(q) <= 1:
                    assert values is not None
                if values is not None:
                    samples.append(values)
    tracks.camera.size = (11520, 2160)
    for moment in (242808.1863, 2329943.0006):
        shot = tracks.camera.fetch(0, moment, locked=True)
        band = next(g for g in shot["flocks"] if g["uWind"][1] == 1)
        for q in np.arange(-10, -4, 0.25):
            band["uBand"][0] = float(q)
            samples.append(tracks.passage(shot["common"], band))
    stats = np.asarray(samples)
    assert np.isfinite(stats).all()
    print(
        "Peak median, p95 and top speeds, acceleration and minimum height",
        np.round(np.r_[stats[:, :4].max(0), stats[:, 4].min()], 2),
        flush=True,
    )
    assert stats[:, 1].max() < 28 and stats[:, 2].max() < 37
    assert stats[:, 3].max() < 24 and stats[:, 4].min() > 9


def clear_sky(tracks):
    camera = tracks.camera
    for size in ((1920, 1080), (1080, 1920), (7680, 2160), (11520, 2160)):
        camera.size = size
        for locked in (False, True):
            shot = camera.fetch(34.3, 691, "encounter", 9801, locked=locked)
            common = shot["common"]
            band = next(g for g in shot["flocks"] if g["uWind"][1] == 1)
            entry = camera.fetch(18.8, 691, "encounter", 9801, locked=locked)
            opening = next(g for g in entry["flocks"] if g["uWind"][1] == 1)
            assert band["number"] == opening["number"]
            x, y, z, _ = shot["cast"][0]["uCentre"]
            centre = [2.85 * x / y, 0.786 + 2.85 * (5.3 - z) / y]
            world = np.array(common["uWorld"])
            uv, depth = tracks.positions(common, band)
            patch = (world[:2] + (uv - 0.5) * world[2:] - centre) / [0.13, 0.1]
            count = np.count_nonzero((depth > 0) & (np.linalg.norm(patch, axis=1) < 1))
            assert count < 90, (size, locked, count)
            assert (common["uFocus"][0] > 0) != locked
        for seed in (9801, 12, 2234):
            shot = camera.fetch(18.8, 691, "encounter", seed, locked=True)
            band = next(g for g in shot["flocks"] if g["uWind"][1] == 1)
            for t in np.arange(2.0, 24.0, 0.5):
                band["uBand"][0] = float(t)
                stats = tracks.passage(shot["common"], band)
                if stats is not None:
                    _, usual, speed, acceleration, height = stats
                    assert usual < 28 and speed < 37, (seed, t, stats)
                    assert acceleration < 24 and height > 9, (seed, t, stats)
    camera.size = (1920, 1080)


def eye_light(camera, shot, centre, direction):
    u, v = np.rint(centre).astype(int)
    assert 40 <= u < camera.size[0] - 40 and 28 <= v < camera.size[1] - 28
    y, x = np.mgrid[-28:28, -40:40]
    camera.paint(shot)
    return camera.read()[v + y, u + direction * x].mean(axis=2)


def after_dark(tracks):
    camera = tracks.camera
    camera.size = (1920, 1080)
    for seed in [9801, 221]:
        for locked in [True, False]:
            glints = []
            for moment in [8206, 174413]:
                shot = camera.fetch(9.6, moment, "great", seed, locked=locked)
                band = next(g for g in shot["flocks"] if g["uWind"][1] == 1)
                uv, _ = tracks.positions(shot["common"], band)
                centre = np.median(uv[socket] * camera.size, axis=0)
                patch = eye_light(camera, shot, centre, band["uBand"][3])
                iris = patch[22:35, 30:51]
                assert iris.max() > np.median(iris) + 32
                glints.append(iris.max())
            clear, overcast = glints
            assert overcast + 12 < clear < 188, glints


def expression(tracks):
    camera = tracks.camera
    camera.size = (1920, 1080)
    contrast = []
    directions = set()
    y, x = np.mgrid[-28:28, -40:40]
    line = y - 0.33 * x
    brow = (abs(x) < 21) & (line > -15) & (line < -6)
    sky = (abs(x) < 16) & (line > 9) & (line < 17)
    iris = (x / 12) ** 2 + (line / 7) ** 2 <= 1
    for seed in [9801, 221, 7123, 243]:
        for locked in [False, True]:
            for t in [-1.0, -0.5, 0, 0.5, 1.0]:
                shot, band = flock(camera, seed, locked, t, 1)
                direction = band["uBand"][3]
                directions.add(direction)
                uv, depth = tracks.positions(shot["common"], band)
                points = uv * camera.size
                pupil = points[socket]
                centre = np.median(pupil, axis=0)
                light = eye_light(camera, shot, centre, direction)
                contrast.append(light[sky].mean() - light[brow].mean())
                assert light[iris].max() - np.median(light[iris]) > 68
                assert np.ptp(depth[socket]) > 12
                dx, dy = np.median(points[tip], axis=0) - centre
                assert 0.14 < dy / (direction * dx) < 0.32
                a, b = pupil.T
                assert np.cov(direction * a, b)[0, 1] > 0.12 * np.var(a)
    assert directions == {-1, 1}
    print(
        "Light below brow, minimum and median contrast",
        np.round([min(contrast), np.median(contrast)], 2),
        flush=True,
    )
    assert min(contrast) > 11 and np.median(contrast) > 30


def wind_response(tracks):
    tracks.camera.size = (1920, 1080)
    tail = (crow[:, 3] > 0.19) & (crow[:, 3] < 0.5) & (crow[:, 0] < -0.44)
    for seed in (221, 9801):
        shot, band = flock(tracks.camera, seed, True, 0, 1)
        direction = band["uBand"][3]
        poses = []
        for following, gust in [(0.8, 0.5), (0, 0.5), (0, 0.95)]:
            band["uFlow"][1:3] = [direction * following, gust]
            uv, depth = tracks.positions(shot["common"], band)
            assert np.all(depth[primary | socket | tip] > 0)
            eye = np.median(uv[socket], axis=0)
            dx, dy = (np.median(uv[tip], axis=0) - eye) * tracks.camera.size
            assert 0.14 < dy / (direction * dx) < 0.32
            x, y = np.median(uv[near], axis=0)
            poses.append([direction * x, y, extent(uv[tail, 1]), *eye])
        reach, drop, spread, gaze_x, gaze_y = np.asarray(poses).T
        assert np.all(np.diff(reach) < -0.045)
        assert np.all(np.diff(drop) > 0.025)
        assert np.all(np.diff(spread) > 0.02)
        assert np.ptp(gaze_x) < 0.015 and np.ptp(gaze_y) < 0.01


def stroke(tracks):
    tracks.camera.size = (11520, 2160)
    for seed in [221, 243, 7123, 9801]:
        shot, band = flock(tracks.camera, seed, True, 0, 1)
        path = []
        for t in [-8, -1.1, 0, 1.1, 2.6, 9]:
            uv, depth = tracks.positions(shot["common"], band, t)
            assert np.all(depth[socket | primary] > 0)
            if t == 0:
                assert np.median(depth[far]) - np.median(depth[near]) > 195
                assert np.median(uv[near, 1]) - np.median(uv[far, 1]) > 0.41
            x, y = (uv[socket] * shot["common"]["uWorld"][2:]).T
            path.append(
                [
                    np.median(uv[socket, 1]),
                    np.median(uv[far, 1]),
                    np.median(uv[near, 1]),
                    np.hypot(extent(x), extent(y)),
                ]
            )
        eye, raised, lowered, width = np.asarray(path).T
        assert np.ptp(eye[1:4]) < 0.015
        assert raised[4] - raised[1] > 0.057
        assert lowered[4] - lowered[1] > 0.035
        assert min(width[0], width[-1]) > 2 * max(width[1:4])


def main():
    camera = Scope(1920, 1080)
    try:
        tracks = Tracks(camera)
        motion(tracks)
        clear_sky(tracks)
        expression(tracks)
        after_dark(tracks)
        stroke(tracks)
        wind_response(tracks)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
