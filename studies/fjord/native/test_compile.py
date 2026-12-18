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


if __name__ == "__main__":
    unittest.main()
