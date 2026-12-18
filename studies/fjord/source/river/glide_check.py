import struct

import moderngl as gl
import numpy as np

from air_check import ASPECTS, margin
from feathers import OUT, POINT
from scope import Scope, shader


class Silhouette:
    def __init__(self, ctx):
        self.program = ctx.program(
            vertex_shader=shader("witness.vert"),
            varyings=["gl_Position", "dorsal", "toLens"],
        )
        src = (OUT / "witness.bin").read_bytes()
        n = struct.unpack_from("<I", src)[0]
        attrs = np.frombuffer(src, POINT, count=n, offset=8)
        kind = attrs["type"] % 32
        visible = (np.arange(n) % 191 == 0) | (kind == 5) | (kind == 21)
        visible |= np.isin(kind, [18, 20, 25]) & (attrs["along"] > 108)
        visible |= attrs["where"][:, 0] > 11200
        visible |= (kind == 23) & (np.arange(n) % 13 == 0)
        self.eye = (kind[visible] == 5) & (attrs["where"][visible, 1] < 0)
        self.bill = (kind[visible] == 11) & (attrs["where"][visible, 0] > 13200)
        self.ice = kind[visible] == 21
        self.parts = attrs["type"][visible]
        self.count = np.count_nonzero(visible)
        self.va = ctx.vertex_array(
            self.program,
            [
                (
                    ctx.buffer(attrs[visible].copy()),
                    "4i2 4x 2i2 4i1 4i1",
                    "aLocation",
                    "aBarb",
                    "aBend",
                    "aSpread",
                )
            ],
        )
        self.buffer = ctx.buffer(reserve=self.count * 32)
        self.fb = ctx.empty_framebuffer((8, 8))
        self.fb.use()

    def measure(self, source, frame, bird):
        source.tune(self.program, frame["common"])
        source.tune(self.program, bird)
        self.va.transform(self.buffer, mode=gl.POINTS, vertices=self.count)
        a = np.frombuffer(self.buffer.read(), "f").reshape(-1, 8)
        assert np.isfinite(a).all()
        self.depth = a[:, 3]
        assert self.depth.min() > 2.1
        self.positions = (
            np.array([0.0, 0.0, 5.3]) + frame["common"]["uTravel"][:3] - a[:, 5:8]
        )
        uv = a[:, :2] / a[:, 3:4] * [0.5, -0.5] + 0.5
        return (
            uv,
            uv[self.eye].mean(axis=0),
            uv[self.ice].mean(axis=0),
            a[self.ice, 4].mean(),
        )


def sample(source, test, seeds):
    minima = np.ones(4)
    closest = 1
    angle = 1
    worst = None
    for seed in seeds:
        for q in np.linspace(-2.5, 2.5, 81):
            shot = source.fetch(12 + q, 1150, "alongside", seed)
            [bird] = [b for b in shot["cast"] if b["uPassing"][0] == 0]
            pts, eye, ice, dorsal = test.measure(source, shot, bird)
            m = margin(pts)
            if m.min() < minima.min():
                worst = (seed, q)
            minima = np.minimum(minima, m)
            if abs(q) < 1.91:
                if source.size == (7680, 2160):
                    closest = min(closest, abs(eye[0] - 0.5), abs(ice[0] - 0.5))
                if source.size == (11520, 2160):
                    closest = min(closest, abs(eye[0] - 1 / 3), abs(eye[0] - 2 / 3))
                if source.size == (3840, 4320):
                    closest = min(closest, abs(eye[1] - 0.5), abs(ice[1] - 0.5))
            if abs(q) <= 0.125:
                angle = min(angle, float(dorsal))
    return minima, closest, angle, worst


def main():
    source = Scope(320, 180)
    problems = []
    try:
        test = Silhouette(source.ctx)
        for size in ASPECTS:
            source.size = size
            m, join, dorsal, worst = sample(
                source, test, [0, 1, 8, 13, 42, 82, 111, 704, 2682, 5268, 9801, 1203928]
            )
            print(size, m.round(3), round(join, 3), round(dorsal, 3), flush=True)
            if min(m.min(), join) < 0.026 or dorsal < 0.39:
                problems.append((size, *worst))
        assert not problems, problems
    finally:
        source.close()


if __name__ == "__main__":
    main()
