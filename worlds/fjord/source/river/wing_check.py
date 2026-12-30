import struct

import moderngl as gl
import numpy as np
from feathers import OUT, POINT
from scope import Scope, shader


def shaft_lengths(p):
    line = p[:, :, :, 4, :]
    return np.linalg.norm(np.diff(line, axis=2), axis=-1).sum(axis=-1)


class Remiges:
    def __init__(self, ctx, tail=False):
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
        if tail:
            flat = np.concatenate(
                [data[(region == 2) & (order == k)] for k in range(12)]
            )
            self.dims = (1, 12, 42, 9, 3)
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


def bank_widths(camera, test):
    values = []
    for t in [115.36, 115.88, 116.32]:
        shot = camera.fetch(t, 1040, "narrows", 9801)
        (bird,) = [b for b in shot["cast"] if b["uPassing"][0] == 0]
        points = test.project(camera, bird)[:, 17:22, 26:36]
        height = shot["common"]["uWorld"][3]
        image = points[..., [0, 2]] / points[..., 1:2] * (2.85 * 1080 / height)
        tangent = np.diff(image[:, :, :, 4], axis=2)
        normal = tangent[..., ::-1] * [-1, 1]
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        blade = image[:, :, 1:, -1] - image[:, :, 1:, 0]
        chord = abs((normal * blade).sum(axis=3))
        values.append(chord.mean(axis=(1, 2)))
    narrow = np.min(values, axis=0)
    print(
        "Mean width of the outer primaries at 1080p through the low bank",
        narrow.round(2),
    )
    assert narrow.min() > 1.9, narrow


def overlap(points):
    wing = points[:, 3:12]
    image = wing[..., [0, 2]] / wing[..., 1:2]
    axes = image[:, :, 29, 4] - image[:, :, 18, 4]
    axis = axes[:, 1:] + axes[:, :-1]
    normal = axis[..., ::-1] * [-1, 1]
    spacing = np.diff(image[:, :, 26, 4], axis=1)
    normal /= (normal * spacing).sum(-1, keepdims=True)
    band = image[:, :, 27:34]

    def project(row):
        return (row * normal[:, :, None, None, :]).sum(-1)

    return project(band[:, :-1]).max(-1) - project(band[:, 1:]).min(-1)


def rectrices(camera):
    tail = Remiges(camera.ctx, True)
    feathers = Remiges(camera.ctx)
    for view, base, t in [
        ("crosswind", 1200, 58.0),
        ("alongside", 1150, 12.0),
        ("falls", 1080, 116.77),
    ]:
        shot = camera.fetch(t, base, view, 9801)
        (bird,) = [b for b in shot["cast"] if b["uPassing"][0] == 0]
        coverage = overlap(feathers.project(camera, bird))
        print(
            view,
            "minimum projected overlap between secondaries",
            round(coverage.min(), 3),
        )
        assert coverage.min() > 0.008
        size = bird["uCentre"][3]
        p = tail.project(camera, bird)
        span = np.linalg.norm(p[0, -1, -1, 4] - p[0, 0, -1, 4])
        print(view, "tail span through the turn (mm)", round(1000 * span, 1))
        assert 0.444 < span / size < 0.549, span
        gap = np.linalg.norm(np.diff(p[0, :, -1, 4], axis=0), axis=-1)
        assert gap.max() < 0.063 * size
        assert np.max(abs(shaft_lengths(p) / size / tail.rest - 1)) < 0.04


def main():
    wrists()
    camera = Scope(384, 216)
    try:
        test = Remiges(camera.ctx)
        bank_widths(camera, test)
        rectrices(camera)
        for view, base, times in [
            ("falls", 1080, np.linspace(116.35, 117.27, 46)),
            ("narrows", 1040, np.linspace(115.35, 117.25, 92)),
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
