from math import pi
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "drafts"
FPS = 30
DURATION = 38.4
SC = bpy.context.scene
START = 1
END = round(FPS * DURATION)
HEIGHT = 5.3
SHIFT = 0.786
MAG = 2.85


def frame(t):
    return round(START + FPS * t)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global SC
    SC = bpy.context.scene
    SC.name = "The Fjord  •  One Beat"
    SC.render.engine = "CYCLES"
    SC.render.fps = FPS
    SC.frame_start = START
    SC.frame_end = END
    SC.render.resolution_x = 3840
    SC.render.resolution_y = 2160
    SC.render.resolution_percentage = 100
    SC.render.image_settings.file_format = "PNG"
    SC.render.image_settings.color_mode = "RGB"
    SC.render.image_settings.color_depth = "16"
    SC.render.image_settings.compression = 25
    SC.render.filepath = "//renders/Fjord_"
    SC.render.film_transparent = False
    SC.render.use_persistent_data = True
    SC.render.dither_intensity = 1
    SC.render.use_motion_blur = True
    key(
        SC.render,
        "motion_blur_shutter",
        [
            (frame(t), v)
            for t, v in [
                (0, 0.21),
                (24, 0.21),
                (27.5, 0.078),
                (31.45, 0.066),
                (32.8, 0.048),
                (35.9, 0.048),
                (37.28, 0.21),
            ]
        ],
    )
    SC.cycles.device = "GPU"
    SC.cycles.samples = 72
    SC.cycles.preview_samples = 12
    SC.cycles.use_adaptive_sampling = True
    SC.cycles.adaptive_threshold = 0.016
    SC.cycles.use_denoising = False
    SC.cycles.use_animated_seed = False
    SC.cycles.use_preview_denoising = True
    SC.cycles.max_bounces = 3
    SC.cycles.diffuse_bounces = 1
    SC.cycles.glossy_bounces = 2
    SC.cycles.transparent_max_bounces = 56
    SC.cycles.volume_bounces = 0
    SC.cycles.transmission_bounces = 0
    SC.cycles.caustics_reflective = False
    SC.cycles.caustics_refractive = False
    SC.cycles.sample_clamp_indirect = 4
    SC.cycles.filter_width = 1.3
    SC.view_settings.view_transform = "AgX"
    SC.view_settings.look = "AgX - Medium High Contrast"
    SC.view_settings.exposure = 0
    SC.unit_settings.system = "METRIC"
    SC.sync_mode = "FRAME_DROP"
    for time, title in [
        (0, "First light"),
        (5.6, "West bank"),
        (12.5, "Two arrivals"),
        (17.2, "Gather"),
        (18.8, "Great Crow"),
        (20.6, "Downstroke"),
        (23.2, "Unravelling"),
        (28.3, "Pass east"),
        (30.8, "Pass west"),
        (34.3, "The Witness"),
        (37, "Open water"),
    ]:
        SC.timeline_markers.new(title, frame=frame(time))


def gpu():
    cp = bpy.context.preferences.addons["cycles"].preferences
    for api in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            cp.compute_device_type = api
            cp.refresh_devices()
            for d in cp.devices:
                d.use = d.type == api
            if any(d.use for d in cp.devices):
                bpy.context.scene.cycles.device = "GPU"
                print("Cycles device", api, flush=True)
                return
        except TypeError:
            continue
    bpy.context.scene.cycles.device = "CPU"


def group(name, parent=None, color=None):
    c = bpy.data.collections.new(name)
    (parent or SC.collection).children.link(c)
    if color:
        c.color_tag = f"COLOR_{color:02d}"
    return c


def link(name, dt, col):
    ob = bpy.data.objects.new(name, dt)
    col.objects.link(ob)
    return ob


def mesh(name, col, P, F=(), mat=None, smooth=True):
    m = bpy.data.meshes.new(name)
    vertices = np.ascontiguousarray(P, dtype="f").reshape(-1, 3)
    m.vertices.add(len(vertices))
    m.vertices.foreach_set("co", vertices.ravel())
    if len(F):
        f = np.ascontiguousarray(F, dtype="i")
        m.loops.add(f.size)
        m.polygons.add(len(f))
        m.loops.foreach_set("vertex_index", f.ravel())
        m.polygons.foreach_set(
            "loop_start", np.arange(0, f.size, f.shape[1], dtype="i")
        )
        if smooth:
            m.polygons.foreach_set("use_smooth", np.ones(len(f), dtype="?"))
    m.update(calc_edges=True)
    ob = link(name, m, col)
    if mat:
        m.materials.append(mat)
    return ob


def grid(h, w):
    i = np.arange(h * w, dtype="i").reshape(h, w)[:-1, :-1].ravel()
    return np.stack([i, i + 1, i + w + 1, i + w], axis=-1)


def attr(obj, name, A, t="FLOAT_VECTOR"):
    a = obj.data.attributes.new(name, t, "POINT")
    f = "vector" if t == "FLOAT_VECTOR" else "color" if t == "FLOAT_COLOR" else "value"
    a.data.foreach_set(f, np.ascontiguousarray(A, "i" if t == "INT" else "f").ravel())
    return a


def key(ob, name, values, linear=True):
    for i, value in values:
        setattr(ob, name, value)
        ob.keyframe_insert(data_path=name, frame=i)
    if not linear:
        return
    ad = ob.id_data.animation_data
    if ad and ad.action:
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                if not bag:
                    continue
                for f in bag.fcurves:
                    if f.data_path == ob.path_from_id(name):
                        for k in f.keyframe_points:
                            k.interpolation = "LINEAR"


