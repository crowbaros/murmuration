import argparse
import struct
import sys
from pathlib import Path

import moderngl as gl
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spruce import Canopy, drafts
from topography import Field, card, curve, normal

OUT = drafts / "river"

BANKS = [
    (
        -1,
        [
            (-210, 73, -6, 0.37),
            (-198, 54, 4.3, 0.42),
            (-181, 27, 10.4, 0.52),
            (-158, 18, 19, 0.68),
            (-149, 16, 24, 0.86),
            (-143, 12.4, 22, 0.91),
            (-138, 12.9, 18.9, 0.89),
            (-126, 20, 12.7, 0.76),
            (-117, 28, 10.6, 0.76),
            (-110, 34, 7.8, 0.69),
            (-102, 45, -2.1, 0.71),
            (-95, 46, -6, 0.76),
        ],
    ),
    (
        1,
        [
            (-183, 74, -6, 0.47),
            (-171, 60, 6, 0.47),
            (-153, 44, 13.6, 0.49),
            (-139, 39, 22, 0.67),
            (-123, 27, 25.6, 0.61),
            (-117, 25, 28.3, 0.78),
            (-105, 14, 33.1, 0.87),
            (-98, 10, 30.6, 0.86),
            (-95, 9.1, 26, 0.91),
            (-88, 8.7, 25, 0.83),
            (-79, 11.7, 18.4, 0.73),
            (-64, 28, 16.5, 0.57),
            (-57, 30, 14.2, 0.66),
            (-38, 49, -2.1, 0.47),
            (-32, 57, -6, 0.37),
        ],
    ),
    (
        -1,
        [
            (-101, 51, -5, 0.5),
            (-89, 38, 4, 0.34),
            (-76, 21.2, 12, 0.46),
            (-66, 16.1, 13.6, 0.46),
            (-56, 12.1, 14.9, 0.68),
            (-43, 10.4, 9.7, 0.58),
            (-33, 19.5, 5, 0.48),
            (-21, 24.7, 7, 0.4),
            (-13, 35, -1.7, 0.4),
            (-6, 45, -6, 0.36),
        ],
    ),
    (
        1,
        [
            (-59, 52, -5, 0.47),
            (-51, 36, 3.1, 0.34),
            (-43, 26, 5.8, 0.51),
            (-27, 20, 7, 0.47),
            (-19, 20.5, 5.5, 0.49),
            (-10, 29, 1.7, 0.44),
            (-6, 38, -5, 0.37),
        ],
    ),
]


def sample(keys, u, col):
    return card(u, [(p[0], p[col]) for p in keys])


def unit(a):
    return a / np.maximum(1.0e-9, np.linalg.norm(a, axis=-1, keepdims=True))


