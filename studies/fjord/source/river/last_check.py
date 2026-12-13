import numpy as np
from air_check import ASPECTS, Screen, margin
from feathers import OUT, POINT
from scipy.spatial import cKDTree
from scope import Scope

SEEDS = [9801, 1, 5, 7, 11, 19, 345, 7431, 86, 921, 723]


def turn(camera):
    collar = Screen(camera.ctx, collar=True)
    skin = collar.skin
    z = collar.rest[:, 2]
    roots = ~skin & (z > 0.19) & (z < 0.32)
    apart, nearest = cKDTree(collar.rest[skin]).query(collar.rest[roots])
    worst = 0
    for seed in SEEDS:
        for t in [21.44, 22.24, 22.61, 22.82, 23.34, 23.54, 23.7, 24.2, 24.63, 25.64]:
            shot = camera.fetch(t, 1091, "last", seed)
            _, xyz = collar.project(shot)
            d = np.linalg.norm(xyz[skin][nearest] - xyz[roots], axis=1)
            worst = max(worst, (d - apart).max())
    print("Root displacement in metres", round(worst, 6), flush=True)
    assert worst < 0.008


def ledge(camera, rock, seed):
    shot = camera.fetch(30.8, 1091, "last", seed)
    visit = shot["visit"]
    for q in [
        -visit["approach"] - visit["wait"] + 0.001,
        visit["last"]["release"] + visit["approach"] - 0.001,
    ]:
        shot = camera.fetch(30.8 + q, 1091, "last", seed)
        x, y, w, h = shot["common"]["uWorld"]
        vigil = shot["vigil"]
        sine, cosine = vigil["uBody"][2:]
        a = 1 - 2 * sine * sine
        b = 2 * sine * cosine
        dx, dy, dz, k = vigil["uCentre"]
        u, v, z = rock
        depth = dy + k * (b * u + a * v)
        px = (dx + k * (a * u - b * v)) * 2.85 / depth
        py = 0.786 + (5.3 - dz - k * z) * 2.85 / depth
        assert np.all((px < x - w * 0.5 - 0.003) | (py > y + h * 0.5 + 0.003)), (
            camera.size,
            seed,
            q,
        )


def framing(camera):
    test = Screen(camera.ctx)
    edge, seam = 1, 1
    raw = (OUT / "ledge.bin").read_bytes()
    count = int.from_bytes(raw[:4], "little")
    rock = (
        np.frombuffer(raw, POINT, count=count, offset=8)["where"].astype("f").T / 28000
    )
    for w, h in ASPECTS:
        camera.size = (w, h)
        for locked in (False, True):
            for seed in SEEDS:
                if not locked:
                    ledge(camera, rock, seed)
                for t in (20.7, 22.82, 23.7, 24.14, 25.36, 26.7):
                    shot = camera.fetch(t, 1091, "last", seed, locked=locked)
                    p, _ = test.project(shot)
                    focus = np.concatenate([p[test.eye], p[test.ice]])
                    edge = min(edge, margin(focus).min())
                    for join in (
                        range(3840, w, 3840) if h == 2160 and w % 3840 == 0 else ()
                    ):
                        seam = min(seam, np.abs(focus[:, 0] - join / w).min())
    print("Frame and seam margins", round(edge, 4), round(seam, 4), flush=True)
    assert edge > 0.03 and seam > 0.046


def behind(camera):
    for seed in SEEDS:
        event = camera.fetch(0, 1091, "last", seed)["events"]
        watch = next(e["watch"] for e in event if e.get("cue"))
        first = 30.8 + watch["last"]["silence"]
        for fixed in (False, True):
            for time in [
                30.8 - 13.3 + 3.997,
                30.8 - 16.8 + 3.997,
                first - 3.997,
                first + watch["last"]["second"] + 14.61 - 3.997,
            ]:
                frame = camera.fetch(time, 1091, "last", seed, locked=fixed)
                band = [
                    g
                    for g in frame["flocks"]
                    if g["uShape"][0] == 7 and abs(abs(g["uBand"][0]) - 3.997) < 0.0001
                ]
                assert len(band) == 1
                frame["flocks"] = band
                camera.paint(frame, "flock")
                birds = camera.read()
                camera.paint(frame, "quiet")
                difference = np.count_nonzero(camera.read() != birds)
                assert difference == 0, (seed, fixed, time, difference)
            frame = camera.fetch(first + 2.81, 1091, "last", seed, locked=fixed)
            assert 1 <= len(frame["flocks"]) <= 2
            camera.paint(frame, "flock")
            birds = camera.read()
            frame["flocks"] = frame["flocks"][:1]
            camera.paint(frame, "flock")
            assert np.array_equal(camera.read(), birds)
            camera.paint(frame, "quiet")
            peak = np.abs(camera.read().astype(int) - birds).max()
            assert peak > 6, (seed, fixed, peak)
    print("Cape entries and exits hidden at the boundary")


def blink():
    camera = Scope(3072, 1728)
    try:
        shot = camera.fetch(8.4, 691, "roost", 9801)

        def sample(lid):
            shot["vigil"]["uVigil"][0] = lid
            camera.paint(shot)
            return camera.read().astype("i2")

        open_eye = sample(0)

        def covered(lid):
            diff = np.abs(sample(lid) - open_eye).max(axis=2)
            return np.nonzero(diff > 5)

        whole_y, whole_x = covered(1)
        half_y, half_x = covered(0.5)
        assert len(whole_x) > 220
        assert 0.31 < len(half_x) / len(whole_x) < 0.76
        lead = (half_x.mean() - whole_x.mean()) / np.ptp(whole_x)
        print("Blink advance towards bill", round(lead, 3))
        assert lead > 0.109, lead
        assert abs(half_y.mean() - whole_y.mean()) < 0.14 * np.ptp(whole_y)
    finally:
        camera.close()


def throat():
    from roost import adapt, skin

    length, angle = np.meshgrid(
        np.linspace(0.163, 0.268, 133),
        np.pi + np.linspace(-1.14, 1.14, 67),
        indexing="ij",
    )
    front = skin(length, angle)
    chest = adapt(front.reshape(-1, 3)).reshape(front.shape)
    slope = np.gradient(chest[:, :, 2], length[:, 0], axis=0)
    print("Shallowest throat slope", round(slope.min(), 3))
    assert slope.min() > 0.006


def main():
    throat()
    blink()
    camera = Scope(3072, 576)
    try:
        turn(camera)
        behind(camera)
        framing(camera)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
