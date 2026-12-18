import moderngl as gl
import numpy as np

from scope import Scope, shader


class Courses:
    def __init__(self, camera):
        self.camera = camera
        ctx = camera.ctx
        source = shader("birds.vert").split("#ifdef PENUMBRA", 1)[0]
        head, body = source.rsplit("void main()", 1)
        self.program = ctx.program(
            vertex_shader=head
            + "out vec3 position; out vec2 projected; void main()"
            + body
            + """
            position = absolutePosition;
            projected = p.y < .3 ? vec2(-1.) : cameraAt(project(p));
            gl_Position = vec4(projected, .0, 1.);
        }""",
            varyings=["position", "projected"],
        )
        self.array = ctx.vertex_array(self.program, [camera.stream])
        self.output = ctx.buffer(reserve=20 * 38170)
        camera.back.use()

    def points(self, frame, group):
        count = group["number"]
        self.camera.tune(self.program, {**frame["common"], **group})
        self.array.transform(self.output, mode=gl.POINTS, vertices=1, instances=count)
        return np.frombuffer(self.output.read(20 * count), "f").reshape(count, 5)

    def sample(self, cue, seed, local, locked=False):
        moment, kind = {"passage": (691, 3), "eclipse": (7632, 5)}[cue]
        frame = self.camera.fetch(9.6 + local, moment, cue, seed, locked=locked)
        self.moon = frame["common"]["uMoon"]
        for group in frame["flocks"]:
            if group["uWind"][1] == kind and abs(group["uBand"][0] - local) < 0.001:
                yield group["uFlow"][3], self.points(frame, group)

    def speeds(self, cue, seed, times, locked):
        for t in times:
            before = dict(self.sample(cue, seed, t - 0.071, locked))
            for flow, p in self.sample(cue, seed, t + 0.071, locked):
                if flow not in before:
                    continue
                a = before[flow]
                assert np.isfinite(p).all() and np.isfinite(a).all()
                visible = np.all((p[:, 3:] > 0) & (p[:, 3:] < 1), axis=1)
                visible &= np.all((a[:, 3:] > 0) & (a[:, 3:] < 1), axis=1)
                if visible.any():
                    v = np.linalg.norm(
                        (p[visible, :3] - a[visible, :3]) / 0.142, axis=1
                    )
                    yield t, flow, v

    def reveal(self, cue, seed, locked):
        fractions = []
        for t in (-7.0, 0.8, 7.0):
            positions = dict(self.sample(cue, seed, t, locked))[0]
            screen = (positions[:, [0, 2]] - [0, 5.3]) * 2.85 / positions[:, 1:2]
            if cue == "passage":
                area = (screen - [-0.107, 0.238]) / [0.196, 0.14]
            else:
                x, y, _, radius = self.moon
                area = (screen - [x, 0.786 - y]) / (0.85 * radius)
            fractions.append(np.mean(np.linalg.norm(area, axis=1) < 1))
        before, middle, after = fractions
        if cue == "passage":
            assert before > 0.1 and middle < 0.04, (seed, fractions)
            for t in (-44.99, 12.59):
                group = dict(self.sample(cue, seed, t, locked))[2]
                assert not np.any(
                    np.all((group[:, 3:] >= 0) & (group[:, 3:] <= 1), axis=1)
                )
        else:
            assert middle > 0.57 and max(before, after) < 0.03, (seed, fractions)


def main():
    camera = Scope(320, 180)
    try:
        test = Courses(camera)
        for cue in ("passage", "eclipse"):
            for size in ((1920, 1080), (1080, 1920), (11520, 2160)):
                camera.size = size
                peak, usual = 0.0, 0.0
                for seed in (12, 69, 82, 187, 243, 2234, 9801):
                    for locked in (True, False):
                        step = 0.5 if size[0] == 1920 else 1.0
                        for t, flow, v in test.speeds(
                            cue, seed, np.arange(-38.0, 39.0, step), locked
                        ):
                            peak = max(peak, v.max())
                            usual = max(usual, np.quantile(v, 0.95))
                            assert peak < 39 and usual < 30, (
                                cue,
                                seed,
                                t,
                                flow,
                                peak,
                                usual,
                            )
                        test.reveal(cue, seed, locked)
                print(
                    cue,
                    size,
                    "peak and highest p95 in m/s",
                    round(peak, 3),
                    round(usual, 3),
                    flush=True,
                )
                assert peak > 0
    finally:
        camera.close()


if __name__ == "__main__":
    main()
