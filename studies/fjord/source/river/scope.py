import argparse
import json
import subprocess
from pathlib import Path

import cv2 as cv
import moderngl as gl
import numpy as np
from pack import shader_body

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[1]
DRAFTS = ROOT / "drafts/river"


def shader(name):
    body = (SOURCE / "common.glsl").read_text() + shader_body(name)
    return "\n".join(
        line
        for line in body.replace("#version 300 es", "#version 430").splitlines()
        if not line.startswith("precision ")
    )


class Scope:
    def __init__(self, width, height, samples=4):
        self.samples = samples
        self.size = (width, height)
        self.bridge = subprocess.Popen(
            ["node", str(SOURCE / "sampler.mjs")],
            text=True,
            bufsize=1,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        self.ctx = ctx = gl.create_standalone_context(backend="egl", require=430)
        self.pictures = {}
        for ident, title in (
            ("uTerrain", "stone"),
            ("uShelter", "soundings"),
            ("uVault", "weather"),
            ("uWater", "reflection"),
            ("uGust", "wind"),
        ):
            im = cv.imread(str(DRAFTS / (title + ".webp")), cv.IMREAD_COLOR)
            texture = ctx.texture(
                (im.shape[1], im.shape[0]), 3, cv.cvtColor(im, cv.COLOR_BGR2RGB)
            )
            texture.build_mipmaps()
            texture.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
            texture.repeat_x = texture.repeat_y = title == "wind"
            self.pictures[ident] = texture
        field = ctx.texture3d((96, 96, 96), 2, (DRAFTS / "clouds.bin").read_bytes())
        field.build_mipmaps(max_level=5)
        field.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
        self.pictures["uWeather"] = field
        self.init_targets()
        self.init_programs()
        for i, texture in enumerate(self.pictures.values()):
            texture.use(i)
        self.ctx.finish()
        self.haze = None
        self.lens = None
        self.stone = ctx.texture(
            (2048, 2048),
            3,
            cv.cvtColor(cv.imread(str(DRAFTS / "rock.webp")), cv.COLOR_BGR2RGB),
        )
        self.stone.build_mipmaps()
        self.stone.use(7)
        self.land["uRock"] = 7
        lunar = cv.cvtColor(cv.imread(str(DRAFTS / "moon.webp")), cv.COLOR_BGR2RGB)
        self.moon = ctx.texture((lunar.shape[1], lunar.shape[0]), 3, lunar)
        self.moon.build_mipmaps()
        self.moon.repeat_x = self.moon.repeat_y = False
        self.moon.use(9)
        bed = cv.cvtColor(cv.imread(str(DRAFTS / "skerries.webp")), cv.COLOR_BGR2RGB)
        self.bed = ctx.texture((bed.shape[1], bed.shape[0]), 3, bed)
        self.bed.repeat_x = self.bed.repeat_y = False
        self.bed.build_mipmaps()
        self.bed.use(14)
        self.reef["uShelf"] = self.land["uShelf"] = 14
        self.mirrors = ctx.texture((1, 1), 1, bytes(1))
        self.mirrors.use(12)
        self.lake_depth = None
        self.lake = ctx.framebuffer([self.mirrors])
        self.land["uMirrors"] = 12
        self.land["uMoonMap"] = 9
        self.shores = []
        self.shore_units = {}
        for index, name in enumerate(("cape", "spur"), 10):
            input_data = cv.imread(str(DRAFTS / (name + ".webp")), cv.IMREAD_UNCHANGED)
            map_data = cv.cvtColor(input_data, cv.COLOR_BGRA2RGBA)
            map_data[:, :, :3] = np.uint8(
                (np.uint16(map_data[:, :, :3]) * map_data[:, :, 3:4] + 127) // 255
            )
            plate = ctx.texture((map_data.shape[1], map_data.shape[0]), 4, map_data)
            plate.build_mipmaps()
            plate.repeat_x = plate.repeat_y = False
            plate.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
            plate.use(index)
            location = "u" + name.capitalize()
            self.shore_units[location] = index
            for program in (
                self.land,
                self.group,
                self.scouts,
                self.witness,
                self.rest,
            ):
                if location in program:
                    program[location] = index
            self.shores.append(plate)

    def init_targets(self):
        ctx = self.ctx
        self.flight_target(self.size)
        self.back = self.depth_layer(self.size)
        self.wings = None

        self.frame = ctx.texture(self.size, 4)
        self.resolved = ctx.framebuffer([self.frame])

    def depth_layer(self, size):
        return self.ctx.framebuffer(
            [self.ctx.renderbuffer(size, 4, samples=self.samples)],
            self.ctx.depth_renderbuffer(size, samples=self.samples),
        )

    def flight_target(self, size):
        ctx = self.ctx
        target = ctx.texture(size, 4)
        target.repeat_x = target.repeat_y = False
        target.build_mipmaps()
        self.pictures["uFlock"] = target
        self.flight = ctx.framebuffer([target])

    def init_programs(self):
        ctx = self.ctx
        self.land = ctx.program(
            vertex_shader=shader("screen.vert"), fragment_shader=shader("coast.frag")
        )
        self.triangle = ctx.vertex_array(self.land, [])
        self.nimbus = ctx.program(
            vertex_shader=shader("screen.vert"), fragment_shader=shader("nimbus.frag")
        )
        self.draw_nimbus = ctx.vertex_array(self.nimbus, [])
        self.land["uDeck"] = 8
        self.clouds = None
        self.defocus = ctx.program(
            vertex_shader=shader("screen.vert"), fragment_shader=shader("focus.frag")
        )
        self.defocus["uHaze"] = 8
        self.readout = ctx.vertex_array(self.defocus, [])
        self.group = ctx.program(
            vertex_shader=shader("birds.vert"), fragment_shader=shader("birds.frag")
        )
        self.instances = ctx.buffer(
            np.fromfile(DRAFTS / "school.bin", dtype="<i2").astype("f").tobytes()
        )
        self.stream = (
            self.instances,
            "4f 4f 4f 4f 4f /i",
            "aSculpture",
            "aFirst",
            "aLast",
            "aWhale",
            "aFace",
        )
        self.school = ctx.vertex_array(self.group, [self.stream])
        self.shadow = ctx.program(
            vertex_shader=shader("birds.vert").replace(
                "#version 430", "#version 430\n#define PENUMBRA"
            ),
            fragment_shader=shader("penumbra.frag"),
        )
        self.shades = ctx.vertex_array(self.shadow, [self.stream])
        self.penumbra = ctx.texture((1024, 256), 4)
        self.penumbra.repeat_x = self.penumbra.repeat_y = False
        self.light = ctx.framebuffer([self.penumbra])
        self.land["uPenumbra"] = 15

        self.scouts = ctx.program(
            vertex_shader=shader("birds.vert").replace(
                "#version 430", "#version 430\n#define SMALL_GROUP"
            ),
            fragment_shader=shader("scouts.frag"),
        )
        bodies = (DRAFTS / "scouts.bin").read_bytes()
        nf, ni = np.frombuffer(bodies, "<u4", 2)
        split = 8 + int(nf) * 20
        assert len(bodies) - split == int(ni) * 2
        models = ctx.buffer(bodies[8:split])
        index = ctx.buffer(bodies[split:])
        self.ordinary = ctx.vertex_array(
            self.scouts,
            [
                self.stream,
                (models, "3f 2f", "aVertex", "aFeather"),
            ],
            index,
            index_element_size=2,
        )
        self.spray = ctx.program(
            vertex_shader=shader("spray.vert"), fragment_shader=shader("spray.frag")
        )
        self.beads = ctx.vertex_array(self.spray, [])
        self.witness = ctx.program(
            vertex_shader=shader("witness.vert"), fragment_shader=shader("witness.frag")
        )
        self.rest = ctx.program(
            vertex_shader=shader("roost.vert"),
            fragment_shader=shader("witness.frag").replace(
                "#version 430", "#version 430\n#define ROOST"
            ),
        )
        self.rest["uRock"] = 7
        self.reef = ctx.program(
            vertex_shader=shader("skerries.vert"),
            fragment_shader=shader("skerries.frag"),
        )
        self.reef["uRock"] = 7
        self.rocks = ctx.vertex_array(
            self.reef, [], ctx.buffer((DRAFTS / "tide.bin").read_bytes())
        )
        self.cast = {}
        for key, stem in [
            (False, "outlier"),
            (True, "witness"),
            ("roost", "roost"),
            ("ledge", "ledge"),
        ]:
            raw = (DRAFTS / (stem + ".bin")).read_bytes()
            count, n = np.frombuffer(raw, "<u4", 2)
            cut = int(count) * 24 + 8
            assert len(raw) - cut == int(n) * 4
            vertices = ctx.buffer(raw[8:cut])
            triangles = ctx.buffer(raw[cut:])
            ao = ctx.buffer((DRAFTS / (stem + ".ao")).read_bytes())
            extension = []
            if isinstance(key, str):
                expanded = (
                    (DRAFTS / "unfold.bin").read_bytes()
                    if key == "roost"
                    else bytes(int(count) * 10)
                )
                assert len(expanded) == int(count) * 10
                extension.append((ctx.buffer(expanded), "3i2 4i1", "aLift", "aPlane"))
            self.cast[key] = ctx.vertex_array(
                self.rest if isinstance(key, str) else self.witness,
                [
                    (
                        vertices,
                        "4i2 4i1 2i2 4i1 4i1",
                        "aLocation",
                        "aNormal",
                        "aBarb",
                        "aBend",
                        "aSpread",
                    ),
                    (ao, "2u1", "aLight"),
                    *extension,
                ],
                triangles,
            )

        self.canopy = ctx.program(
            vertex_shader=shader("canopy.vert"), fragment_shader=shader("canopy.frag")
        )
        texture = cv.imread(str(DRAFTS / "fronds.webp"), cv.IMREAD_GRAYSCALE)
        self.foliage = ctx.texture((texture.shape[1], texture.shape[0]), 1, texture)
        self.foliage.build_mipmaps()
        self.foliage.repeat_x = self.foliage.repeat_y = False
        self.foliage.filter = gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR
        self.foliage.use(13)
        self.canopy["uFronds"] = 13
        self.trees = []
        source = (DRAFTS / "spruce.bin").read_bytes()
        offset = 0
        while offset < len(source):
            sizes = np.frombuffer(source, "<u4", 2, offset)
            offset += 8
            parts = []
            for n in sizes:
                size = int(n) * 16
                starts = ctx.buffer(source[offset : offset + size])
                mesh = ctx.vertex_array(
                    self.canopy, [(starts, "4i2 4i2 /i", "aBase", "aEnd")]
                )
                parts.append((mesh, int(n)))
                offset += size
            self.trees.append(parts)
        assert offset == len(source)

        self.init_narrows()
        self.summit = ctx.program(
            vertex_shader=shader("divide.vert"), fragment_shader=shader("divide.frag")
        )
        self.summit["uRock"] = 7
        self.ranges = self.ridge(self.summit, "divide")
        self.stratus = ctx.program(
            vertex_shader=shader("screen.vert"), fragment_shader=shader("stratus.frag")
        )
        self.draw_stratus = ctx.vertex_array(self.stratus, [])
        m = cv.imread(str(DRAFTS / "relief.webp"), cv.IMREAD_GRAYSCALE)
        self.relief = ctx.texture((m.shape[1], m.shape[0]), 1, m)
        self.relief.build_mipmaps()
        self.relief.repeat_x = self.relief.repeat_y = False
        self.relief.filter = gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR
        self.stratus["uRelief"] = self.summit["uRelief"] = 8
        self.alpine = None
        for program in (
            self.stratus,
            self.land,
            self.group,
            self.scouts,
            self.witness,
            self.rest,
        ):
            if "uPeaks" in program:
                program["uPeaks"] = 13
            if "uShelf" in program:
                program["uShelf"] = 14

    def ridge(self, program, stem):
        ctx = self.ctx
        raw = (DRAFTS / (stem + ".bin")).read_bytes()
        count, indices = np.frombuffer(raw, "<u4", 2)
        cut = int(count) * 16 + 8
        assert len(raw) == cut + 4 * int(indices)
        return ctx.vertex_array(
            program,
            [(ctx.buffer(raw[8:cut]), "4i2 4i1 4u1", "aPlace", "aNormal", "aSky")],
            ctx.buffer(raw[cut:]),
        )

    def high_country(self, sky):
        ctx = self.ctx
        size = tuple(sky["uPixels"])
        falls = sky.get("uFalls", [0.0, 0.0, 0.0, 0.0])
        visible = sky["uSummit"][3] > 0 or falls[3] > 0.0
        if self.alpine is not None and (not visible or size != self.peaks.size):
            self.foliage.use(13)
            self.bed.use(14)
            for item in (self.alpine, self.valley, self.peaks, self.depth, self.shelf):
                item.release()
            self.alpine = None
        if not visible:
            return
        if self.alpine is None:
            stride = max(1, (size[1] + 384) // 768)
            cloud_size = tuple((n + stride - 1) // stride for n in size)
            self.peaks = ctx.texture(size, 4)
            self.depth = ctx.depth_renderbuffer(size)
            self.alpine = ctx.framebuffer([self.peaks], self.depth)
            self.shelf = ctx.texture(cloud_size, 4)
            self.valley = ctx.framebuffer([self.shelf])
            for target in (self.peaks, self.shelf):
                target.repeat_x = target.repeat_y = False
                target.filter = (gl.LINEAR, gl.LINEAR)
        self.relief.use(8)
        self.alpine.use()
        self.alpine.clear()
        ctx.enable(gl.DEPTH_TEST)
        ctx.depth_func = "<="
        if falls[3] > 0.0:
            self.foliage.use(13)
            frame = dict(
                sky, uBelow=0.0, uStrait=[falls[0], falls[1], falls[2] - 5.3, 1.0]
            )
            self.tune(self.bank, frame)
            self.cliff.render(gl.TRIANGLES)
            self.tune(self.pines, frame)
            for mesh, count in self.groves:
                mesh.render(gl.TRIANGLES, instances=count)
            self.tune(self.torrent, sky)
            ctx.enable(gl.BLEND)
            ctx.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE
            self.alpine.depth_mask = False
            self.alpine.use()
            self.drift.render(gl.TRIANGLE_STRIP, vertices=4, instances=109500)
            self.alpine.depth_mask = True
            self.alpine.use()
            ctx.disable(gl.DEPTH_TEST | gl.BLEND)
            self.peaks.use(13)
            return
        self.tune(self.summit, sky)
        self.ranges.render(gl.TRIANGLES)
        ctx.disable(gl.DEPTH_TEST)
        self.peaks.use(13)
        self.valley.use()
        # The denser reference can replace the cloud program between frames.
        self.tune(self.stratus, dict(sky, uPixels=self.shelf.size, **self.shore_units))
        self.draw_stratus.render(gl.TRIANGLES, vertices=3)
        self.shelf.use(14)

    def init_narrows(self):
        ctx = self.ctx
        vert, frag = (shader(f"narrows.{ext}") for ext in ("vert", "frag"))
        self.bank = ctx.program(vertex_shader=vert, fragment_shader=frag)
        self.bank["uRock"] = 7
        self.slate = self.ridge(self.bank, "narrows")
        self.pines = ctx.program(
            vertex_shader=vert.replace("#version 430", "#version 430\n#define SPRUCE"),
            fragment_shader=frag.replace(
                "#version 430", "#version 430\n#define SPRUCE"
            ),
        )
        self.pines["uFronds"] = 13
        self.torrent = ctx.program(
            vertex_shader=shader("whitewater.vert"),
            fragment_shader=shader("whitewater.frag"),
        )
        self.drift = ctx.vertex_array(self.torrent, [])
        self.stands = self.woodland("stands")
        self.cliff = self.ridge(self.bank, "cliff")
        self.groves = self.woodland("groves")

    def woodland(self, stem):
        ctx = self.ctx
        trees = []
        data = (DRAFTS / (stem + ".bin")).read_bytes()
        at = 0
        while at < len(data):
            v, n, i = map(int, np.frombuffer(data, "<u4", 3, at))
            start = at + 12
            middle = start + v * 16
            end = middle + n * 16
            at = end + i * 2
            mesh = ctx.vertex_array(
                self.pines,
                [
                    (ctx.buffer(data[start:middle]), "4i2 4i2", "aPlace", "aNormal"),
                    (ctx.buffer(data[middle:end]), "4i2 4i2 /i", "aRoot", "aSpin"),
                ],
                ctx.buffer(data[end:at]),
                index_element_size=2,
            )
            trees.append((mesh, n))
        assert at == len(data)
        return trees

    def draw_narrows(self, common, below):
        ctx = self.ctx
        ctx.enable(gl.DEPTH_TEST | gl.BLEND)
        ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
        ctx.depth_func = "<="
        frame = dict(common, uBelow=float(below))
        self.tune(self.bank, frame)
        self.slate.render(gl.TRIANGLES)
        self.tune(self.pines, frame)
        for mesh, count in self.stands:
            mesh.render(gl.TRIANGLES, instances=count)
        ctx.disable(gl.DEPTH_TEST | gl.BLEND)

    def draw_trees(self, common, trees):
        ctx = self.ctx
        ctx.enable(gl.DEPTH_TEST | gl.BLEND)
        ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
        ctx.depth_func = "<="
        self.tune(self.canopy, common)
        for i, vertices in enumerate((12, 10)):
            self.back.depth_mask = i == 0
            self.back.use()
            for tree in trees:
                self.tune(self.canopy, tree)
                mesh, count = self.trees[tree["type"]][i]
                mesh.render(gl.TRIANGLE_STRIP, vertices=vertices, instances=count)
        self.back.depth_mask = True
        self.back.use()
        ctx.disable(gl.DEPTH_TEST | gl.BLEND)

    def tune(self, program, batch):
        for slot, ident in enumerate(self.pictures):
            if ident in program:
                program[ident] = slot
        for k, v in batch.items():
            if k in program:
                if isinstance(v, list) and len(v) > 4:
                    program[k].write(np.float32(v).tobytes())
                else:
                    program[k].value = v

    def fetch(self, time=0, moment=95.0, view=None, seed=9801, **options):
        width, height = self.size
        p = {
            "width": width,
            "height": height,
            "moment": moment,
            "time": time,
            "options": options,
            "view": view,
            "seed": seed,
        }
        print(json.dumps(p), file=self.bridge.stdin, flush=True)
        return json.loads(self.bridge.stdout.readline())

    def places(self, common, lens):
        if not lens:
            return common
        size = tuple(lens["uPixels"])
        focus = bool(common["uFocus"][1])
        if (
            self.haze is None
            or self.haze.size != size
            or focus != (self.lens is not None)
        ):
            if self.haze is not None:
                self.haze.release()
                self.target.release()
            if self.lens is not None:
                self.lens.release()
                self.lens = None
            self.haze = self.ctx.texture(size, 4)
            self.haze.repeat_x = self.haze.repeat_y = False
            self.haze.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
            self.target = self.ctx.framebuffer([self.haze])
            if focus:
                self.lens = self.depth_layer(size)
        return dict(common, **lens)

    def reflect(self, common, birds):
        ctx = self.ctx
        region = common["uSkim"]
        size = tuple(
            min(ctx.info["GL_MAX_TEXTURE_SIZE"], n) for n in common["uMirrorPixels"]
        )
        shallow = common["uShallows"][0] > 0
        strait = common["uStrait"][3] != 0
        channels = 4 if shallow or strait else 1
        if (
            self.mirrors.size != size
            or self.mirrors.components != channels
            or strait != (self.lake_depth is not None)
        ):
            self.lake.release()
            self.mirrors.release()
            self.mirrors = ctx.texture(size, channels)
            self.mirrors.repeat_x = self.mirrors.repeat_y = False
            if self.lake_depth is not None:
                self.lake_depth.release()
            self.lake_depth = ctx.depth_renderbuffer(size) if strait else None
            self.lake = ctx.framebuffer([self.mirrors], self.lake_depth)
        self.lake.use()
        self.lake.clear()
        frame = dict(
            common, uWorld=region, uView=region, uPixels=size, uFilm=[0, 0, *size]
        )
        self.tune(self.witness, frame)
        if strait:
            ctx.enable(gl.DEPTH_TEST)
            ctx.depth_func = "<="
        for crow in birds:
            self.tune(self.witness, crow)
            self.cast[False].render(gl.TRIANGLES)
        if shallow:
            self.tune(self.reef, dict(frame, uBelow=1.0))
            self.rocks.render(gl.TRIANGLES)
        if strait:
            self.draw_narrows(frame, True)
        self.mirrors.build_mipmaps()
        self.mirrors.use(12)

    def clouds_above(self, common):
        left, bottom, _, height = common["uFilm"]
        stride = max(2, min(6, int(height / 519 + 0.5)))
        area = tuple((n + stride - 1) // stride + 4 for n in common["uPixels"])
        box = [stride * (int(c // stride) - 1) - c for c in [left, bottom]]
        if self.clouds is None or self.clouds.size != area:
            if self.clouds is not None:
                self.cloud_target.release()
                self.clouds.release()
            self.clouds = self.ctx.texture(area, 4)
            self.clouds.repeat_x = self.clouds.repeat_y = False
            self.clouds.filter = (gl.LINEAR, gl.LINEAR)
            self.cloud_target = self.ctx.framebuffer([self.clouds])
        self.cloud_target.use()
        frame = dict(common, uBankView=[*box, stride, 0])
        self.tune(self.nimbus, frame)
        self.draw_nimbus.render(gl.TRIANGLES, vertices=3)
        self.clouds.use(8)
        return frame

    def draw_cast(self, target, frame, actors):
        ctx = self.ctx
        if actors:
            ctx.enable(gl.DEPTH_TEST | gl.BLEND)
            ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
            ctx.depth_func = "<="
            self.tune(self.witness, frame)
            for crow in sorted(actors, key=lambda c: -c["uCentre"][1]):
                if crow["uPassing"][0] == 4:
                    continue
                self.tune(self.witness, crow)
                mesh = self.cast[crow["quality"]]
                if crow["uPassing"][1] < 0.997:
                    target.color_mask = (False, False, False, False)
                    target.use()
                    mesh.render(gl.TRIANGLES)
                    target.color_mask = (True, True, True, True)
                    target.use()
                mesh.render(gl.TRIANGLES)
            ctx.disable(gl.DEPTH_TEST | gl.BLEND)

    def close_layer(self, size, active):
        if self.wings and (not active or self.wings.size != size):
            self.wings.release()
            self.wings = None
        if not active:
            return self.flight
        if self.back.size == size:
            return self.back
        if self.wings is None:
            self.wings = self.depth_layer(size)
        return self.wings

    def silhouettes(self, program, stream, flocks, cutoff):
        for batch in flocks:
            close = batch.get("uFlockView", [0])[0]
            if program is self.group and close == batch["number"]:
                continue
            if batch["number"] > 500 and batch["uFlow"][3] < cutoff:
                self.tune(program, batch)
                stream.render(gl.TRIANGLE_STRIP, vertices=4, instances=batch["number"])

    def paint(self, picture, mode="all", *, close_flock=False):
        ctx = self.ctx
        ctx.disable(gl.DEPTH_TEST | gl.BLEND | gl.CULL_FACE)
        common = picture["common"]
        size = tuple(common["uBuffer"])
        if self.flight.size != size:
            self.flight.release()
            self.pictures["uFlock"].release()
            self.flight_target(size)
        sky = dict(
            common,
            uView=common["uWorld"],
            uPixels=common["uBuffer"],
            uFilm=[0, 0, *common["uBuffer"]],
        )
        self.high_country(sky)
        visible = mode not in ("quiet", "alone")
        flocks = picture["flocks"]
        if close_flock:
            flocks = [
                {**b, "uFlockView": [0, *b["uFlockView"][1:]]}
                if "uFlockView" in b
                else b
                for b in flocks
            ]
        close = [b for b in flocks if b.get("uFlockView", [0])[0]]
        for target, surface, unit, program, stream, blend, cutoff in [
            (
                self.close_layer(size, visible and bool(close)),
                self.pictures["uFlock"],
                6,
                self.group,
                self.school,
                gl.ONE_MINUS_SRC_ALPHA,
                2,
            ),
            (
                self.light,
                self.penumbra,
                15,
                self.shadow,
                self.shades,
                gl.ONE_MINUS_SRC_COLOR,
                0.5,
            ),
        ]:
            target.use()
            target.clear()
            if visible:
                ctx.enable(gl.BLEND)
                ctx.blend_func = gl.ONE, blend
                self.tune(program, sky)
                self.silhouettes(program, stream, flocks, cutoff)
                if program is self.group and close:
                    ctx.enable(gl.DEPTH_TEST)
                    ctx.depth_func = "<="
                    self.tune(self.scouts, dict(sky, uFlockLayer=1))
                    for batch in close:
                        self.tune(self.scouts, batch)
                        self.ordinary.render(
                            gl.TRIANGLES, instances=batch["uFlockView"][0]
                        )
                    ctx.disable(gl.DEPTH_TEST)
                    ctx.copy_framebuffer(self.flight, target)
            surface.build_mipmaps()
            if close_flock and program is self.group and visible:
                target.clear()
                distant = (b for b in flocks if b["uWind"][1] != 8)
                self.silhouettes(program, stream, distant, cutoff)
            ctx.disable(gl.BLEND)
            surface.use(unit)
        ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
        reflections = (
            [crow for crow in picture["cast"] if crow["uPassing"][0] == 4]
            if mode in ("all", "alone")
            else []
        )
        shallow = common["uShallows"][0] > 0
        strait = common["uStrait"][3] != 0
        if reflections or shallow or strait:
            self.reflect(common, reflections)
        background = self.places(common, picture.get("lens"))
        if not (reflections or shallow or strait):
            background = dict(background, uSkim=(0, 0, 0, 0))
        background = self.clouds_above(background)
        blur = "uBorder" in background
        focus = bool(common["uFocus"][1])
        if blur:
            (self.lens if focus else self.target).use()
            if focus:
                self.lens.clear()
        else:
            self.back.use()
            self.back.clear()
        self.tune(self.land, background)
        self.triangle.render(gl.TRIANGLES, vertices=3)

        if visible:
            ctx.enable(gl.DEPTH_TEST)
            ctx.depth_func = "<="
            ctx.enable(gl.BLEND)
            self.tune(self.scouts, dict(background, uFlockLayer=0))
            for batch in flocks:
                portrait = close_flock and batch["uWind"][1] == 8
                if not portrait and batch["number"] > 500 and batch["uFlow"][3] < 2:
                    continue
                self.tune(self.scouts, batch)
                self.ordinary.render(gl.TRIANGLES, instances=batch["number"])
            ctx.disable(gl.DEPTH_TEST | gl.BLEND)
        actors = picture["cast"] if mode in ("all", "alone") else []
        if focus:
            self.draw_cast(
                self.lens, background, [c for c in actors if c["uPassing"][0] != 0]
            )
            self.draw_narrows(background, False)
            ctx.copy_framebuffer(self.target, self.lens)
            actors = [c for c in actors if c["uPassing"][0] == 0]
        if blur:
            self.back.use()
            self.back.clear()
            self.haze.build_mipmaps()
            self.haze.use(8)
            self.tune(self.defocus, dict(common, uBorder=background["uBorder"]))
            self.readout.render(gl.TRIANGLES, vertices=3)
        self.draw_cast(self.back, common, actors)
        if (
            mode in ("all", "alone")
            and common["uBrush"][1]
            and common["uBrush"][0] < 0.52
        ):
            ctx.enable(gl.DEPTH_TEST | gl.BLEND)
            ctx.blend_func = gl.ONE, gl.ONE_MINUS_SRC_ALPHA
            ctx.depth_func = "<="
            self.tune(self.spray, common)
            self.beads.render(gl.TRIANGLE_STRIP, vertices=4, instances=157)
            ctx.disable(gl.DEPTH_TEST | gl.BLEND)
        if mode == "all" and picture.get("vigil"):
            ctx.enable(gl.DEPTH_TEST)
            ctx.depth_func = "<="
            self.tune(self.rest, common)
            self.tune(self.rest, picture["vigil"])
            self.cast["ledge"].render(gl.TRIANGLES)
            if picture["vigil"].get("uDeparture", [0, 0, 0, 0])[3] < 0.5:
                self.cast["roost"].render(gl.TRIANGLES)
            ctx.disable(gl.DEPTH_TEST)
        if shallow:
            ctx.enable(gl.DEPTH_TEST)
            ctx.depth_func = "<="
            self.tune(self.reef, dict(common, uBelow=0.0))
            self.rocks.render(gl.TRIANGLES)
            ctx.disable(gl.DEPTH_TEST)
        if picture.get("trees"):
            self.draw_trees(common, picture["trees"])
        if strait and not focus:
            self.draw_narrows(common, False)
        ctx.copy_framebuffer(self.resolved, self.back)

    def read(self):
        w, h = self.size
        data = np.frombuffer(
            self.resolved.read(components=3, alignment=1), dtype="u1"
        ).reshape(h, w, 3)
        return np.ascontiguousarray(data[::-1, :, ::-1])

    def close(self):
        self.bridge.stdin.close()
        self.bridge.stdout.close()
        assert self.bridge.wait(timeout=10) == 0
        assert self.ctx.error == "GL_NO_ERROR"
        self.ctx.release()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("destination", type=Path)
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--moment", type=float, default=95)
    p.add_argument("--view", type=str)
    p.add_argument("--seed", type=int, default=9801)
    p.add_argument("--at", type=float, nargs="+", default=[0.0])
    p.add_argument("--locked", action="store_true")
    p.add_argument("--dim", action="store_true")
    p.add_argument("--reduced", action="store_true")
    p.add_argument("--mode", default="all")
    a = p.parse_args()
    a.destination.mkdir(exist_ok=True, parents=True)
    canvas = Scope(a.width, a.height)
    try:
        for v in a.at:
            shot = canvas.fetch(
                v,
                a.moment,
                a.view,
                a.seed,
                locked=a.locked,
                dim=a.dim,
                reduced=a.reduced,
            )
            canvas.paint(shot, a.mode)
            image = canvas.read()
            file = a.destination / f"{v:08.2f}.png"
            assert cv.imwrite(str(file), image, [cv.IMWRITE_PNG_COMPRESSION, 2])
            print(
                file.name,
                np.mean(image, axis=(0, 1)).round(2),
                np.round(shot["common"]["uLight"], 2),
                flush=True,
            )
    finally:
        canvas.close()


if __name__ == "__main__":
    main()
