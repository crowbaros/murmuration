import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import shaders


class Materials(unittest.TestCase):
    def test_vulkan_stages_use_dense_descriptors_and_declared_entry_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layout = shaders.prepare(root)
            for name, pair in layout["programs"].items():
                self.assertEqual(pair["frag"]["mask"], 1)
                for index, ext in enumerate(("vert", "frag")):
                    with self.subTest(name=name, ext=ext):
                        meta = pair[ext]
                        path = root / f"{name}.{ext}.spv"
                        data = path.read_bytes()
                        entry = f"main_{len(data):08x}_{meta['crc']:08x}"
                        self.assertIn(entry.encode(), data)
                        listing = subprocess.check_output(
                            ["spirv-dis", "--raw-id", path], text=True
                        )
                        self.assertIn(f'"{entry}"', listing)
                        count = len(meta["bindings"])
                        ids = sorted(int(n) for _, n in shaders.SLOTS.findall(listing))
                        self.assertEqual(ids, list(range(count)))
                        self.assertEqual(
                            re.findall(r"DescriptorSet (\d+)", listing),
                            [str(index)] * count,
                        )
                        self.assertNotIn("uniforms", meta["bindings"][1:])
            self.assertEqual(layout["programs"]["rest"]["vert"]["mask"], 255)
            self.assertEqual(layout["programs"]["display"]["vert"]["mask"], 0)
            self.assertEqual(layout["programs"]["birds"]["vert"]["mask"], 231)
            self.assertEqual(
                layout["programs"]["reduce"]["frag"]["bindings"], ["clamp", "source"]
            )

    def test_pines_keep_the_full_signed_normal_for_the_waterfall_and_strait(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shaders.prepare(folder)
            forest = (folder / "pines.vert").read_text()
            shore = (folder / "bank.vert").read_text()
            self.assertIn("in ivec4 rawaNormal;", forest)
            self.assertIn("in uvec4 rawaNormal;", shore)
