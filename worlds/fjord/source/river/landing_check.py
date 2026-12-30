import struct

import numpy as np
from scipy.spatial import cKDTree

from air_check import ASPECTS, Projection, Screen, margin
from extension import AIRSTREAM
from feathers import OUT, POINT
from scope import Scope


class Surface:
    def __init__(self):
        src = (OUT / "ledge.bin").read_bytes()
        count, _ = struct.unpack_from("<II", src)
        vertices = np.frombuffer(src, POINT, count=count, offset=8)
        xy = vertices["where"][:, :2]
        self.boundary = vertices[((xy == xy.min(0)) | (xy == xy.max(0))).any(axis=1)]
        rock = vertices["where"] / 28000
        nx = len(np.unique(rock[:, 0]))
        x, y, self.z = rock.reshape(nx, -1, 3).transpose(2, 0, 1)
        self.x = x[:, 0]
        self.y = y[0]

    def distance(self, p):
        x, y, z = p.T
        i = np.searchsorted(self.x, x).clip(1, len(self.x) - 1)
        j = np.searchsorted(self.y, y).clip(1, len(self.y) - 1)
        u = (x - self.x[i - 1]) / (self.x[i] - self.x[i - 1])
        v = (y - self.y[j - 1]) / (self.y[j] - self.y[j - 1])
        a = self.z[i - 1, j - 1]
        b = self.z[i, j - 1]
        c = self.z[i - 1, j]
        d = self.z[i, j]
        level = (
            a + u * (b - a) + v * (c - a) + np.maximum(0, u + v - 1) * (d - b - c + a)
        )
        return np.where((u >= 0) & (v >= 0) & (u <= 1) & (v <= 1), z - level, np.inf)


def edge(source, rock, views):
    rim = Projection(source.ctx, rock.boundary, np.zeros(len(rock.boundary), AIRSTREAM))
    original = source.size
    closest = (np.inf,)
    for size in [(512, 1650), *ASPECTS]:
        source.size = size
        for fixed in (False, True):
            for view, times in views.items():
                for t in times:
                    shot = source.fetch(t, 691, view, locked=fixed)
                    uv, _ = rim.project(shot)
                    clearance = float(uv[:, 1].min()) - 1
                    closest = min(closest, (clearance, view, size, t, fixed))
    source.size = original
    print("Rim clearance below the frame", closest, flush=True)
    assert closest[0] > 0.01, closest


def shoreline(source, rock):
    edge(
        source,
        rock,
        {
            "landing": (1.1, 7.12, 9.6, 16.7, 27.4, 29.2),
            "roost": (1.0, 11.0, 18.4, 22.6),
            "lookout": (0, 5.65, 10.2, 17.4, 22.7, 26.3, 34.6, 38),
            "profile": (0, 5.65, 10.2, 17.4, 22.7, 26.3, 34.6, 38),
            "last": (19.6, 23.6, 30.8, 35.4),
        },
    )


def shadows(rock):
    visibility = (
        np.fromfile(OUT / "ledge.ao", dtype=np.uint8).reshape(*rock.z.shape, 2) / 63
    )
    assert visibility.min() >= 0 and visibility.max() <= 1
    x, y = np.meshgrid(rock.x, rock.y, indexing="ij")
    for side in [-1, 1]:
        ground = (abs(x) < 0.103) & (abs(y - side * 0.052) < 0.015)
        assert np.all(visibility[ground].min(0) < 0.21)
    assert visibility[np.hypot(x, y) > 0.28].min() == 1


def grip(rock):
    src = (OUT / "roost.bin").read_bytes()
    count, _ = struct.unpack_from("<II", src)
    data = np.frombuffer(src, POINT, count=count, offset=8)
    for kind, parts in [(27, 8), (28, 8), (29, 2)]:
        selected = data[data["type"] == 4096 + kind]
        starts = np.flatnonzero(
            np.diff(np.r_[255, selected["along"].astype(int)]) < -50
        )
        assert len(starts) == parts
        for group in np.split(selected, starts[1:]):
            h = rock.distance(group["where"].astype(float) / 28000)
            assert -0.0031 < h.min() < 0.0021, (kind, h.min())
            if kind == 27:
                tip = h[group["along"] == 127]
                assert -0.0016 < tip.min() < 0.00071, tip.min()
                assert h[group["along"] < 102].min() > -0.00028
            if kind == 28:
                pads = h[(group["along"] > 84) & (group["along"] <= 119)]
                assert -0.0024 < pads.min() < 0.0019, pads.min()


