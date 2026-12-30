import moderngl as gl
import numpy as np
from air_check import ASPECTS
from scope import DRAFTS, Scope, shader


class Flight:
    def __init__(self, camera):
        self.camera = camera
        ctx = camera.ctx
        self.projection = ctx.program(
            vertex_shader=shader("birds.vert"),
            varyings=["gl_Position", "sampleOffset", "joint"],
        )
        self.array = ctx.vertex_array(
            self.projection,
            [camera.stream],
        )
        self.output = ctx.buffer(reserve=40 * 38170)
        camera.back.use()

    def flock(self, motif, seed, q, locked):
        camera = self.camera
        at = {"encounter": 18.8, "leviathan": 23.8}.get(motif, 9.6)
        shot = camera.fetch(at + q, 691, motif, seed, locked=locked)
        band = next(
            g
            for g in shot["flocks"]
            if g["uWind"][1] in (1, 2, 7) and abs(g["uBand"][0] - q) < 0.001
        )
        uv, depth = self.project(shot["common"], band)
        return uv, depth, shot["common"]["uWorld"]

    def project(self, common, band):
        camera = self.camera
        n = band["number"]
        uniforms = {**common, **band}
        if "uFlockView" in band:
            uniforms["uFlockView"] = [0, *band["uFlockView"][1:]]
        camera.tune(self.projection, uniforms)
        self.array.transform(self.output, mode=gl.POINTS, vertices=1, instances=n)
        data = np.frombuffer(self.output.read(40 * n), "f").reshape(n, 10)
        at_edge = data[:, 0] == 2.0
        uv = (data[:, :2] + 1) * 0.5 - np.where(
            at_edge[:, None], 0.0, data[:, 4:6]
        ) / np.float32(camera.size)
        assert np.isfinite(uv).all()
        return uv, np.where(at_edge, 0.0, data[:, 8])


def roll(test, atlas):
    test.camera.size = (1920, 1080)
    fins = atlas[:, 3] > 0.81
    tail = (abs(atlas[:, 3] - 0.43) < 0.01) & (abs(atlas[:, 2]) > 0.124)
    near = atlas[:, 2] < 0
    peak = 0.0
    envelope = 0.0
    for seed in (12, 69, 82, 2234, 9801):
        uv, depth, _ = test.flock("leviathan", seed, 0, True)
        span = np.median(depth[fins & ~near]) - np.median(depth[fins & near])
        lift = np.median(uv[tail & near, 1]) - np.median(uv[tail & ~near, 1])
        assert span > 34 and lift > 0.146, (seed, span, lift)
        for t in np.arange(-22.0, 26.0, 0.5):
            samples = []
            visible = np.ones(len(uv), bool)
            for dt in (-0.071, 0.071):
                p, y, view = test.flock("leviathan", seed, t + dt, True)
                visible &= np.all((p > 0) & (p < 1), axis=1)
                x = (p[:, 0] - 0.5) * view[2]
                z = 0.786 - (1 - p[:, 1])
                samples.append(np.column_stack([x * y / 2.85, y, z * y / 2.85]))
            if not visible.any():
                continue
            speed = (
                np.linalg.norm(samples[1][visible] - samples[0][visible], axis=1)
                / 0.142
            )
            peak = max(peak, speed.max())
            envelope = max(envelope, np.quantile(speed, 0.95))
    print(
        "Tracking through the breach in metres per second",
        round(peak, 3),
        round(envelope, 3),
        flush=True,
    )
    assert peak < 39 and envelope < 30


def main():
    camera = Scope(320, 180)
    margins = []
    try:
        check = Flight(camera)
        baked = np.fromfile(DRAFTS / "school.bin", "<i2").reshape(-1, 20)
        atlas = baked[:, 12:16] / 28672
        crow = baked[:, :4] / 28000
        face = (crow[:, 0] > 0.225) & (crow[:, 3] < 0.17)
        crow_seam = 1.0
        roll(check, atlas)
        seam = 1.0
        for size in [*ASPECTS, (1024, 1024)]:
            camera.size = size
            for name in ("encounter", "great", "plume", "leviathan"):
                frame = np.array([1.0, 1.0, 1.0, 1.0])
                for seed in (
                    [9801]
                    if name == "encounter"
                    else [
                        1,
                        3,
                        12,
                        34,
                        69,
                        82,
                        146,
                        150,
                        187,
                        243,
                        2234,
                        7621,
                        9801,
                        99491,
                    ]
                ):
                    for locked in (False, True):
                        reach = 1.09 if name in ("great", "encounter") else 0.95
                        for q in [-reach, -0.48, 0, 0.48, reach]:
                            p, _, _ = check.flock(name, seed, q, locked)
                            extent = np.concatenate([p.min(0), 1.0 - p.max(0)])
                            if name in ("great", "encounter") and size[0] in (
                                7680,
                                11520,
                            ):
                                for x in range(3840, size[0], 3840):
                                    crow_seam = min(
                                        crow_seam, abs(p[face, 0] - x / size[0]).min()
                                    )
                            if name == "leviathan":
                                extent = np.quantile(np.c_[p, 1 - p], 0.004, axis=0)
                                if size[0] in (7680, 11520):
                                    head = p[atlas[:, 0] > 0.221, 0]
                                    for x in range(3840, size[0], 3840):
                                        seam = min(
                                            seam,
                                            np.quantile(abs(head - x / size[0]), 0.006),
                                        )
                            frame = np.minimum(frame, extent)
                margins.append(frame)
                print(size, name, np.round(frame, 3), flush=True)
        print("Whale head clearance at panel edges", round(seam, 3), flush=True)
        print(
            "Great Crow head clearance at panel edges", round(crow_seam, 3), flush=True
        )
        assert crow_seam > 0.025
        assert seam > 0.025
        assert np.min(margins) > 0.035, np.min(margins)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