def soundings(index):
    sign, keys = BANKS[index]
    field = Field(55183 + index * 317)
    columns = round((keys[-1][0] - keys[0][0]) * 5.1)
    rows = [181, 201, 142, 84][index]
    y, v = np.meshgrid(
        np.linspace(keys[0][0], keys[-1][0], columns, dtype="f"),
        np.linspace(0, 1, rows, dtype="f"),
    )
    inner = sample(keys, y, 1)
    height = sample(keys, y, 2)
    incline = sample(keys, y, 3)
    width = np.sqrt(np.maximum(height, 3.0))
    z = card(
        v, [(0, -3.1), (0.042, -0.01), (0.16, 1.0), (0.38, 1.8), (0.73, 1.2), (1, -7.0)]
    )
    shelf = card(
        v,
        [
            (0, 0.0),
            (0.045, 0.011),
            (0.179, 0.211),
            (0.439, 0.812),
            (0.59, 1.0),
            (0.72, 0.91),
            (0.83, 0.68),
            (1, -0.11),
        ],
    )
    z += shelf * height
    d = card(
        v,
        [
            (0, -0.11),
            (0.08, 0.067),
            (0.23, 0.173),
            (0.4, 0.446),
            (0.56, 0.826),
            (0.74, 1.64),
            (1, 2.1),
        ],
    )
    ledge = np.minimum(0.97, 1.81 * d)
    thickness = 6.0 + width * 3.42
    x = inner + thickness * d * (1.61 - 0.81 * incline) - incline * 4.57 * ledge
    x += 0.881 * field.fbm(y, v * 31.0, 8.1, 4, 1.61, 0.19)
    x += 0.913 * field.fbm(y, v * 31.0, 10.9, 3, 2.1, -0.81)
    z += 0.449 * field.fbm(y, v * 44.0, 7.6, 4, 1.7, 1.07) + 0.51 * field.fbm(
        y, v * 36.0, 13.0, 3
    )
    u = y + 0.21 * z + 0.364 * field.fbm(y, z, 7.0, 4, 0.79, 1.248)
    g = z + x * 0.159
    rock = field.fbm(u, g, 3.81, 4, 3.7, 0.148)
    fracture = field.fbm(y - 0.473 * z, z + 1.14 * x, 2.44, 4, 2.6, -0.089)
    step = field.fbm(u, g, 3.4, 4, 0.61, 0.428)
    split = field.fbm(u + z * 0.21, z, 1.14, 3, 3.42, 0.141)
    strata = field.fbm(u + 1.15 * x, g, 3.1, 4, 0.31, 0.391)
    face = 0.49 * rock + 0.447 * np.tanh(4.771 * rock)
    face += 0.34 * fracture + 0.417 * np.tanh(4.66 * fracture)
    face += 0.221 * np.clip(split * 1.72, -1.0, 1.0) + 0.161 * abs(split)
    recess = 0.93 * np.exp(-6.37 * abs(rock + 0.31)) + 0.684 * np.exp(
        -5.2 * abs(fracture)
    )
    fracture = face + recess + 0.39 * np.tanh(3.2 * strata)
    base = curve(0, 4.0, height) * curve(0.63, 0.329, v)
    x += (1.21 * base + 0.12) * fracture
    x += 0.113 * field.fbm(y, z, 1.31, 4, 2.57, 0.381)
    y += base * (0.172 * face - 0.293 * step) + 0.317 * field.fbm(u, g, 4.73, 3, 1.692)
    z += (
        0.433 * step + 0.16 * strata + 0.178 * face + 0.113 * np.tanh(strata * 5.7)
    ) * (0.41 + 0.59 * base)
    z += 0.158 * field.fbm(u, x, 2.27, 4, 0.41) + 0.091 * field.fbm(y, g, 1.27, 3, 2.7)
    z -= 4.6 * curve(1.24, -3.0, height)
    x = np.maximum(x, inner * 0.54 + 1.1)
    p = np.float32(np.stack([sign * x, y, z], axis=-1))
    n = -sign * normal(p)
    soil = field.fbm(u, z * 0.23 + x * 0.87, 6.2, 5, 0.71, 0.533)
    rockfall = curve(0.066, 0.847, n[:, :, 2]) * curve(-0.017, 2.2, z)
    grain = np.clip(0.52 + 0.133 * strata + 0.12 * split - 0.18 * recess, 0.01, 0.99)
    moss = np.clip(
        0.28 + 0.48 * rockfall - 0.19 * recess + 0.139 * soil, 0.0, 1.0
    ) * curve(0.1, 2.0, z)
    m = np.arange(len(y.ravel()), dtype="u4").reshape(y.shape)
    a, b, c, d = m[:-1, :-1], m[:-1, 1:], m[1:, :-1], m[1:, 1:]
    forward = np.sum((p[:-1, :-1] - p[1:, 1:]) ** 2, axis=2) < np.sum(
        (p[:-1, 1:] - p[1:, :-1]) ** 2, axis=2
    )
    f = np.where(
        forward[..., None],
        np.stack([a, b, d, d, c, a], axis=2),
        np.stack([a, b, c, b, d, c], axis=2),
    ).reshape(-1, 3)
    f = f[np.max(z.ravel()[f], axis=1) > -0.32]
    used, inv = np.unique(f.ravel(), return_inverse=True)
    p = p.reshape(-1, 3)[used]
    n = n.reshape(-1, 3)[used]
    return (
        p,
        n,
        grain.ravel()[used],
        moss.ravel()[used],
        inv.astype("<u4").reshape(-1, 3),
    )