def underside(source):
    # Check the resting contour before breathing and the weight shift.
    # The ventral feathers should soften the junction with the two legs.
    src = (OUT / "roost.bin").read_bytes()
    count, _ = struct.unpack_from("<II", src)
    data = np.frombuffer(src, POINT, count=count, offset=8)
    parts = data["type"] // 1024
    selected = (parts == 0) | (parts == 4)
    attrs = data[selected]
    target = np.fromfile(OUT / "unfold.bin", AIRSTREAM)[selected]
    test = Projection(source.ctx, attrs, target)
    shot = source.fetch(12, 691, "landing")
    neutral = [0, 0, 0, 0]
    shot["vigil"].update(
        uHead=[0, 0, 0, 1], uPoise=neutral, uGroom=neutral, uBreath=neutral
    )
    _, eye = test.project(shot)
    posed = relative(eye, shot)
    rest = attrs["where"] / 28000
    x, y, z = rest.T
    kind = attrs["type"] % 32
    core = (kind == 0) & (abs(x) < 0.035) & (abs(y) < 0.022) & (z < 0.13)
    lift = posed[core, 2].min() - z[core].min()
    fixed = (z > 0.32) | (x > 0.16) | (kind >= 27)
    assert np.abs(posed[fixed] - rest[fixed]).max() < 0.00001
    lift_mm = 1000 * shot["vigil"]["uCentre"][3] * lift
    print("Resting belly lift in mm", round(lift_mm, 1), flush=True)
    assert 11 < lift_mm < 18
    for side in (-1, 1):
        ankle = (kind == 29) & (side * y > 0)
        axis = posed[ankle & (z > 0.12) & (z < 0.15), :2].mean(axis=0)
        around = np.linalg.norm(posed[:, :2] - axis, axis=1) < 0.018
        skin = posed[around & (kind == 0), 2].min()
        tips = posed[around & (kind == 3), 2]
        assert skin < posed[ankle, 2].max() - 0.01
        assert 0.012 < skin - np.percentile(tips, 1) < 0.041


def relative(to_lens, shot):
    root = shot["vigil"]
    s, c = root["uBody"][2:]
    a = 1 - 2 * s * s
    b = 2 * s * c
    offset = np.array([0, 0, 5.3]) - to_lens - root["uCentre"][:3]
    return (offset / root["uCentre"][3]) @ np.array([[a, -b, 0], [b, a, 0], [0, 0, 1]])


SEEDS = [9801, 1, 3, 5, 7, 11, 19, 345, 7431, 86, 921, 723]
ARRIVAL = np.unique(
    np.r_[
        0.71,
        np.arange(6.2, 9.36, 0.061),
        np.arange(9.4, 10.36, 0.042),
        9.6,
        10.84,
        11.031,
        12.56,
        13.97,
        16.27,
        17.33,
        17.78,
        18.5,
        19.26,
        23.4,
        25.26,
        26.72,
    ]
)


def framing(source, test, locked, seeds):
    margins = np.ones(4)
    seam = 1
    eye_margin = 1
    offset = 0.0
    for seed in seeds:
        fixed = None
        for t in ARRIVAL:
            shot = source.fetch(t, 691, "landing", seed, locked=locked)
            xy, xyz = test.project(shot)
            m = margin(xy)
            if t == 0.71:
                assert m[0] > 1
                continue
            if t > 7.493:
                margins = np.minimum(margins, m)
                eye = xy[test.eye].mean(axis=0)
                eye_margin = min(eye_margin, margin(eye[None]).min())
                if source.size == (7680, 2160):
                    seam = min(seam, abs(eye[0] - 0.5))
                if source.size == (11520, 2160):
                    seam = min(seam, abs(eye[0] - 1 / 3), abs(eye[0] - 2 / 3))
            else:
                margins[2:] = np.minimum(margins[2:], m[2:])
            if t >= 9.6:
                toes = xyz[test.ground] + shot["vigil"]["uCentre"][:3]
                if fixed is None:
                    fixed = toes
                offset = max(offset, np.abs(toes - fixed).max())
    return margins, eye_margin, seam, offset


