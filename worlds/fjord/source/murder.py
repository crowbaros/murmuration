from math import cos, pi, sin

import bpy
import numpy as np
import studio as st
import witness
from birds import far, midrange
from instancing import Tree
from kinetics import motion
from studio import DRAFTS, Graph, attr, group, mesh

N = 38170
M = 32


def pose(P, phi, amount):
    a = abs(P[:, 2])
    hinge = np.minimum(0.465, a)
    tip = np.maximum(a - 0.465, 0.0)
    rise = np.clip((cos(phi) + 0.25) / 1.15, 0, 1)
    theta = sin(phi) * amount + 0.112
    wrist = theta - 0.46 * amount * cos(phi + 0.21) - 0.124
    sweep = rise * rise * (3 - 2 * rise) * amount * 0.355
    dz = (
        sin(theta) * hinge
        + sin(wrist) * tip
        - tip**2 * amount * 0.435 * cos(phi - 0.35)
    )
    chord = cos(theta) * hinge + cos(wrist) * tip * cos(sweep)
    dx = 0.043 * a * cos(phi - 0.85) - sweep * tip
    wing = P[:, 3] > 0.5
    tail = (P[:, 4] > 0.86) & (P[:, 0] < -0.138)
    x = np.where(wing, P[:, 0] + dx, P[:, 0])
    y = np.where(wing, np.sign(P[:, 2]) * chord, P[:, 2])
    z = np.where(wing, P[:, 1] + dz, P[:, 1] - 0.054 * amount * sin(phi) * tail)
    z += 0.06 * amount * sin(phi + 3.32)
    return np.stack([x, y, z], axis=1)


def closebirds(col, library, m):
    p, idx = midrange()
    xyz = p[:, [0, 2, 1]].copy()
    wing = p[:, 3] > 0.5
    tail = (p[:, 4] > 0.86) & (p[:, 0] < -0.138) & ~wing
    X, Y, _Z = xyz.T
    smooth = witness.smooth
    routes = np.load(DRAFTS / "Turns.npz")["points"]
    for n, passage in enumerate((28.3, 30.8)):
        rig = witness.skeleton(library, f"Turn  •  {n + 1}")
        rig.location = (3.1 + n, 0, -7.1)
        ob = mesh(f"Stroke  •  {M * 3 + n:03d}", col, xyz, idx.reshape(-1, 3), m)
        ob.parent = rig
        mod = ob.modifiers.new("Wing, tail and head controls", "ARMATURE")
        mod.object = rig
        mod.use_deform_preserve_volume = True

        def assign(name, weights, ob=ob):
            g = ob.vertex_groups.new(name=name)
            a = np.rint(np.clip(weights, 0, 1) * 32).astype("i")
            for v in np.unique(a):
                if v:
                    g.add(np.flatnonzero(a == v).tolist(), float(v / 32), "REPLACE")

        cranial = smooth(X, 0.153, 0.24) * (~wing)
        d = abs(Y)
        arm = wing * smooth(d, 0.026, 0.134)
        assign("Body", 1.0 - cranial - tail - arm)
        assign("Head", cranial)
        assign("Tail", tail)
        for sign, side in [(-1, "R"), (1, "L")]:
            w = (Y * sign > 0) * wing
            elbow = smooth(d, 0.183, 0.34)
            wrist = smooth(d, 0.39, 0.53)
            tip = smooth(d, 0.641, 0.875)
            for bone, val in [
                ("Humerus.", arm - elbow),
                ("Ulna.", elbow - wrist),
                ("Hand.", wrist - tip),
                ("Primaries.", tip),
            ]:
                assign(bone + side, w * val)
        samples = routes[n].astype(float)
        vel = (samples[4:] - samples[:-4]) / 0.4
        forward = vel / np.linalg.norm(vel, axis=1)[:, None]
        accel = (samples[4:] + samples[:-4] - 2 * samples[2:-2]) / 0.04
        across = np.cross([0, 0, 1], forward)
        bank = np.arctan2(
            -np.sum(across * accel, axis=1), np.maximum(3, 9.81 + accel[:, 2])
        )
        frames = np.arange(0, st.END + 2, 0.5)
        sec = (frames - 1) / st.FPS
        q = sec - passage
        turn = np.interp(sec, (np.arange(len(bank)) - 10) * 0.1, bank)
        rotations, _, _ = motion(q, turn, n + 1)
        rotations["Head"] = np.column_stack(
            [
                -0.742 * turn,
                -0.04 + 0.051 * np.sin(q * 2.06),
                -0.131 * turn + 0.057 * np.sin(3.42 * q + n),
            ]
        )
        witness.posture(rig, rotations, frames)


