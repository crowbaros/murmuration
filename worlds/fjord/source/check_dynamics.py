from math import degrees

import bpy
import numpy as np

scene = bpy.context.scene
path = bpy.data.objects["00   The Witness  •  trajectory"]
rig = bpy.data.objects["01   Flight rig"]
view = next(o for o in scene.objects if o.type == "CAMERA" and o.name.startswith("03"))
eye = bpy.data.objects["05   Eye focus"]


def sample(k):
    scene.frame_set(1 + k // 2, subframe=0.5 * (k % 2))
    return np.r_[list(path.location), list(path.rotation_euler)]


p, centre, n = [sample(i) for i in [2057, 2058, 2059]]
yaw_rate = (n[5] - p[5]) * 30
print("At the reveal, bank and heading rate", degrees(centre[3]), degrees(yaw_rate))
assert centre[3] * yaw_rate < 0, "The low wing must be on the inside of the turn"
assert np.allclose(centre[:3], [1.219853, 8.470505, 6.539639], atol=0.00001)
assert np.allclose(np.rad2deg(centre[3:]), [55.539809, -0.98955, 16.899], atol=0.002)

profile = next(
    o for o in scene.objects if o.type == "CAMERA" and o.name.startswith("05")
)
wings = [bpy.data.objects[k] for k in ["Right wing", "Left wing"]]
tail = bpy.data.objects["Rectrices"]
assert all(len(wing.data.shape_keys.key_blocks) == 13 for wing in wings)
assert len(tail.data.shape_keys.key_blocks) == 3
assert sum(len(o.data.shape_keys.key_blocks) - 1 for o in [*wings, tail]) == 26
assert len(rig.data.bones) == 11
assert path["Flock identity"] == 32514
assert all(wing.modifiers[-1].use_deform_preserve_volume for wing in wings)
samples = []
horizon = []
bank = []
fan = []
margin = np.full(4, np.inf)
close_margin = margin.copy()
buf = [np.empty((len(w.data.vertices), 3), dtype="f") for w in [*wings, tail]]
for k in range(1848, 2304):
    pose = sample(k)
    graph = bpy.context.evaluated_depsgraph_get()
    forward = (
        view.calc_matrix_camera(graph, x=3840, y=2160) @ view.matrix_world.inverted()
    )
    close = 1989 <= k < 2121
    counts = np.full(4, np.inf)
    for ob, points in zip([*wings, tail], buf, strict=True):
        model = ob.evaluated_get(graph)
        projection = np.array(forward @ model.matrix_world, "f")
        model.data.vertices.foreach_get("co", points.ravel())
        clip = np.einsum("ij,kj->ik", projection[[0, 1, 3], :3], points, optimize=False)
        clip += projection[[0, 1, 3], 3:4]
        assert clip[2].min() > 0
        x, y = clip[:2] / clip[2:3]
        counts = np.minimum(
            counts,
            [
                (1 + x.min()) * 1920,
                (1 - y.max()) * 1080,
                (1 - x.max()) * 1920,
                (1 + y.min()) * 1080,
            ],
        )
        if close:
            mat = model.matrix_world.inverted()
            origin = mat @ profile.matrix_world.translation
            ray = mat @ eye.matrix_world.translation - origin
            assert not model.ray_cast(origin, ray, distance=ray.length)[0], (ob.name, k)
    margin = np.minimum(margin, counts)
    if close:
        close_margin = np.minimum(close_margin, counts)
        skull = rig.pose.bones["Head"]
        head = (
            rig.matrix_world @ skull.matrix @ skull.bone.matrix_local.inverted()
        ).to_euler()
        horizon.append(head.x)
        bank.append(pose[3])
        fan.append(tail.data.shape_keys.key_blocks["Fan"].value)
        samples.append(
            [
                f.value
                for wing in wings
                for f in list(wing.data.shape_keys.key_blocks)[1:]
            ]
        )
        if k == 2058:
            assert np.allclose(
                np.degrees(list(head)),
                [12.96664671, 4.49808179, 11.55201824],
                atol=0.002,
            )
    if k % 60 == 0:
        print("Framing at", k // 60, counts.round(1), flush=True)
print(
    "Tracking margins at 3840 x 2160", margin.round(1), "close", close_margin.round(1)
)
print("Eye clear in", len(samples), "profile frames")
print(
    "Relative head roll", np.std(horizon) / np.std(bank), "tail fan range", np.ptp(fan)
)
assert np.std(horizon) / np.std(bank) < 0.24
assert len(samples) == 132 and np.ptp(fan) > 0.65
assert min(np.ptp(samples, axis=0)) > 0.5
assert min(close_margin) > 100 and min(margin) > 10
print("Rig and camera clearance passed")
