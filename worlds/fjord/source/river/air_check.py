import struct

import moderngl as gl
import numpy as np

from extension import AIRSTREAM
from feathers import OUT, POINT
from scope import Scope, shader


class Projection:
    def __init__(self, ctx, attrs, shape):
        program = ctx.program(
            vertex_shader=shader("roost.vert"), varyings=["gl_Position", "toLens"]
        )
        self.program = program
        self.count = len(attrs)
        points = ctx.buffer(attrs)
        target = ctx.buffer(shape)
        self.va = ctx.vertex_array(
            program,
            [
                (points, "4i2 8x 4i1 4x", "aLocation", "aBend"),
                (target, "3i2 4x", "aLift"),
            ],
        )
        self.buf = ctx.buffer(reserve=self.count * 28)
        self.fb = ctx.empty_framebuffer((8, 8))
        self.fb.use()

    def project(self, shot):
        for k, v in {**shot["common"], **shot["vigil"]}.items():
            if k in self.program:
                self.program[k].value = v
        self.va.transform(self.buf, mode=gl.POINTS, vertices=self.count)
        a = np.frombuffer(self.buf.read(), "f").reshape(-1, 7)
        assert np.isfinite(a).all() and a[:, 3].min() > 0.25
        uv = a[:, :2] / a[:, 3:4] * [0.5, -0.5] + 0.5
        return uv, a[:, 4:7]


class Screen(Projection):
    def __init__(self, ctx, collar=False):
        src = (OUT / "roost.bin").read_bytes()
        count, _ = struct.unpack_from("<II", src)
        attrs = np.frombuffer(src, POINT, count=count, offset=8)
        shape = np.fromfile(OUT / "unfold.bin", AIRSTREAM)
        assert len(shape) == count
        region = attrs["type"] // 1024
        kind = attrs["type"] % 32
        chosen = np.arange(count) % 63 == 0
        chosen |= (kind == 21) | (kind == 5)
        chosen |= (region == 3) & (attrs["along"] > 121) & (np.arange(count) % 3 == 0)
        chosen |= (region == 2) & (attrs["along"] > 123)
        chosen |= (region == 4) & (np.arange(count) % 8 == 0)
        chosen |= attrs["where"][:, 0] > 10500
        chosen |= (kind == 11) & (np.arange(count) % 6 == 0)
        if collar:
            chosen = (attrs["type"] == 0) | (
                (attrs["type"] == 3) & (attrs["along"] == 0)
            )
            self.skin = kind[chosen] == 0
            self.rest = attrs["where"][chosen] * (0.545 / 28000)
        self.ground = (region[chosen] == 4) & (attrs["flex"][chosen, 1] == 0)
        self.eye = kind[chosen] == 5
        self.ice = kind[chosen] == 21
        self.toes = kind[chosen] == 28
        self.tip = (kind[chosen] == 11) & (attrs["where"][chosen, 0] > 10225)
        self.fingers = kind[chosen] == 18
        self.wings = region[chosen] == 3
        self.tail = region[chosen] == 2
        super().__init__(ctx, attrs[chosen], shape[chosen])


def margin(p):
    return np.stack([p[:, 0], 1 - p[:, 0], p[:, 1], 1 - p[:, 1]], axis=1).min(axis=0)


ASPECTS = [
    (960, 1920),
    (1080, 1920),
    (3840, 4320),
    (1280, 1024),
    (1360, 1024),
    (1500, 1050),
    (1920, 1200),
    (1920, 1080),
    (5120, 2160),
    (7680, 2160),
    (11520, 2160),
]
CHECKS = [
    -7.93,
    -6.12,
    -5.0,
    -3.41,
    -1.26,
    -0.62,
    -0.43,
    -0.316,
    -0.215,
    -0.123,
    -0.06,
    0.0,
    0.046,
    0.086,
    0.11,
    0.162,
    0.221,
    0.276,
    0.328,
    0.38,
    0.416,
    0.459,
    0.58,
    0.64,
    0.696,
    0.745,
    0.811,
    0.86,
    0.954,
    1.116,
    1.182,
    1.232,
    1.38,
    1.511,
    1.647,
    1.882,
    2.062,
    2.37,
    2.72,
    3.12,
    3.67,
    4.42,
    6.4,
]


def run(test, source, locked, seeds):
    margin_min = np.ones(5)
    error = np.zeros(3)
    for seed in seeds:
        marker = None
        seated = []
        for q in CHECKS:
            shot = source.fetch(q + 18.4, 691, "roost", seed, locked=locked)
            pts, xyz = test.project(shot)
            foot = xyz[test.ground] + shot["vigil"]["uCentre"][:3]
            if marker is None:
                marker = foot
            if q <= 0:
                error = np.maximum(error, abs(marker - foot).max(axis=0))
            if q < 0:
                margin_min[0] = min(margin_min[0], margin(pts).min())
            if 0.0 <= q < 0.212:
                margin_min[1] = min(margin_min[1], margin(pts).min())
            in_view = (pts[:, 0] < 1) & (pts[:, 0] > 0)
            if in_view.any() and q > 0:
                limit = margin(pts[in_view])[2:].min()
                i = 2 if q < 0.566 else 3 if q < 1 else 4
                margin_min[i] = min(margin_min[i], limit)
            if q < -0.62:
                eye = pts[test.eye].mean(axis=0)
                seated.append((eye, pts[test.ice].mean(axis=0)))
        assert pts[:, 0].min() > 1.0
        visible = np.stack(seated)
        assert visible.min() > 0.045 and visible.max() < 0.96
        if source.size == (7680, 2160):
            assert np.abs(visible[:, 0, 0] - 0.5).min() > 0.073
    return margin_min, error


def main():
    source = Scope(320, 180)
    try:
        test = Screen(source.ctx)
        for size in ASPECTS:
            source.size = size
            for locked in (False, True):
                m, error = run(
                    test,
                    source,
                    locked,
                    [9801, 1, 3, 5, 7, 11, 19, 36, 61, 72, 123, 382, 913, 7431, 86287],
                )
                print(
                    size,
                    "locked" if locked else "moving",
                    m.round(3),
                    error.round(6),
                    flush=True,
                )
                assert m.min() > 0.01, (size, locked, m)
                assert error.max() < 0.00001
    finally:
        source.close()


if __name__ == "__main__":
    main()