def flights(col, library):
    g = Graph("Corvus corone  •  at distance", (0.008, 0.012, 0.022))
    m = g.end(
        g.out(
            "BsdfPrincipled",
            "Dark flight feathers",
            {
                "Base Color": (0.009, 0.013, 0.021),
                "Roughness": 0.612,
                "Specular IOR Level": 0.18,
                "Emission Color": (0.004, 0.007, 0.014),
                "Emission Strength": 1.0,
            },
        )
    )
    m.cycles.emission_sampling = "NONE"
    p, idx = far()
    for j, level in enumerate([0.22, 0.47, 0.826]):
        for k in range(M):
            bird = mesh(
                f"Stroke  •  {j * M + k:03d}",
                col,
                pose(p, k * (2 * pi / M), level),
                idx.reshape(-1, 3),
                m,
                False,
            )
            bird.location = (2 * j, k * 1.5, -6)

    closebirds(col, library, m)


def loadmotion(g, tex, time, slot):
    step = g.math("MULTIPLY", time, 10.0, title="10 positions per second")
    path = g.out("CombineXYZ", "Playhead", [0.0, g.math("DIVIDE", step, 4080.0), 0.0])
    uv = g.vec("ADD", slot, path, title="Flight atlas")

    def at(dt):
        k = uv if dt == 0 else g.vec("ADD", uv, (0.0, dt / 4080.0, 0.0))
        return g.out(
            "GeometryNodeImageTexture",
            f"Path  •  {dt:+d}",
            [tex, k],
            interpolation="Linear",
            extension="EXTEND",
        )

    p0, p, p1 = at(-2), at(0), at(2)
    d = g.vec("NORMALIZE", g.vec("SUBTRACT", p1, p0), title="Forward")
    acc = g.vec(
        "ADD", g.vec("SUBTRACT", p1, p), g.vec("SUBTRACT", p0, p), title="Acceleration"
    )
    left = g.vec("CROSS_PRODUCT", (0.0, 0.0, 1.0), d, title="Across")
    force = g.node("VectorMath", "Turn", [acc, left], operation="DOT_PRODUCT").outputs[
        1
    ]
    bank = g.math("ARCTANGENT", g.math("MULTIPLY", force, -1.84), title="Bank")
    x, y, z = g.split(d)
    pitch = g.math("MULTIPLY", g.math("ARCSINE", z), -1.0)
    yaw = g.math("ARCTAN2", y, x, title="Heading")
    return p, bank, pitch, yaw, acc, force


