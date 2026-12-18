import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
from PIL import Image

from screening import iris


class Iris(unittest.TestCase):
    @staticmethod
    def survey():
        return np.tile([[0.405, 0.38], [0.53, 0.385]], (len(iris.SURVEY), 1, 1))

    def test_the_shutter_and_the_screening_share_one_clock(self):
        self.assertEqual(iris.COUNT, 30 * 60)
        self.assertEqual(iris.RATE, 60)
        self.assertEqual(
            [iris.flight_frame(i) for i in iris.MARKS],
            [600, 705, 840, 922, 965, 1054, 1194],
        )
        self.assertTrue(set(iris.MARKS) <= set(iris.SAMPLES))
        self.assertEqual((iris.SAMPLES[0], iris.SAMPLES[-1]), (0, 1799))
        for frame in range(iris.COUNT):
            self.assertAlmostEqual(
                iris.world_time(frame), 386539.55 + frame / 180, places=9
            )
        for frame in (-1, iris.COUNT, float("nan")):
            with self.assertRaises(ValueError):
                iris.flight_frame(frame)

    def test_lens_preserves_aspect_and_maps_focus_to_the_middle(self):
        for width, height in ((2.4, 1), (1.2, 0.5), (0.33, 2.7)):
            world = [0.211, 0.475, width, height]
            self.assertEqual(iris.lens(world, (0.5, 0.5, 1)), world)
            x, y, w, h = iris.lens(world, (0.375, 0.765, 8))
            self.assertAlmostEqual(w / h, width / height)
            self.assertAlmostEqual(x, world[0] - 0.125 * width)
            self.assertAlmostEqual(y, world[1] + 0.265 * height)
            self.assertAlmostEqual(w, width / 8)
        for value in (0, 0.5, 13, np.inf, np.nan):
            with self.assertRaises(ValueError):
                iris.lens(world, (0.4, 0.5, value))
        for bad in (0, -0.1, np.nan, np.inf):
            with self.assertRaises(ValueError):
                iris.lens([0, 0.5, bad, 1], (0.4, 0.5, 2))

    def test_the_camera_follows_a_turn_without_following_individual_wingbeats(self):
        path = self.survey()
        path[::2, :, :] += 0.002
        path[1::2, :, :] -= 0.002
        focus = iris.guide(path)
        np.testing.assert_allclose(focus(840), self.survey()[0], atol=0.00001)
        for frame in range(iris.COUNT):
            self.assertEqual(iris.aim(focus, "shore", frame), (0.464, 0.412, 1.51))
        np.testing.assert_allclose(iris.aim(focus, "brow", 0), (0.5, 0.5, 1))
        np.testing.assert_allclose(iris.aim(focus, "brow", 1799), (0.5, 0.5, 1))
        x, y, r = iris.aim(focus, "brow", 720)
        for u, v in focus(840):
            self.assertLess(abs((u - x) * r), 0.31)
            self.assertLess(abs((v - y) * r), 0.06)
        x, y, r = iris.aim(focus, "glint", 720)
        np.testing.assert_allclose((x, y), focus(840)[0])
        self.assertAlmostEqual(r, 11.534)
        for n in (1050, 1095):
            x, y, r = iris.aim(focus, "glint", n)
            far = focus(iris.flight_frame(n))[1]
            self.assertLess(abs(far[0] - x) * r, 0.43)
        with self.assertRaises(ValueError):
            iris.aim(focus, "other", 0)

    def test_projection_needs_an_unbroken_track_of_both_eyes(self):
        with self.assertRaises(ValueError):
            iris.guide(self.survey()[:-1])
        for v in (0, 1, -0.4, np.nan):
            data = self.survey()
            data[60, 1, 0] = v
            with self.assertRaises(ValueError):
                iris.guide(data)
        atlas = SimpleNamespace(
            Tracks=Mock(), eye=np.ones(1640, dtype=bool), y=np.ones(1640)
        )
        with self.assertRaisesRegex(ValueError, "820"):
            iris.survey(None, atlas)
        atlas.y[:820] = -1
        camera = Mock()
        camera.fetch.return_value = {
            "common": {},
            "flocks": [{"uWind": [0, 8], "number": 38170}],
        }
        atlas.Tracks.return_value.positions.return_value = (None, np.zeros(1640))
        with self.assertRaisesRegex(ValueError, "lost"):
            iris.survey(camera, atlas)

    def test_every_exposure_is_an_independent_camera_projection(self):
        focus = iris.guide(self.survey())
        for angle in iris.ANGLES:
            camera = Mock()
            shutter = Mock()
            camera.fetch.side_effect = lambda *a, **kw: {
                "common": {"uWorld": [0.11, 0.48, 2.4, 1]},
                "cast": [],
                "vigil": [],
                "flocks": [{"number": 38170, "uWind": [0, 8]}],
            }
            iris.exposure(camera, shutter, [-0.002, 0.002], focus, angle, 720)
            self.assertEqual(shutter.add.call_count, 2)
            shutter.finish.assert_called_once_with(2)
            self.assertEqual(camera.paint.call_count, 2)
            for dt, fetch, paint in zip(
                [-0.002, 0.002],
                camera.fetch.call_args_list,
                camera.paint.call_args_list,
                strict=True,
            ):
                self.assertAlmostEqual(fetch.args[0], 386543.55 + dt / 3)
                self.assertEqual(fetch.args[1], 0)
                self.assertEqual(fetch.kwargs["locked"], angle == "shore")
                self.assertTrue(paint.kwargs["close_flock"])
                common = paint.args[0]["common"]
                self.assertEqual(common["uWorld"], common["uView"])
                self.assertLess(common["uView"][3], 0.7)

    def test_dense_feathers_are_compared_over_the_same_five_pixel_cells(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wing.png"
            size = (100, 40)
            positions = np.indices(size[::-1])
            image = np.uint8(((positions[1] // 5) % 2) * 255)
            Image.fromarray(image).convert("RGB").save(path)
            correct = np.repeat(image[::5, ::5, None], 3, axis=-1)
            frames = {1: correct, 0: np.roll(correct, 1, axis=1), 2: 255 - correct}
            result = iris.compare(path, size, frames, 1, 3)
            self.assertEqual(result["mean"], 0)
            self.assertEqual(result["nearest"], 255)
            frames[0] = correct
            frames[1] = np.where(correct < 100, 1, 254).astype("u1")
            with self.assertRaisesRegex(ValueError, "Frame differs"):
                iris.compare(path, size, frames, 1, 3)
            frames[0] = 255 - correct
            frames[1] = np.where(correct < 100, 3, 252).astype("u1")
            with self.assertRaisesRegex(ValueError, "Frame differs"):
                iris.compare(path, size, frames, 1, 3)
            with self.assertRaisesRegex(ValueError, "Wrong picture"):
                iris.compare(path, (50, 40), frames, 1, 3)
            del frames[1]
            with self.assertRaisesRegex(ValueError, "Missing decoded"):
                iris.compare(path, size, frames, 1, 3)
            self.assertEqual(iris.adjacent(0, 3), [1])
            self.assertEqual(iris.adjacent(2, 3), [1])