def landscape():
    parts = []
    offset = 0
    for i in range(len(BANKS)):
        p, n, grain, moss, f = soundings(i)
        parts.append((p, n, grain, moss, f + offset))
        offset += len(p)
    return [np.concatenate(a, axis=0) for a in zip(*parts, strict=True)]


def planting(p, n, moss):
    gen = np.random.default_rng(12667)
    r = gen.uniform
    candidate = np.flatnonzero((p[:, 2] > 1.1) & (n[:, 2] > 0.587) & (moss > 0.27))
    taste = moss[candidate] ** 1.84 * (0.7 + 0.3 * n[candidate, 2])
    field = Field(729)
    count = round(1583 * 1.7)
    indexes = gen.choice(candidate, size=count, replace=False, p=taste / taste.sum())
    strikes = field.fbm(
        p[indexes, 0, None], p[indexes, 1, None], 12.8, 4, 1.041, 0.293
    ).ravel()
    roots = np.zeros((count, 4), "f")
    size = 0
    for j, shelter in zip(indexes, strikes, strict=True):
        root = p[j]
        z = root[2]
        mature = r() < 0.41 + 0.18 * shelter
        h = (r(4.8, 11.3) if mature else r(1.1, 5.9)) * np.clip(
            0.912 + 0.14 * shelter, 0.53, 1.24
        )
        h *= min(1.0, 0.32 + 0.13 * z)
        if z < 2.4 and r() < 0.64:
            continue
        if r() > 0.87 + shelter * 0.242:
            continue
        distances = np.sum((roots[:size, :2] - root[:2]) ** 2, axis=1)
        if np.any(distances < (0.296 + 0.107 * h + 0.112 * roots[:size, 3]) ** 2):
            continue
        roots[size, :3] = root
        roots[size, 2] -= 0.067
        roots[size, 3] = h
        size += 1
    roots = roots[:size]
    roots = roots[np.argsort(-roots[:, 1])]
    angle = r(0, np.pi * 2, size)
    age = r(0.753, 1.17, size)
    parameters = np.stack(
        [np.cos(angle), np.sin(angle), age, r(0.001, 0.999, size)], axis=1
    )
    return roots, parameters


def forest_shadow(roots, scales):
    sides = 7
    spin = 2 * np.pi * np.arange(sides) / sides
    profile = np.stack([np.cos(spin), np.sin(spin), np.zeros_like(spin)], axis=1)
    radius = np.array([0.024, 0.108, 0.121, 0.081, 0.012])
    rise = np.array([0.074, 0.194, 0.415, 0.697, 0.986])
    rings = profile[None] * radius[:, None, None]
    rings[:, :, 2] = rise[:, None]
    p = rings.reshape(1, -1, 3) * roots[:, None, 3:]
    p[:, :, :2] *= scales[:, None, 2:3]
    p += roots[:, None, :3]
    grid = np.arange(len(roots) * rings.shape[0] * sides).reshape(len(roots), -1, sides)
    base = grid[:, :-1]
    left = np.roll(base, 1, axis=2)
    f = np.stack([base, left, base + sides, base + sides, left, left + sides], axis=3)
    return np.float32(p.reshape(-1, 3)), np.uint32(f.reshape(-1, 3))


