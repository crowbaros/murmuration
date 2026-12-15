import tempfile
import unittest
from pathlib import Path

from PIL import Image

from live_wall import compare, geometry, held
from opening import snapshot


class LiveWall(unittest.TestCase):
    def test_same_logical_horizon_across_mixed_scales_and_a_vertical_join(self):
        portrait = [(3840, 2160, 60, 1.5), (1440, 2560, 60, 1.25)]
        self.assertEqual(
            geometry(portrait, False),
            ((5568, 3072), [(0, 0, 3840, 2160), (3840, 0, 5568, 3072)]),
        )
        self.assertEqual(
            geometry([(3840, 2160, 60, 1)] * 2, True),
            ((3840, 4320), [(0, 0, 3840, 2160), (0, 2160, 3840, 4320)]),
        )

    def test_both_cameras_hold_the_same_instant_on_every_output(self):
        log = "paused=true cue=great time=700.1 submissions=4\npaused=true cue=great time=700.1 submissions=6\n"
        frames = [
            {"submission": batch, "panel": panel, "world_s": 700.1}
            for batch, panel in ((5, 0), (6, 1), (7, 0), (7, 1))
        ]
        self.assertEqual(held(log, frames, 2), 700.1)
        with self.assertRaises(ValueError):
            held(log, frames[1:], 2)
        frames[2]["world_s"] = 700.2
        with self.assertRaises(ValueError):
            held(log, frames, 2)

    def test_compare_full_pixels_and_the_resampled_portrait(self):
        whole = Image.new("RGB", (256, 128))
        whole.paste("white", (128, 0, 256, 128))
        white = Image.new("RGB", (128, 128), "white")
        portrait = Image.new("RGB", (96, 96), "white")
        crop = (128, 0, 256, 128)
        self.assertEqual(compare(whole, white, crop)["peak"], 0)
        self.assertEqual(compare(whole, portrait, crop)["mean"], 0.0)
        for wrong in ((0, 0, 128, 128), (118, 0, 246, 128)):
            with self.assertRaises(ValueError):
                compare(whole, white, wrong)

    def test_only_the_private_compositor_can_be_sampled(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            snapshot({"WAYLAND_DISPLAY": "wayland-0"}, Path(tmp), 2, 1.5)
