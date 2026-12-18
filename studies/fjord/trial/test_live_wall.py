import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from live_wall import compare, geometry, held, panel_reference, reference_flags
from opening import snapshot


class LiveWall(unittest.TestCase):
    def test_an_initially_paused_bank_holds_both_cameras_on_the_first_tick(self):
        log = "paused=true cue=clock time=383600.0 submissions=1\n"
        frames = [
            {"submission": batch, "panel": panel, "world_s": 383600}
            for batch in (1, 2)
            for panel in (0, 1)
        ]
        self.assertEqual(held(log, frames, 2, paused=True), 383600)
        for partial in (frames[1:], frames[:-1]):
            with self.assertRaisesRegex(ValueError, "Missing"):
                held(log, partial, 2, paused=True)
        frames[-1]["world_s"] += 0.016
        with self.assertRaisesRegex(ValueError, "different times"):
            held(log, frames, 2, paused=True)

    def test_reference_gives_the_flock_the_same_panel_as_live_flight(self):
        mixed = [(1920, 1080, 60, 1), (1440, 900, 75, 1.25)]
        size, boxes = geometry(mixed, False)
        for order in (boxes, boxes[::-1]):
            self.assertEqual(
                reference_flags(size, order),
                ["--size", "3840x1350", "--portrait-area", "2400x1350+0+0"],
            )
        uhd = (3840, 2160, 60, 1)
        for count, stacked, target in [
            (1, False, ["--size", "3840x2160"]),
            (2, True, ["--size", "3840x4320", "--portrait-area", "3840x2160+0+0"]),
            (3, False, ["--size", "11520x2160", "--portrait-area", "3840x2160+3840+0"]),
        ]:
            self.assertEqual(reference_flags(*geometry([uhd] * count, stacked)), target)
        self.assertEqual(
            reference_flags((6720, 2160), [(0, 0, 3360, 800), (3360, 0, 6720, 2160)]),
            ["--size", "6720x2160", "--portrait-area", "3360x2160+3360+0"],
        )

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

    @patch("live_wall.subprocess.run")
    def test_panel_reference_checks_every_pixel_at_the_output_scale(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "panel.png"
            picture = Image.new("RGB", (96, 160), "white")
            picture.save(target)
            command = ["fjord", "still", "--size", "608x352", "--locked"]
            box = (464, 16, 608, 256)
            metrics = panel_reference(command, target, picture, box)
            self.assertEqual(
                run.call_args.args[0],
                command
                + [
                    "--panels",
                    "144x240+464+16",
                    "--panel-size",
                    "96x160",
                    "--output",
                    target,
                ],
            )
            self.assertEqual(metrics["compared"], (96, 160))
            self.assertEqual(metrics["peak"], 0)
            picture.putpixel((78, 114), (0, 0, 0))
            self.assertEqual(
                panel_reference(command, target, picture, box)["peak"], 255
            )
            Image.new("RGB", (144, 240), "white").save(target)
            with self.assertRaisesRegex(ValueError, "resolution"):
                panel_reference(command, target, picture, box)

    def test_only_the_private_compositor_can_be_sampled(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            snapshot({"WAYLAND_DISPLAY": "wayland-0"}, Path(tmp), 2, 1.5)