LIGHT = """
#version 430
layout(local_size_x=256) in;
uniform sampler2D depth;
uniform mat3 frame;
uniform vec3 beam;
struct Sample{
    vec4 p;
    vec4 n;
    vec4 flux;
    vec4 count;
};
layout(std430,binding=0)buffer Output {Sample vertices[];};
void main(){
    uint i=gl_GlobalInvocationID.x;
    if(i>=vertices.length())return;
    vec3 p=vertices[i].p.xyz;
    vec3 n=vertices[i].n.xyz;
    float angle = max(dot(n,beam),.0);
    if(angle<.0001)return;
    vec3 q=.5+.5* (frame*(p+.079*n+.14*beam));
    float distance=textureLod(depth,q.xy,0.).r;
    float occlusion=smoothstep(.0,.13,(q.z-distance)*310.);
    float close=1.-.76*smoothstep(.37,8.,(q.z-distance)*310.);
    float sky = .16 + .84*max(beam.z,.0);
    vec3 lights=vec3(dot(beam,normalize(vec3(-1.,.69,.23))),
                     dot(beam,normalize(vec3(.03,1.,.192))),
                     dot(beam,normalize(vec3(.88,.73,.396))));
    vec3 focus=pow(max(lights,vec3(.0)),vec3(9.));
    vec4 weight=vec4(sky,.007+focus)*angle;
    vertices[i].flux+=weight*(1.-occlusion*vec4(.626+.374*close,1.,1.,1.));
    vertices[i].count+=weight;
}
"""


def shelter(p, n, f, roots, parameters, passes=176, size=4096):
    points, faces = forest_shadow(roots, parameters)
    centre = np.float32([0.0, -104.0, 16.0])
    return skylight(p - centre, n, f, points - centre, faces, passes, size)


