import struct

import moderngl as gl
import numpy as np
from feathers import OUT, POINT
from scope import Scope, shader


def shaft_lengths(p):
    line = p[:, :, :, 4, :]
    return np.linalg.norm(np.diff(line, axis=2), axis=-1).sum(axis=-1)


class Remiges:
    def __init__(self, ctx):
        program = ctx.program(vertex_shader=shader("witness.vert"), varyings=["toLens"])
        self.program = program
        f = (OUT / "witness.bin").read_bytes()
        n = struct.unpack_from("<I", f)[0]
        data = np.frombuffer(f, POINT, count=n, offset=8)
        tag = data["type"]
        order = (tag % 1024) // 32 - 1
        region = tag // 1024
        row = [*range(10, 23), *range(10)]
        flat = np.concatenate(
            [data[(region == wing) & (order == i)] for wing in [3, 4] for i in row]
        )
        self.dims = (2, 23, 42, 9, 3)
        self.count = len(flat)
        self.rest = shaft_lengths(flat["where"].reshape(self.dims) / 28000.0)
        self.va = ctx.vertex_array(
            program,
            [
                (
                    ctx.buffer(flat),
                    "4i2 4x 2i2 4i1 4i1",
                    "aLocation",
                    "aBarb",
                    "aBend",
                    "aSpread",
                )
            ],
        )
        self.buf = ctx.buffer(reserve=len(flat) * 12)
        self.fb = ctx.empty_framebuffer((4, 4))
        self.fb.use()

    def project(self, camera, bird):
        camera.tune(self.program, bird)
        self.va.transform(self.buf, mode=gl.POINTS, vertices=self.count)
        points = np.frombuffer(self.buf.read(), "f").reshape(self.dims)
        assert np.isfinite(points).all()
        return points


def measure(p, rest):
    edges = np.diff(p[:, :14, -1, 4], axis=1)
    gaps = np.linalg.norm(edges, axis=-1)
    turn = np.linalg.norm(np.diff(edges, axis=1), axis=-1)
    drift = np.abs(shaft_lengths(p) / rest - 1.0)
    return np.array([gaps.max() * 1000, turn.max() * 1000, drift.max() * 100])


def wrists():
    f = (OUT / "witness.bin").read_bytes()
    n = struct.unpack_from("<I", f)[0]
    data = np.frombuffer(f, POINT, count=n, offset=8)
    for wing in (3, 4):
        elbow = data[data["type"] == wing * 1024]["where"].astype(float) / 28000.0
        section = elbow[np.abs(elbow[:, 1]) == np.abs(elbow[:, 1]).max()]
        assert np.all(np.ptp(section, axis=0) < 0.0001)
        assert np.abs(section[:, 1]).max() < 0.635


def main():
    wrists()
    camera = Scope(384, 216)
    try:
        test = Remiges(camera.ctx)
        for view, base, times in [
            ("treeline", 1186, np.linspace(24.58, 25.37, 61)),
            ("alongside", 1150, np.linspace(9.29, 14.85, 183)),
            ("still", 691, np.linspace(8.3, 10.75, 72)),
        ]:
            values = []
            for t in times:
                shot = camera.fetch(t, base, view, 9801)
                role = 3 if view == "treeline" else 0
                birds = [b for b in shot["cast"] if b["uPassing"][0] == role]
                assert birds, (view, t)
                for bird in birds:
                    rest = test.rest * bird["uCentre"][3]
                    values.append(measure(test.project(camera, bird), rest))
            peak = np.max(values, axis=0)
            print(
                view,
                len(values),
                "peak tip spacing (mm), step change (mm), shaft length error (%)",
                peak.round(2),
            )
            assert peak[0] < 43 and peak[1] < 26 and peak[2] < 5.5, peak
    finally:
        camera.close()


if __name__ == "__main__":
    main()