def toe_path(source, test, rock, seeds):
    times = np.linspace(0.02, 0.68, 67)
    for seed in seeds:
        path = []
        for t in times:
            shot = source.fetch(18.4 + t, 691, "roost", seed)
            _, xyz = test.project(shot)
            local = relative(xyz, shot)
            foot = local[test.ground]
            grip = rock.distance(foot).min()
            assert grip > (0.012 if t >= 0.05 else -0.0035), (seed, t, grip)
            centre = np.array(shot["vigil"]["uDeparture"][:3]) + [-0.016, 0, 0.308]
            toes = local[test.toes] - centre
            path.append(toes.mean(axis=0))
        x, _, z = np.array(path).T
        assert x.max() < 0.025, (seed, x.max())
        assert x[times >= 0.23].max() < -0.084, (seed, x[times >= 0.23].max())
        assert z[-1] > -0.113, (seed, z[-1])
        assert np.abs(np.diff(x)).max() < 0.026, (seed, np.abs(np.diff(x)).max())


def contact(source, test, rock, seeds):
    low = np.full(3, np.inf)
    when = np.zeros(3)
    example = np.zeros(3, dtype=int)
    for seed in seeds:
        for t in np.unique(
            np.r_[
                9.6,
                27.4,
                np.arange(7.76, 10.922, 0.019),
                np.arange(11.1, 26, 0.51),
                np.arange(26.1, 28.48, 0.026),
            ]
        ):
            shot = source.fetch(t, 691, "landing", seed)
            _, xyz = test.project(shot)
            at = relative(xyz, shot)
            values = np.array(
                [
                    rock.distance(at[mask]).min()
                    for mask in (test.wings, test.tail, test.ground)
                ]
            )
            if t >= 9.6 and t <= 27.4:
                for side in [-1, 1]:
                    toes = at[test.toes & (side * at[:, 1] > 0)]
                    assert -0.0025 < rock.distance(toes).min() < 0.001
            example = np.where(values < low, seed, example)
            when = np.where(values < low, t, when)
            low = np.minimum(low, values)
    return low, example, when


def preen(source, test):
    nearest = []
    for t in np.arange(16.9, 19.6, 0.041):
        shot = source.fetch(t, 691, "landing", 9801)
        _, _, brush, _ = shot["vigil"]["uGroom"]
        if brush < 0.99:
            continue
        _, xyz = test.project(shot)
        tree = cKDTree(xyz[test.wings])
        d, _ = tree.query(xyz[test.tip])
        nearest.append(d.min())
    assert len(nearest) > 8 and min(nearest) < 0.004 and max(nearest) < 0.012
    print("Bill to coverts in metres", round(max(nearest), 5), flush=True)


def main():
    source = Scope(320, 180)
    try:
        test = Screen(source.ctx)
        rock = Surface()
        shoreline(source, rock)
        grip(rock)
        underside(source)
        shadows(rock)
        low, seeds, times = contact(source, test, rock, SEEDS)
        print("clearance", low, seeds, times, flush=True)
        assert np.isfinite(low).all()
        assert low[0] > 0.002 and low[1] > 0.004 and -0.0035 < low[2] < 0
        toe_path(source, test, rock, SEEDS)
        preen(source, test)
        for size in ASPECTS:
            source.size = size
            for fixed in (False, True):
                m, eye, seam, delta = framing(source, test, fixed, SEEDS)
                print(
                    size,
                    "shore" if fixed else "moving",
                    m.round(4),
                    round(eye, 3),
                    round(seam, 3),
                    round(delta, 7),
                    flush=True,
                )
                assert m.min() > 0.019 and eye > 0.08 and seam > 0.057
                assert delta < 0.00001
    finally:
        source.close()


if __name__ == "__main__":
    main()
