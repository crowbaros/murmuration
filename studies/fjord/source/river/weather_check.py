import moderngl as gl
import numpy as np
from scope import Scope, shader


def crosswind(camera):
    ctx = camera.ctx
    object_shader = ctx.program(
        vertex_shader=shader("birds.vert"),
        varyings=["gl_Position", "sampleOffset", "joint"],
    )
    array = ctx.vertex_array(
        object_shader,
        [(camera.instances, "4f 4f 4f /i", "aSculpture", "aFirst", "aLast")],
    )
    probe = ctx.buffer(reserve=40 * 4096)
    camera.back.use()
    picture = camera.fetch(9.6, 691, "free", 871)
    band = next(
        g
        for g in picture["flocks"]
        if g["uWind"][1] == 0 and abs(g["uBand"][0]) < 0.001
    )
    common = picture["common"]

    def project(east):
        camera.tune(object_shader, {**common, **band, "uTravel": [east, 0.0, 0.0, 0.0]})
        array.transform(probe, mode=gl.POINTS, vertices=1, instances=4096)
        values = np.frombuffer(probe.read(), "f").reshape(4096, 10)
        visible = values[:, 0] != 2
        x = (0.5 * values[:, 0] - values[:, 4] / camera.size[0]) * common["uWorld"][2]
        return visible, x, values[:, 8]

    seen0, x0, d0 = project(0)
    seen1, x1, d1 = project(17)
    both = seen0 & seen1
    assert np.count_nonzero(both) > 900
    depth = d0[both]
    assert np.allclose(depth, d1[both])
    expected = 2.85 * 17 * np.maximum(0, 1 / depth - 1 / 2890)
    dx = (x0 - x1)[both]
    print("Flock parallax", np.percentile(dx, [5, 50, 95]).round(5), flush=True)
    np.testing.assert_allclose(dx, expected, atol=1.5e-6)


def boundaries(camera):
    channels = [
        ("uFront", range(4)),
        ("uVeil", range(4)),
        ("uAir", range(3)),
        ("uDrift", [3]),
        ("uLightSwell", range(4)),
        ("uShortSwell", range(4)),
        ("uComfort", [2, 3]),
    ]
    for time in [691, 1150, 5078, 7632, 18102]:
        picture = camera.fetch(0, time, None, 9801, locked=True)
        common = picture["common"]
        worst = 0
        for name, indices in channels:
            for index in indices:
                value = common[name][index]
                common[name][index] = 0.0
                camera.paint(picture, "quiet")
                a = camera.read()
                common[name][index] = 1.0
                camera.paint(picture, "quiet")
                b = camera.read()
                common[name][index] = value
                delta = np.abs(np.int16(a) - b)
                worst = max(worst, float(delta.mean()))
                assert delta.mean() < 0.005 and delta.max() < 6, (
                    time,
                    name,
                    index,
                    delta.mean(),
                    delta.max(),
                )
        print("Weather boundary", time, round(worst, 6), flush=True)


def main():
    camera = Scope(816, 459)
    try:
        boundaries(camera)
        crosswind(camera)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