def skylight(location, n, f, shade, faces, passes, size):
    from visibility import FRAGMENT, VERTEX

    ctx = gl.create_standalone_context(backend="egl", require=430)
    depth = ctx.depth_texture((size, size))
    depth.compare_func = ""
    depth.filter = (gl.NEAREST, gl.NEAREST)
    target = ctx.framebuffer(depth_attachment=depth)
    program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    measure = ctx.compute_shader(LIGHT)
    record = np.zeros((len(location), 16), "f")
    record[:, :3] = location
    record[:, 4:7] = n
    data = ctx.buffer(record)
    data.bind_to_storage_buffer(0)
    mesh = ctx.buffer(np.vstack([location, shade]))
    joints = ctx.buffer(np.vstack([f, faces + np.uint32(len(location))]))
    surface = ctx.vertex_array(program, [(mesh, "3f", "position")], joints)
    target.use()
    depth.use(0)
    measure["depth"] = 0
    ctx.enable(gl.DEPTH_TEST)
    for i in range(passes):
        z = 1.0 - 1.46 * (i + 0.5) / passes
        theta = np.pi * (3.0 - np.sqrt(5.0)) * i
        beam = np.array(
            [
                np.sin(theta) * np.sqrt(1.0 - z * z),
                np.cos(theta) * np.sqrt(1.0 - z * z),
                z,
            ]
        )
        right = unit(np.cross(beam, [0.0, 0.0, 1.0]))
        up = np.cross(right, beam)
        frame = np.stack([right, up, -beam]) / 155.0
        for prog in [program, measure]:
            prog["frame"].write(np.float32(frame.T).tobytes())
        target.clear(depth=1.0)
        surface.render(gl.TRIANGLES)
        measure["beam"] = tuple(beam)
        measure.run(group_x=(len(location) + 255) // 256)
        ctx.memory_barrier()
        if i % 8 == 7:
            ctx.finish()
    values = np.frombuffer(data.read(), dtype="<f4").reshape(-1, 16)
    ambient = np.divide(
        values[:, 8:12],
        values[:, 12:],
        out=np.zeros_like(values[:, 8:12]),
        where=values[:, 12:] > 1.0e-9,
    )
    assert np.isfinite(ambient).all()
    assert 0 <= ambient.min() and ambient.max() <= 1.00001
    print("Exposed", np.percentile(ambient, [5, 50, 95], axis=0).round(3), flush=True)
    assert ctx.error == "GL_NO_ERROR"
    ctx.release()
    return ambient


def coast_data(p, n, grain, moss, ambient, f):
    vertices = np.zeros((len(p), 16), "u1")
    assert abs(p).max() < 255.9
    location = vertices[:, :8].view("<i2")
    location[:, :3] = np.rint(p * 128.0)
    location[:, 3] = np.rint(grain * 16384.0)
    vertices[:, 8:11] = np.rint(n * 127).astype("i1").view("u1")
    vertices[:, 11] = np.rint(moss * 127)
    vertices[:, 12:16] = np.rint(ambient * 255.0)
    return (
        struct.pack("<II", len(p), f.size) + vertices.tobytes() + np.uint32(f).tobytes()
    )


class Boughs(Canopy):
    def pole(self, centers, radii, sides, col):
        self.limb = centers
        self.first = True
        stem = len(centers) > 6
        if stem:
            super().pole(
                centers[::3] + [centers[-1]], radii[::3].tolist() + [radii[-1]], 6, col
            )
            self.color = [[-1.0, -1.0, col, 0.0] for _ in self.vert]
            self.extent = [0.0] * len(self.vert)

    def spray(self, b, stem, up, f, c, w, r, small=False):
        if not self.first:
            return
        self.first = False
        start, tip = self.limb[0], self.limb[-1]
        axis = tip - start
        length = np.linalg.norm(axis)
        direction = axis / length
        side = unit(
            np.cross(
                direction,
                [0.0, 0.0, 1.0] if abs(direction[2]) < 0.89 else [1.0, 0.0, 0.0],
            )
        )
        lift = np.cross(direction, side)
        phase = r.uniform(-0.51, 0.42)
        for i in range(2):
            angle = phase + i * np.pi / 2
            width = length * r.uniform(0.368, 0.546)
            normal = side * np.cos(angle) + lift * np.sin(angle)
            face = np.cross(direction, normal)
            if face[2] < 0:
                face *= -1
            azimuth = round(np.arctan2(face[1], face[0]) * 128 / np.pi) % 256
            plane = (azimuth + 256 * round(127 * face[2])) / 16384
            footprint = np.sqrt(length * 2.6 * width)
            index = len(self.vert)
            tile = int(r.integers(4))
            for a, t in [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)]:
                self.vert.append(
                    start + axis * (1.3 * t - 0.039) + normal * (a * 2.0 - 1) * width
                )
                self.color.append(
                    [(tile % 2 + a) * 0.5, (tile // 2 + t) * 0.5, c, plane]
                )
                self.extent.append(footprint)
            self.faces.extend(
                [(index, index + 1, index + 2), (index + 1, index + 3, index + 2)]
            )


def planting_data(roots, parameters):
    data = []
    for i in range(5):
        tree = Boughs(27627 + i * 163)
        tree.spire(True, i % 4)
        vertices = np.zeros((len(tree.vert), 8), dtype="<i2")
        vertices[:, :3] = np.rint(np.array(tree.vert) * 24000)
        vertices[:, 3] = np.rint(np.array(tree.extent) * 24000)
        vertices[:, 4:] = np.rint(np.array(tree.color) * 16384)
        chosen = np.arange(i, len(roots), 5)
        instances = np.empty((len(chosen), 8), dtype="<i2")
        instances[:, :4] = np.rint(roots[chosen] * 128)
        instances[:, 4:] = np.rint(parameters[chosen] * 16384)
        indices = np.array(tree.faces, dtype="<u2")
        data.append(struct.pack("<III", len(vertices), len(chosen), indices.size))
        data.extend((vertices.tobytes(), instances.tobytes(), indices.tobytes()))
    return b"".join(data)


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--samples", type=int, default=176)
    settings = args.parse_args()
    p, n, grain, moss, f = landscape()
    roots, properties = planting(p, n, moss)
    print(
        "Narrows",
        len(p),
        "points",
        len(f),
        "triangles",
        len(roots),
        "trees",
        flush=True,
    )
    ambient = shelter(p, n, f, roots, properties, settings.samples)
    out = coast_data(p, n, grain, moss, ambient, f)
    forest = planting_data(roots, properties)
    (OUT / "narrows.bin").write_bytes(out)
    (OUT / "stands.bin").write_bytes(forest)
    print(len(out), len(forest), flush=True)


if __name__ == "__main__":
    main()
