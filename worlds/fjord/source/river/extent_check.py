import argparse

import moderngl as gl
import numpy as np

from scope import shader


def probe(ctx):
    vertex, cut, _ = shader("birds.vert").partition("void main()")
    assert cut and "flightExtent(" in vertex
    fragment, cut, _ = shader("birds.frag").partition(
        "vec2 p = windowAt(gl_FragCoord.xy);"
    )
    assert cut and "discard;" in fragment
    return ctx.program(
        vertex_shader=vertex
        + """
        in vec4 heading;
        in vec4 view;
        in vec3 movement;
        flat out vec4 bounds;
        void main() {
            vec3 forward = vec3(cos(heading.x) * cos(heading.y),
                                sin(heading.x) * cos(heading.y), sin(heading.y));
            vec3 side = vec3(-sin(heading.x), cos(heading.x), 0.);
            vec3 vertical = cross(forward, side);
            vec3 lateral = side * cos(heading.z) + vertical * sin(heading.z);
            vec3 axis = vertical * cos(heading.z) - side * sin(heading.z);
            forward.xz -= forward.y * view.xy;
            lateral.xz -= lateral.y * view.xy;
            axis.xz -= axis.y * view.xy;
            float size = movement.x;
            float stroke, wrist, fold;
            wingBeat(movement.y, movement.z, stroke, wrist, fold);
            wingA = vec4(spreadWing(lateral, axis, forward, -1., stroke, wrist, fold, size, false),
                         spreadWing(lateral, axis, forward, -1., stroke, wrist, fold, size, true));
            wingB = vec4(spreadWing(lateral, axis, forward, 1., stroke, wrist, fold, size, false),
                         spreadWing(lateral, axis, forward, 1., stroke, wrist, fold, size, true));
            spine = vec4(-.472 * forward.xz, .426 * forward.xz) * size;
            bill = vec4(.094 * lateral.xz, .095 * axis.xz) * size;
            wingA.xy += spine.zw * .048;
            wingB.xy += spine.zw * .048;
            wingA.zw -= spine.zw * .113;
            wingB.zw -= spine.zw * .113;
            float air = abs(dot(axis, vec3(0., 1., .159)));
            joint = vec4(size, air, 0., movement.z);
            bounds = vec4(flightExtent(vec2(-1.), size, air, spine, bill, wingA, wingB),
                          flightExtent(vec2(1.), size, air, spine, bill, wingA, wingB));
            vec2 tile = vec2(gl_InstanceID % 16, gl_InstanceID / 16);
            vec2 edge = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.;
            sampleOffset = edge * (1.47 * size + 1.23);
            vec2 xy = (tile + .5) * 128. + view.zw + sampleOffset;
            gl_Position = vec4(xy / 1024. - 1., .0, 1.);
        }
        """,
        fragment_shader=fragment.replace(
            "void main()", "flat in vec4 bounds;\nvoid main()"
        )
        + """
            bool missed = any(greaterThan(vec4(-sampleOffset, sampleOffset), bounds));
            result = vec4(1., float(missed), .0, 1.);
        }
        """,
    )


def check(ctx, stress):
    program = probe(ctx)
    count = 256
    data = np.zeros((count, 11), dtype="f4")
    field = ctx.buffer(data)
    source = ctx.vertex_array(
        program, [(field, "4f 4f 3f /i", "heading", "view", "movement")]
    )
    fb = ctx.simple_framebuffer((2048, 2048), components=2)
    fb.use()
    total = 0
    sizes = [0.25, 2, 3.49, 3.5, 4.7, 5.99, 6, 8, 8.01, 12, 16.99, 17, 26, 40]
    if stress:
        sizes.append(41.5)
    seeds = range(580, 596) if stress else [37523]
    for seed in seeds:
        rng = np.random.default_rng(seed)
        data[:] = rng.uniform(-1, 1, data.shape)
        data[:, :3] *= [np.pi, 1.568 if stress else 1.39, 0.97]
        data[:, 4:6] *= [2.3, 1.9] if stress else [1.8, 1.25]
        data[:, 6:8] *= 0.5
        data[:, 9] *= np.pi
        drive, swing = (0.410, 0.408) if stress else (0.462, 0.35)
        data[:, 10] = drive + swing * data[:, 10]
        for size in sizes:
            data[:, 8] = size
            field.write(data)
            fb.clear()
            source.render(gl.TRIANGLE_STRIP, vertices=4, instances=count)
            pixels = np.frombuffer(fb.read(components=2), "u1").reshape(-1, 2)
            missing = np.count_nonzero(pixels[:, 1])
            assert not missing, (seed, size, missing)
            covered = np.count_nonzero(pixels[:, 0])
            assert covered > 0
            total += covered
    print(len(seeds) * len(sizes) * count, "poses", total, "covered samples")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    context = gl.create_standalone_context(backend="egl", require=430)
    try:
        check(context, args.stress)
    finally:
        context.release()
