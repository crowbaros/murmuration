import numpy as np
from air_check import ASPECTS
from formation_check import Flight
from scope import Scope


class Tracks(Flight):
    def positions(self, common, group, dt=0.0):
        t, *flight = group["uBand"]
        uv, depth = self.project(common, dict(group, uBand=[t + dt, *flight]))
        uv[:, 1] = 1.0 - uv[:, 1]
        return uv, depth

    def gather(self, seconds, seed, locked=False):
        shot = self.camera.fetch(40 + seconds, 590, "gathering", seed, locked=locked)
        return shot["common"], [g for g in shot["flocks"] if g["uShape"][0] == 8]

    def passage(self, common, band):
        frame = dict(common, uTravel=[0.0, 0.0, 0.0, 0.0])
        world = np.asarray(frame["uWorld"])
        keep = np.ones(band["number"], bool)
        samples = []
        dt = 0.123
        for offset in [-dt, 0.0, dt]:
            pos, depth = self.positions(frame, band, offset)
            keep &= np.all((pos > 0) & (pos < 1), axis=1)
            uv = world[:2] + (pos - 0.5) * world[2:]
            samples.append(
                np.column_stack(
                    (
                        uv[:, 0] * depth / 2.85,
                        depth,
                        5.3 + (0.786 - uv[:, 1]) * depth / 2.85,
                    )
                )
            )
        before, now, after = (sample[keep] for sample in samples)
        if len(now) < 150:
            return
        speed = np.linalg.norm(after - before, axis=1) / (2 * dt)
        accel = np.linalg.norm(after + before - 2 * now, axis=1) / dt**2
        return [
            np.median(speed),
            np.quantile(speed, 0.95),
            speed.max(),
            accel.max(),
            now[:, 2].min(),
        ]


def framing(tracks):
    for size in [*ASPECTS, (5344, 2560)]:
        tracks.camera.size = size
        visible = []
        for locked in (False, True):
            common, bands = tracks.gather(0, 9801, locked)
            uv = np.vstack([tracks.positions(common, band)[0] for band in bands])
            assert len(uv) == 100000
            count = np.count_nonzero(np.all((uv > 0) & (uv < 1), axis=1))
            visible.append(int(count))
            assert count > 71000 and (size[0] / size[1] < 1.45 or count > 94700)
            if not locked:
                x, y = np.median(uv, axis=0)
                assert 0.31 < x < 0.68 and 0.39 < y < 0.56
                if size == (7680, 2160):
                    assert x < 0.46
        print(size, "centres in frame", visible, flush=True)


def dynamics(tracks):
    for size in [(1920, 1080), (1080, 1920)]:
        tracks.camera.size = size
        data = []
        turns = set()
        for seed in (0, 1, 2, 4, 5, 11, 31, 83, 571, 2981, 9801, 18171):
            for q in np.arange(-24, 33, 1.6):
                common, bands = tracks.gather(q, seed)
                band = bands[int(abs(q * 5)) % 3]
                band["number"] = 9201
                values = tracks.passage(common, band)
                turns.add(band["uWind"][2])
                if values:
                    data.append(values)
        assert turns == {0, 1, 2, 3}
        report("Gathering", size, data)


def ordinary(tracks):
    tracks.camera.size = (1920, 1080)
    data = []
    for style in range(6):
        common = tracks.camera.fetch(0, 691, "free", 1891, locked=True)["common"]
        for t in np.linspace(-11.0, 11.0, 19):
            band = {
                "number": 8192,
                "uBand": [t, 712, 15.1, 1],
                "uShape": [style, 1.91 + 1.16 * style, 141.3, 1.1],
                "uWind": [0.396, 0, 0.111 + (0.243 * style) % 0.81, 1],
                "uSeed": [37.2 + style, 0.64 + 2.46 * style, 3.13 + 0.12 * style, 1.01],
                "uFlow": [0.18, 0.32, 0.483, 0],
            }
            data.append(tracks.passage(common, band))
    report("Ordinary", tracks.camera.size, data)


def report(title, size, data):
    values = np.asarray(data)
    assert np.isfinite(values).all()
    assert 9.0 < np.median(values[:, 0]) < 20.0
    assert values[:, 1].max() < 29 and values[:, 2].max() < 37
    assert values[:, 3].max() < 14 and values[:, 4].min() > 2.5
    print(
        title,
        size,
        len(values),
        "samples",
        "median, p95, maximum speed, peak acceleration, minimum height",
        np.round(
            [
                np.median(values[:, 0]),
                values[:, 1].max(),
                values[:, 2].max(),
                values[:, 3].max(),
                values[:, 4].min(),
            ],
            3,
        ),
        flush=True,
    )


def main():
    camera = Scope(320, 180)
    try:
        tracks = Tracks(camera)
        framing(tracks)
        dynamics(tracks)
        ordinary(tracks)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
