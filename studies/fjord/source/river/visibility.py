import struct

import moderngl as gl
import numpy as np
from feathers import OUT, POINT

VERTEX = """
#version 430
layout(location=0) in vec3 position;
uniform mat3 frame;
void main(){
    gl_Position=vec4(frame*position,1.);
}
"""
FRAGMENT = """
#version 430
void main(){}
"""
SHADE = """
#version 430
layout(local_size_x=256) in;
uniform sampler2D light;
uniform mat3 frame;
uniform vec3 sun;
struct Point {
    vec4 position;
    vec4 normal;
    vec4 moments;
    vec4 normalization;
};
layout(std430,binding=0) buffer Points {
    Point vertices[];
};
void main(){
    uint k=gl_GlobalInvocationID.x;
    if(k>=vertices.length())return;
    vec3 n=vertices[k].normal.xyz;
    vec3 p=vertices[k].position.xyz;
    float depth=dot(n,sun);
    float bias=.000445+.0015*(1.-abs(depth));
    vec3 q=(frame*(p+bias*sun)+1.)*.5;
    float z=textureLod(light,q.xy,0.).x;
    float delta=(q.z-z)*2.60;
    float passed=1.-smoothstep(.0,.00075,delta);
    float contact=1.-smoothstep(.009,.054,delta);
    float cosine=max(.0,depth);
    float underside=max(0.,-depth);
    vec4 w=vec4(cosine,underside,cosine,underside);
    vec4 intensity=vec4(passed,passed,1.-(1.-passed)*contact,1.-(1.-passed)*contact);
    vertices[k].moments+=w*intensity;
    vertices[k].normalization+=w;
}
"""


def normalized(p):
    return p / np.linalg.norm(p)


def visibility(ctx, name, passes=128, size=3072):
    data = (OUT / (name + ".bin")).read_bytes()
    count, index = struct.unpack_from("<II", data)
    a = np.frombuffer(data, dtype=POINT, offset=8, count=count)
    coords = np.zeros((count, 16), "f")
    coords[:, :3] = a["where"] / 28000.0
    coords[:, 4:7] = a["normal"] / 127.0
    f = ctx.buffer(data[8 + count * POINT.itemsize :])
    assert f.size == index * 4
    v = ctx.buffer(coords[:, :3].copy())
    shadow = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    surface = ctx.vertex_array(shadow, [(v, "3f", "position")], f)
    measure = ctx.compute_shader(SHADE)
    buf = ctx.buffer(coords)
    buf.bind_to_storage_buffer(0)
    z = ctx.depth_texture((size, size))
    z.compare_func = ""
    z.filter = (gl.NEAREST, gl.NEAREST)
    target = ctx.framebuffer(depth_attachment=z)
    target.use()
    z.use(0)
    measure["light"] = 0
    ctx.enable(gl.DEPTH_TEST)
    for k in range(passes):
        u = 2 * (k + 0.5) / passes - 1
        phi = np.pi * (3 - np.sqrt(5)) * k
        dz = np.sqrt(1 - u * u)
        sun = np.array([dz * np.cos(phi), dz * np.sin(phi), u])
        right = normalized(np.cross(sun, [0, 0, 1]))
        up = np.cross(right, sun)
        frame = np.stack([right, up, -sun]) / 1.30
        for program in [shadow, measure]:
            program["frame"].write(np.float32(frame.T).tobytes())
        target.clear(depth=1.0)
        surface.render(gl.TRIANGLES)
        measure["sun"] = tuple(sun)
        measure.run(group_x=(count + 255) // 256)
        ctx.memory_barrier()
        if k % 8 == 7:
            ctx.finish()
    weights = np.frombuffer(buf.read(), dtype="f").reshape(count, 16)
    ao = np.divide(
        weights[:, 8:12],
        weights[:, 12:],
        out=np.ones_like(weights[:, 8:12]),
        where=weights[:, 12:] > 0.0,
    )
    assert np.isfinite(ao).all() and ao.min() >= 0 and ao.max() <= 1.00001
    print(
        name,
        "visible fractions",
        np.percentile(ao, [5, 33, 50, 66, 95], axis=0).round(3),
    )
    access = 0.65 * ao[:, :2] + 0.35 * ao[:, 2:]
    packed = np.uint8(np.rint(63 * access))
    assert np.abs(packed / 63 - access).max() <= 0.008
    packed.tofile(OUT / (name + ".ao"))
    assert ctx.error == "GL_NO_ERROR"
    target.release()
    z.release()
    surface.release()
    shadow.release()
    measure.release()
    v.release()
    f.release()
    buf.release()


if __name__ == "__main__":
    ctx = gl.create_standalone_context(backend="egl", require=430)
    visibility(ctx, "witness", 192, 4096)
    visibility(ctx, "outlier", 64, 2048)
    visibility(ctx, "roost", 192, 4096)
    ctx.release()
