import argparse
import json
import math
import sys
import time
from hashlib import file_digest
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from choreography import CAMERAS, FPS, SECONDS, framing, membrane
from plumage import BONES, pose


def verify(scene):
    if (
        scene.name != "Lookout"
        or scene.render.engine != "CYCLES"
        or (scene.frame_start, scene.frame_end, scene.render.fps)
        != (1, FPS * SECONDS + 1, FPS)
    ):
        raise ValueError("Open the Lookout scene")
    images = [image for image in bpy.data.images if image.source == "FILE"]
    if not images or any(
        not image.packed_file or not image.filepath.startswith("//drafts/")
        for image in images
    ):
        raise ValueError("Packed paintings required")
    bird = scene.objects["The Witness"]
    if (
        len(bird.data.polygons) < 700000
        or not bird.find_armature()
        or len(bird.vertex_groups) != 6
    ):
        raise ValueError("Missing crow or armature")
    rig = bird.find_armature()
    if set(rig.pose.bones.keys()) != set(BONES):
        raise ValueError("Invalid skeleton")
    eyelids = [
        m.node_tree.nodes.get("Nictitating membrane") for m in bird.data.materials
    ]
    eyelids = [node for node in eyelids if node is not None]
    if len(eyelids) != 2:
        raise ValueError("Expected two eye materials")
    for number in [0, 99, 188, 190, 339, 502, 515, 559, 700, 720]:
        scene.frame_set(number + 1)
        if any(
            abs(node.outputs[0].default_value - membrane(number / FPS)) > 0.0001
            for node in eyelids
        ):
            raise ValueError(f"Check the membrane at frame {number}")
        if number % 2 == 0:
            for name, (angles, offset) in pose(number / FPS).items():
                bone = rig.pose.bones[name]
                if (
                    Vector(bone.rotation_euler) - Vector(angles) * (math.pi / 180)
                ).length > 0.0001 or (bone.location - Vector(offset)).length > 0.0001:
                    raise ValueError((name, number))
        for track in CAMERAS:
            cam = scene.objects[track.title()]
            data = cam.data
            key = framing(number / FPS, track)
            x, y, z = cam.location
            axis = cam.rotation_quaternion @ Vector((0, 0, -1))
            a, b, c = key.target
            aim = Vector((a * 0.01, -b * 0.01, 5.3 + c * 0.01))
            if axis.dot((aim - cam.location).normalized()) < 0.999999:
                raise ValueError(f"Check {track} angle")
            points = [
                x * 100,
                -y * 100,
                (z - 5.3) * 100,
                data.lens,
                data.dof.focus_distance * 100,
                data.dof.aperture_fstop,
            ]
            target = [*key.eye, key.focal, key.focus, key.aperture]
            if any(
                abs(actual - planned) > 0.001
                for actual, planned in zip(points, target, strict=True)
            ):
                raise ValueError((track, number, points, target))
    print(
        f"{len(images)} packed images, {len(bird.data.polygons)} triangles, {len(CAMERAS)} cameras",
        flush=True,
    )


def digest(path):
    with path.open("rb") as data:
        return file_digest(data, "sha256").hexdigest()


def capture(args):
    s = bpy.context.scene
    verify(s)
    if args.verify:
        return
    if not args.output or args.width % 12 or args.width < 12 or args.samples < 1:
        raise ValueError(
            "Expected output, width in multiples of 12 and positive samples"
        )
    if not 0 <= args.first < args.stop <= FPS * SECONDS:
        raise ValueError("Invalid interval")
    indices = args.frames or range(args.first, args.stop)
    if any(not 0 <= i < FPS * SECONDS for i in indices):
        raise ValueError("Invalid frame")
    if args.cpu:
        s.cycles.device = "CPU"
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "worlds/fjord/source"))
        import studio

        studio.gpu()
    s.camera = s.objects[args.track.title()]
    s.cycles.samples = args.samples
    s.cycles.denoising_use_gpu = args.gpu_denoise and s.cycles.device == "GPU"
    s.render.use_motion_blur = False
    s.render.resolution_x = args.width
    s.render.resolution_y = args.width * 5 // 12
    s.render.image_settings.color_depth = "8"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.compression = 22
    s.render.use_persistent_data = True
    dest = args.output.resolve()
    dest.mkdir(exist_ok=True, parents=True)
    meta = {
        "source": digest(Path(bpy.data.filepath)),
        "camera": args.track,
        "rate": FPS,
        "gpu_denoising": s.cycles.denoising_use_gpu,
        "samples": s.cycles.samples,
        "device": s.cycles.device,
        "width": s.render.resolution_x,
        "height": s.render.resolution_y,
        "blender": bpy.app.version_string,
    }
    manifest = dest / "render.json"
    if manifest.is_file():
        if json.loads(manifest.read_text()) != meta:
            raise ValueError("Different scene or render settings")
    else:
        if any(dest.iterdir()):
            raise FileExistsError("Use a new directory or a matching render.json")
        with manifest.open("x") as f:
            f.write(json.dumps(meta, indent=2) + "\n")
    for number in indices:
        png = dest / f"{number:06}.png"
        stamp = png.with_suffix(".sha256")
        if (
            png.is_file()
            and stamp.is_file()
            and digest(png) == stamp.read_text().strip()
        ):
            continue
        start = time.monotonic()
        s.frame_set(number + 1)
        part = png.with_suffix(".part.png")
        s.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        part.replace(png)
        stamp.write_text(digest(png) + "\n")
        print(f"{args.track} {number} {time.monotonic() - start:.2f}s", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path, nargs="?")
    p.add_argument("--track", choices=CAMERAS, default="moving")
    p.add_argument("--width", type=int, default=3840)
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--first", type=int, default=0)
    p.add_argument("--stop", type=int, default=FPS * SECONDS)
    p.add_argument("--frames", type=int, nargs="+")
    p.add_argument("--gpu-denoise", action="store_true")
    p.add_argument("--cpu", action="store_true")
    p.add_argument("--verify", action="store_true")
    capture(p.parse_args(sys.argv[sys.argv.index("--") + 1 :]))