def build(col, library, hero=False):
    models = group("03   Corvus  •  96 poses and 2 turns", library)
    flights(models, library)
    rng = np.random.default_rng(443)
    atlas = bpy.data.images.load(str(DRAFTS / "Trajectories.exr"), check_existing=True)
    atlas.colorspace_settings.name = "Non-Color"
    atlas.name = "Flight paths  •  38 170 × 408"
    start = np.memmap(
        DRAFTS / "wide-flight.bin", mode="r", dtype="f", shape=(408, N, 3)
    )[12].copy()
    P = start[:, [0, 2, 1]].copy()
    P[:, 2] = (
        np.logaddexp(
            0.0, (5.3 + 0.286 / 2.85 * P[:, 1] + 0.956 * P[:, 2] - 1.54 - 4.25) / 3.3
        )
        * 3.3
        + 4.25
    )
    ob = mesh("01   The Great Crow  •  38 170 birds", col, P)
    ob["Individuals"] = N
    ob["Motion"] = (
        "Stable vertex identity. Each path runs vertically through one block of the flight atlas."
    )
    i = np.arange(N)

    def slot(i):
        return np.stack(
            [(i % 4096 + 0.5) / 4096, ((i // 4096) * 408 + 12.5) / 4080, i * 0], axis=-1
        )

    attr(ob, "Route", slot(i))
    diverted = i.copy()
    diverted[[32696, 31914]] = [N, N + 1]
    attr(ob, "Closer routes", slot(diverted))
    attr(ob, "Turn", np.where(diverted >= N, diverted - N + 1, 0), "INT")
    attr(ob, "Offset", rng.uniform(0.0, 2 * pi, N), "FLOAT")
    attr(ob, "Beats", rng.uniform(2.25, 3.72, N), "FLOAT")
    attr(ob, "Half span", rng.normal(0.643, 0.051, N), "FLOAT")
    attr(ob, "Glide", rng.uniform(0.0, 2 * pi, N), "FLOAT")
    g = Tree("Flight  •  trajectory, bank and wingbeat")
    size = g.t.interface.new_socket(
        name="Wingspan scale", in_out="INPUT", socket_type="NodeSocketFloat"
    )
    size.default_value = 1.083
    size.min_value = 0.25
    size.max_value = 2.0
    time = g.node("GeometryNodeInputSceneTime", "Shot clock").outputs["Frame"]
    time = g.math("MULTIPLY_ADD", time, 1 / 30, -1 / 30, title="Seconds")
    closer = g.t.interface.new_socket(
        name="Near passes", in_out="INPUT", socket_type="NodeSocketBool"
    )
    closer.default_value = True
    active = g.entry.outputs["Near passes"]
    route = g.out(
        "GeometryNodeSwitch",
        "Closer crows",
        [
            active,
            g.attribute("Route", "FLOAT_VECTOR"),
            g.attribute("Closer routes", "FLOAT_VECTOR"),
        ],
        input_type="VECTOR",
    )
    p, bank, pitch, yaw, acc, force = loadmotion(g, atlas, time, route)
    phase = g.attribute("Offset")
    bias = g.math("SINE", g.math("MULTIPLY_ADD", time, 1.6, phase))
    roll = g.math(
        "MULTIPLY_ADD", bank, 0.86, g.math("MULTIPLY", bias, 0.102), title="Lean"
    )
    chosen = g.attribute("Turn", "INT")
    special = g.out(
        "FunctionNodeBooleanMath", "Two scouts", [active, chosen], operation="AND"
    )
    normal = g.split(acc)[2]
    lift = g.math("MAXIMUM", g.math("ADD", normal, 0.3924), 0.12)
    joint = g.math("ARCTAN2", g.math("MULTIPLY", force, -1.0), lift)
    roll = g.out(
        "GeometryNodeSwitch",
        "Inside the turn",
        [special, roll, joint],
        input_type="FLOAT",
    )
    axes = g.out("CombineXYZ", "Bank, pitch, heading", [roll, pitch, yaw])
    rot = g.out("FunctionNodeEulerToRotation", "Flight attitude", [axes])
    elapsed = g.math("MULTIPLY", time, g.attribute("Beats"))
    t = g.math("MULTIPLY_ADD", elapsed, 2 * pi, phase, title="Wing phase")
    b = g.math("SINE", g.math("MULTIPLY_ADD", time, 2.0, phase))
    t = g.math("MULTIPLY_ADD", b, 0.34, t)
    turn = g.math("FRACT", g.math("DIVIDE", t, 2 * pi))
    beat = g.math("FLOOR", g.math("MULTIPLY", turn, float(M)), title="Wing position")
    pause = g.math("COSINE", g.math("MULTIPLY_ADD", time, 1.32, g.attribute("Glide")))
    s = g.math("SINE", g.math("MULTIPLY_ADD", time, 1.87, phase))
    held = g.math("MULTIPLY_ADD", s, 0.32, pause)
    amp = g.math("ROUND", g.ramp(held, 0.04, 0.73, 2, 0), title="Glide or stroke")
    model = g.math("MULTIPLY_ADD", amp, float(M), beat, title="Pose index")
    scale = g.math(
        "MULTIPLY", g.attribute("Half span"), g.entry.outputs["Wingspan scale"]
    )
    model = g.out(
        "GeometryNodeSwitch",
        "Articulated turn",
        [special, model, g.math("ADD", chosen, float(3 * M - 1))],
        input_type="INT",
    )
    scale = g.out(
        "GeometryNodeSwitch",
        "Closer wingspan",
        [special, scale, g.math("MULTIPLY_ADD", chosen, 0.033, 0.491)],
        input_type="FLOAT",
    )
    body = g.out("GeometryNodeSetPosition", "Place each crow", [g.geometry, True, p])
    inst = g.instantiate(body, models, model, scale, rot)
    if hero:
        identity = int(np.load(DRAFTS / "Encounter.npz")["identity"])
        ob["Articulated individual"] = identity
        index = g.out("GeometryNodeInputIndex", "Identity")
        selected = g.math("COMPARE", index, float(identity), 0.2, title="The Witness")
        others = g.math("SUBTRACT", 1.0, selected, title="Flying with the Witness")
        g.t.links.new(others, inst.node.inputs[1])
    g.attach(ob, inst)
    return ob
