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

    def low_banks(self):
        # One crossing from each of the six ordinary flight patterns.
        # Follow the same individuals through the bottom of the turn.
        self.camera.size = (1920, 1080)
        crossings = [
            (383600, 44, 8053),
            (7632, 50, 7102),
            (383600, 312, 7663),
            (10776, 12, 19732),
            (37992, 12, 18916),
            (30048, 12, 21564),
        ]
        for style, (moment, second, count) in enumerate(crossings):
            for locked in (True, False):
                track = []
                for dt in np.arange(-0.5, 0.501, 1 / 16):
                    shot = self.camera.fetch(
                        second + dt, moment, locked=locked, natural=True
                    )
                    (group,) = [
                        b
                        for b in shot["flocks"]
                        if b["uWind"][1] == 0 and b["number"] == count
                    ]
                    assert group["uShape"][0] == style
                    track.append(self.points(shot, group))
                poses = np.stack(track)
                assert np.isfinite(poses).all()
                height = poses[:, :, 2]
                on_screen = np.all(
                    (poses[:, :, 3:] > 0) & (poses[:, :, 3:] < 1), axis=2
                )
                # Check every adjacent pair of rows as the camera moves.
                # Keep a substantial low flight so raising it out of the way
                # or thinning the flock cannot pass the test.
                peak = 0
                for p, visible in zip(poses, on_screen):
                    rows = ((1 - p[visible, 4]) * 1080).astype(int)
                    line = np.bincount(rows, minlength=1080)
                    peak = max(peak, (line[1:] + line[:-1]).max())
                low = np.count_nonzero((height < 24) & on_screen, axis=1).min()
                speed = np.abs(np.diff(height, axis=0)) * 16
                bend = np.abs(np.diff(height, n=2, axis=0)) * 16**2
                label = (moment, second, "shore" if locked else "moving")
                print(
                    "Low flight",
                    *label,
                    "peak",
                    peak,
                    "of",
                    count,
                    "low",
                    low,
                    "vertical speed and acceleration",
                    round(speed.max(), 2),
                    round(bend.max(), 2),
                    flush=True,
                )
                assert peak < 0.06 * count, label
                assert 5.9 < height.min() < 13 and low > 0.08 * count, label
                assert speed.max() < 25 and bend.max() < 30, label

    def passage_edge(self, seed, locked):
        # The far ring in The Passage follows its own course. Sample the
        # bottom of the ring between the two sides that curve up out of view.
        self.camera.size = (1920, 1080)
        axis = np.arange(10) - 4.5
        heights, bends, tails, low = [], [], [], []
        for local in np.arange(-1.5, 2.51, 0.125):
            group = dict(self.sample("passage", seed, local, locked))[0]
            heights.append(group[:, 2])
            visible = np.all((group[:, 3:] > 0) & (group[:, 3:] < 1), axis=1)
            low.append(np.count_nonzero(group[visible, 2] < 12))
            x = group[visible, 3] * 1920
            y = (1 - group[visible, 4]) * 1080
            strips = [y[(x >= i * 160) & (x < (i + 1) * 160)] for i in range(1, 11)]
            assert min(map(len, strips)) > 250
            # Use percentiles so a few stragglers cannot hide a hard edge.
            inner, edge = np.array([np.quantile(s, (0.95, 0.99)) for s in strips]).T
            tails.append(np.median(edge - inner))
            # A tilted straight line must also fail.
            slope = (axis @ edge) / (axis @ axis)
            bends.append(np.std(edge - axis * slope))
        bend, tail = np.median(bends), np.median(tails)
        acceleration = np.abs(np.diff(heights, n=2, axis=0)).max() * 8**2
        label = (seed, "shore" if locked else "moving")
        print(
            "Passage",
            *label,
            "contour and tail in pixels",
            round(bend, 2),
            round(tail, 2),
            "low birds",
            min(low),
            "vertical acceleration",
            round(acceleration, 2),
            flush=True,
        )
        assert bend > 12 and tail > 20, label
        assert np.min(heights) > 0.5 and min(low) > 1200, label
        assert acceleration < 16, label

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
        test.low_banks()
        for seed in (9801, 12):
            for locked in (False, True):
                test.passage_edge(seed, locked)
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
