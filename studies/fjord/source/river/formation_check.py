import moderngl as gl
import numpy as np
from air_check import ASPECTS
from scope import Scope, shader


class Flight:
    def __init__(self, camera):
        self.camera = camera
        ctx = camera.ctx
        self.projection = ctx.program(
            vertex_shader=shader("birds.vert"), varyings=["gl_Position", "sampleOffset"]
        )
        self.array = ctx.vertex_array(
            self.projection,
            [(camera.instances, "4f 4f 4f /i", "aSculpture", "aFirst", "aLast")],
        )
        self.output = ctx.buffer(reserve=24 * 38170)
        camera.back.use()

    def flock(self, motif, seed, q, locked):
        camera = self.camera
        at = 18.8 if motif == "encounter" else 9.6
        shot = camera.fetch(at + q, 691, motif, seed, locked=locked)
        band = next(
            g
            for g in shot["flocks"]
            if g["uWind"][1] in (1, 2) and abs(g["uBand"][0] - q) < 0.001
        )
        n = band["number"]
        camera.tune(self.projection, {**shot["common"], **band})
        self.array.transform(self.output, mode=gl.POINTS, vertices=1, instances=n)
        data = np.frombuffer(self.output.read(24 * n), "f").reshape(n, 6)
        at_edge = data[:, 0] == 2.0
        uv = (data[:, :2] + 1) * 0.5 - np.where(
            at_edge[:, None], 0.0, data[:, 4:6]
        ) / np.float32(camera.size)
        assert np.isfinite(uv).all()
        return uv


def main():
    camera = Scope(320, 180)
    margins = []
    try:
        check = Flight(camera)
        for size in ASPECTS:
            camera.size = size
            for name in ("encounter", "great", "plume"):
                frame = np.array([1.0, 1.0, 1.0, 1.0])
                for seed in (
                    [9801]
                    if name == "encounter"
                    else [1, 3, 12, 34, 69, 82, 2234, 7621, 9801, 99491]
                ):
                    for locked in (False, True):
                        for q in [-0.95, -0.48, 0, 0.48, 0.95]:
                            p = check.flock(name, seed, q, locked)
                            extent = np.concatenate([p.min(0), 1.0 - p.max(0)])
                            frame = np.minimum(frame, extent)
                margins.append(frame)
                print(size, name, np.round(frame, 3), flush=True)
        assert np.min(margins) > 0.035, np.min(margins)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
