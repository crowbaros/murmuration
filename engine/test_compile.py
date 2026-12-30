import re
import tempfile
import unittest
from pathlib import Path

import compile as compiler


class Geometry(unittest.TestCase):
    def test_scene_and_rendering_device_project_y_in_opposite_directions(self):
        block, _, _ = compiler.declarations()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for upright in (True, False):
                compiler.program(root, "nimbus", block, flip_y=upright)
                shader = (root / "nimbus.vert").read_text()
                self.assertEqual(
                    "scenePosition.y = -scenePosition.y;" in shader, upright
                )

    def test_optional_materials_preserve_the_original_shader_layout(self):
        block, fields, size = compiler.declarations()
        self.assertEqual(16 * (fields["uSeason"] + 1), size)
        original = block[: block.index("#ifdef SEASONAL")] + "};"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            alternate = root / "seasons"
            alternate.mkdir()
            for key in compiler.SEASONAL:
                with self.subTest(key=key):
                    slots = compiler.program(root, key, original)
                    plain = (root / f"{key}.frag.spv").read_bytes()
                    self.assertNotIn(b"uSeason", plain)
                    self.assertEqual(compiler.program(root, key, block), slots)
                    self.assertEqual((root / f"{key}.frag.spv").read_bytes(), plain)
                    seasonal = compiler.program(
                        alternate, key, "#define SEASONAL\n" + block
                    )
                    self.assertEqual(seasonal, slots)
                    material = (alternate / f"{key}.frag.spv").read_bytes()
                    self.assertIn(b"uSeason", material)
                    self.assertNotEqual(material, plain)

    def test_centroid_inputs_match_the_vertex_outputs(self):
        block, _, _ = compiler.declarations()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            compiler.program(root, "flight", block)
            self.assertEqual(
                compiler.centroid_locations(root, "flight"),
                ["0", "1", "3", "4", "5", "6", "7"],
            )
            vertex = root / "flight.vert"
            vertex.write_text(vertex.read_text().replace("centroid out", "out", 1))
            with self.assertRaisesRegex(ValueError, "Centroid.*flight"):
                compiler.centroid_locations(root, "flight")

    def test_every_fragment_writes_the_only_colour_attachment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            compiler.prepare(root)
            for key in compiler.STAGES:
                with self.subTest(key=key):
                    shader = (root / f"{key}.frag").read_text()
                    outputs = re.findall(r"layout\(location=(\d+)\) out vec4 ", shader)
                    self.assertEqual(outputs, ["0"])

    def test_coast_keeps_the_cloud_veil_without_mountain_lighting_after_the_exit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            compiler.prepare(root)
            shader = (root / "coast.frag").read_text()
            branch = shader.index("if (uThermal.z <= .0001)")
            clouds = shader.index("vec4 clouds =", branch - 500)
            lighting = shader.index("float distance =", branch)
            self.assertLess(clouds, branch)
            self.assertLess(branch, lighting)
            self.assertIn(
                "coastView * (1. - clouds.a) + clouds.rgb", shader[branch:lighting]
            )

    def test_stratus_fades_to_zero_before_skipping_the_mountain_tail(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            compiler.prepare(root)
            shader = (root / "stratus.frag").read_text()
            branch = shader.index("if (uThermal.z <= .0001 && uSummit.w <= .05)")
            sampling = shader.index("vec2 uv = gl_FragCoord.xy / uPixels")
            self.assertLess(branch, sampling)
            self.assertIn("result = vec4(0.);", shader[branch:sampling])
            self.assertIn("smoothstep(.05, .11, uSummit.w)", shader[sampling:])
            self.assertIn(
                "vec4(shoulder(colour), 1. - remaining) * veil", shader[sampling:]
            )


if __name__ == "__main__":
    unittest.main()
