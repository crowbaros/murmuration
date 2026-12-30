import moderngl as gl
import numpy as np

from feathers import FINISH, POINT
from scope import DRAFTS, shader
from scouts import scout


def geometry():
    vertices, indices = scout()
    packed = np.array([len(vertices), len(indices)], "<u4").tobytes()
    packed += vertices.tobytes() + indices.tobytes()
    assert (DRAFTS / "scouts.bin").read_bytes() == packed
    assert np.isfinite(vertices).all() and np.all(indices < len(vertices))
    assert set(indices) == set(range(len(vertices)))
    faces = vertices[indices.reshape(-1, 3), :3]
    sides = faces[:, 1:] - faces[:, :1]
    assert np.linalg.norm(np.cross(sides[:, 0], sides[:, 1]), axis=1).min() > 1e-9
    x, height, span, region, light = vertices.T
    assert set(region) == {-1, 0, 1}
    assert light.min() >= 0 and light.max() <= 1
    wings = vertices[region == 1]
    left = wings[wings[:, 2] < 0]
    right = wings[wings[:, 2] > 0]
    np.testing.assert_allclose(left * [1, 1, -1, 1, 1], right)
    assert x.max() > 0.48 and x.min() < -0.55
    assert height.max() > 0.11 and span.max() > 1.0
    return vertices


def eye_surfaces():
    raw = (DRAFTS / "outlier.bin").read_bytes()
    count, indices = map(int, np.frombuffer(raw, "<u4", 2))
    points = np.frombuffer(raw, POINT, count, offset=8)
    assert len(raw) == 8 + count * POINT.itemsize + indices * 4
    assert (DRAFTS / "outlier.ao").stat().st_size == count * 2
    for name in ("Brow", "Cornea", "Iris", "Orbital ring", "Waterline", "Lore", "Lid"):
        vertices = points["where"][points["type"] % 32 == FINISH.index(name)]
        for side in (-1, 1):
            eye = vertices[vertices[:, 1] * side > 0] / 28000
            assert len(eye) >= 30, (name, side)
            np.testing.assert_allclose(
                eye.mean(axis=0), [0.274, 0.071 * side, 0.069], atol=0.03
            )


def transform(ctx, vertices, samples):
    source = shader("birds.vert").replace(
        "#version 430", "#version 430\n#define SMALL_GROUP"
    )
    functions = source.split("void main()", 1)[0]
    program = ctx.program(
        vertex_shader=functions
        + """
        in vec3 variation;
        in vec4 flight;
        out vec3 posed;
        void main() {
            float driving = flight.z;
            float beat = flight.y;
            float stroke, wrist, fold;
            wingBeat(beat, driving, stroke, wrist, fold);
            posed = scoutPose(aVertex, aFeather.x, variation, flight.x, beat, driving, flight.w,
                              stroke, wrist, fold);
            gl_Position = vec4(posed, 1.);
        }""",
        varyings=["posed"],
    )
    array = ctx.vertex_array(
        program,
        [
            (ctx.buffer(vertices), "3f 2f", "aVertex", "aFeather"),
            (ctx.buffer(samples), "3f 4f /i", "variation", "flight"),
        ],
    )
    output = ctx.buffer(reserve=12 * len(vertices) * len(samples))
    ctx.empty_framebuffer((1, 1)).use()
    array.transform(
        output, mode=gl.POINTS, vertices=len(vertices), instances=len(samples)
    )
    return np.frombuffer(output.read(), "<f4").reshape(len(samples), len(vertices), 3)


def length(v):
    return np.linalg.norm(v, axis=-1)


def main():
    vertices = geometry()
    eye_surfaces()
    steps = 120
    times = np.arange(4 * steps + 1) / steps
    flights = []
    for h, bank in [
        ((0.1, 0.0, 0.4), -0.97),
        ((0.7, 0.48, 0.2), 0),
        ((0.53, 1.0, 0.87), 0.97),
    ]:
        for drive in (0.112, 0.816):
            beat = np.pi * 2 * (times * (2.73 + 1.21 * h[1]) + h[0]) + 0.58 * np.sin(
                2.71 * times + np.pi * 2 * h[2]
            )
            flights.extend(
                (*h, t, angle, drive, bank)
                for t, angle in zip(times, beat, strict=True)
            )
    ctx = gl.create_standalone_context(backend="egl", require=430)
    try:
        posed = transform(ctx, vertices, np.array(flights, "<f4"))
    finally:
        ctx.release()
    assert np.isfinite(posed).all()
    poses = posed.reshape(3, 2, len(times), len(vertices), 3)
    forward, _, span, region, _ = vertices.T
    head = (forward >= 0.26) & (region == 0)
    nose = forward.argmax()
    delta = posed[:, head] - posed[:, nose, None]
    np.testing.assert_allclose(
        length(delta),
        np.broadcast_to(
            length(vertices[head, :3] - vertices[nose, :3]), delta.shape[:-1]
        ),
        atol=1e-6,
    )
    roots = (region == 1) & (abs(span) < 0.04)
    middle = (region == 0) & (forward < 0.12)
    heave = posed[:, middle, 2].mean(axis=1) - vertices[middle, 1].mean()
    local = posed[:, roots].copy()
    local[:, :, 2] -= heave[:, None]
    np.testing.assert_allclose(
        local,
        np.broadcast_to(vertices[roots, :3][:, [0, 2, 1]], local.shape),
        atol=1e-6,
    )
    for side in (-1, 1):
        tip = (span * side).argmax()
        excursion = np.ptp(poses[:, :, :, tip, 2], axis=2)
        assert np.all(excursion[:, 0] < 0.35) and np.all(excursion[:, 1] > 1.3)
        assert (poses[:, :, :, tip, 1] * side).min() > 0.45
        assert length(poses[:, :, :, tip]).min() > 0.88
        wrist = np.argmin(length(vertices[:, :3] - [0.19, 0.056, 0.462 * side]))
        sweep = poses[:, :, :, wrist, 0] - poses[:, :, :, tip, 0]
        folds = np.ptp(sweep, axis=2)
        assert np.all(folds[:, 1] > 3 * folds[:, 0])
        reach = length(poses[:, :, :, tip] - poses[:, :, :, wrist])
        assert reach.min() > 0.55 and reach.max() < 0.68
    assert length(np.diff(poses, axis=2)).max() < 0.20
    assert length(np.diff(poses, n=2, axis=2)).max() < 0.05
    width = np.ptp(poses[:, :, :, region == -1, 1], axis=-1)
    assert np.all(width[[0, 2]] > width[1])
    assert np.all(width[:, 0] > width[:, 1])
    turn = np.ptp(poses[:, :, :, nose, 1], axis=2)
    assert turn.min() > 0.10 and turn.max() < 0.13
    print(len(vertices), "vertices", len(flights), "poses checked")


if __name__ == "__main__":
    main()