def wire(t, k, v):
    if isinstance(v, bpy.types.NodeSocket):
        t.links.new(v, k)
    elif v is not None:
        if k.type == "RGBA" and len(v) == 3:
            v = (*v, 1.0)
        k.default_value = v


class Graph:
    def __init__(self, name, color=None, world=False):
        if world:
            self.mat = bpy.data.worlds.new(name)
            SC.world = self.mat
        else:
            self.mat = bpy.data.materials.new(name)
            if color:
                self.mat.diffuse_color = (*color, 1.0)
        self.t = self.mat.node_tree
        self.t.nodes.clear()
        self.world = world

    def node(self, kind, label="", args=None, **kw):
        n = self.t.nodes.new(
            "ShaderNode" + kind
            if not kind.startswith(("GeometryNode", "FunctionNode", "Node"))
            else kind
        )
        if label:
            n.label = label
            n.name = label
        for prop, v in kw.items():
            setattr(n, prop, v)
        if args:
            for k, v in args.items() if isinstance(args, dict) else enumerate(args):
                wire(self.t, n.inputs[k], v)
        return n

    def out(self, kind, *a, **kw):
        return self.node(kind, *a, **kw).outputs[0]

    def math(self, op, *args, title="", clamp=False):
        return self.out("Math", title, args, operation=op, use_clamp=clamp)

    def vec(self, op, *args, title=""):
        return self.out("VectorMath", title, args, operation=op)

    def mix(self, t, a, b, blend="MIX", title=""):
        return self.out("MixRGB", title, [t, a, b], blend_type=blend)

    def split(self, vec, title=""):
        return self.node("SeparateXYZ", title, [vec]).outputs

    def texture(self, name, vec, box=False):
        image = bpy.data.images.load(str(DRAFTS / (name + ".png")), check_existing=True)
        image.colorspace_settings.name = "Non-Color"
        node = self.node("TexImage", name, [vec], image=image)
        if box:
            node.projection = "BOX"
            node.projection_blend = 0.32
        return node.outputs[0]

    def noise(self, p, scale, detail=3.0, rough=0.55, label=""):
        return self.out(
            "TexNoise",
            label,
            {
                "Vector": p,
                "Scale": float(scale),
                "Detail": float(detail),
                "Roughness": float(rough),
            },
        )

    def end(self, surface=None, volume=None):
        output = self.node(
            "OutputWorld" if self.world else "OutputMaterial", "", [surface, volume]
        )
        self.arrange(output)
        return self.mat

    def arrange(self, output):
        groups = {}

        def assign(n, d):
            if n in groups and d <= groups[n]:
                return
            groups[n] = d
            for sock in n.inputs:
                for link in sock.links:
                    assign(link.from_node, d + 1)

        assign(output, 0)
        for depth in set(groups.values()):
            row = [n for n, d in groups.items() if d == depth]
            y = 0
            for node in row:
                node.width = (
                    238 if node.type in ("BSDF_PRINCIPLED", "TEX_IMAGE") else 193
                )
                node.location = (-depth * 290, y)
                h = 175 + 24 * sum(1 for s in node.inputs if s.enabled)
                if node.type in ("TEX_IMAGE", "TEX_ENVIRONMENT"):
                    h = 395
                if node.type in ("MAPPING", "BSDF_PRINCIPLED", "PRINCIPLED_VOLUME"):
                    h = 705
                if node.type.startswith("VECT"):
                    h += 152
                y -= h + 90
            for node in row:
                node.location.y += (-y / 2) - 170

    def ramp(self, t, a, b, lo=0.0, hi=1.0, label=""):
        return self.out("MapRange", label, [t, a, b, lo, hi], clamp=True)


def cameras(col):
    def cam(name):
        c = bpy.data.cameras.new(name)
        c.lens = 24 * MAG
        c.sensor_fit = "VERTICAL"
        c.sensor_height = 24
        c.shift_y = SHIFT - 0.5
        c.clip_start = 0.1
        c.clip_end = 50000
        c.passepartout_alpha = 1
        c.display_size = 0.75
        ob = link(name, c, col)
        ob.location = (0, 0, HEIGHT)
        ob.rotation_euler = (pi / 2, 0, 0)
        return ob

    fixed = cam("01   Shore  ·  locked")
    glide = cam("02   Channel  ·  dolly")
    key(
        glide,
        "location",
        [
            (1, (-3.8, -2.5, HEIGHT)),
            (frame(18.8), (0, 0, HEIGHT)),
            (frame(30.5), (2, 1.5, HEIGHT)),
            (END, (2.3, 1.75, HEIGHT)),
        ],
        False,
    )
    sweep = cam("04   Over the inlet  ·  wing study")
    sweep.data.lens = 40.5
    sweep.data.shift_y = 0
    arc = [
        (13.4, (150.0, 251.0, 25.0), (-42.0, 675.0, 101.0)),
        (16.0, (112.0, 263.0, 19.0), (-18.0, 656.0, 113.0)),
        (18.96, (65.0, 279.0, 13.6), (17.0, 640.0, 129.0)),
        (21.0, (30.0, 290.0, 11.3), (43.0, 637.0, 108.0)),
        (23.9, (3.0, 313.0, 9.4), (79.0, 625.0, 86.0)),
    ]
    key(sweep, "location", [(frame(t), p) for t, p, target in arc], False)
    key(
        sweep,
        "rotation_euler",
        [
            (frame(t), (Vector(target) - Vector(p)).to_track_quat("-Z", "Y").to_euler())
            for t, p, target in arc
        ],
        False,
    )
    SC.camera = fixed
    return fixed, glide
