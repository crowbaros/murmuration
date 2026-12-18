import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from opening import grab, landscape, reduced


class Opening(unittest.TestCase):
    def test_black_then_same_landscape(self):
        target = np.zeros((135, 240, 3), dtype=np.int16)
        target[:80, :, :] = (148, 152, 162)
        target[80:, :, :] = (20, 32, 52)
        self.assertIsNone(landscape(np.zeros_like(target), target))
        self.assertEqual(landscape(target + 1, target), 1)
        for picture in (target[::-1], np.full_like(target, 45), target + 2):
            with self.assertRaisesRegex(ValueError, "before Blue hour"):
                landscape(picture, target)

    def test_size_and_signed_reduction(self):
        with self.assertRaisesRegex(ValueError, "opening size"):
            reduced(Image.new("RGB", (1280, 720)))
        white = reduced(Image.new("RGB", (1920, 1080), "white"))
        self.assertEqual(white.shape, (135, 240, 3))
        self.assertEqual((0 - white).min(), -255)

    def test_never_sample_an_existing_display(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            env = {
                "WLR_BACKENDS": "headless",
                "XDG_RUNTIME_DIR": tmp,
                "WAYLAND_DISPLAY": "wayland-1",
            }
            for display in ("wayland-1", "../wayland-1", "/wayland-1"):
                with self.assertRaisesRegex(ValueError, "private compositor"):
                    grab({**env, "WAYLAND_DISPLAY": display}, runtime)
