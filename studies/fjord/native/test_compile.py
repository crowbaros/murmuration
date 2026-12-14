import re
import tempfile
import unittest
from pathlib import Path

import compile as compiler


class Geometry(unittest.TestCase):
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
