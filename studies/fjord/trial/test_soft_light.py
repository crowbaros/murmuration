"""Check both image scales and the time spanned by each lighting measurement."""

import io
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

import check_soft_light as light
from check_soft_light import FPS, brightness, summary


class SoftLightTest(unittest.TestCase):
    def test_moonlight_uses_the_same_scheduled_launch_for_all_three_runs(self):
        player = Path("player")
        rows = Mock()
        streams = []

        def record(command):
            streams.append(command)
            return nullcontext(io.BytesIO(bytes(4 * FPS)))

        with (
            patch.multiple(light, WIDTH=1, HEIGHT=1, FRAMES=FPS),
            patch.object(light, "recording", side_effect=record),
        ):
            light.compare((player,) * 3, Path("pack"), rows, moonlight=True)
        self.assertEqual(len(streams), 6)
        for i, args in enumerate(streams):
            self.assertIn("--from-launch", args)
            self.assertNotIn("--cue", args)
            self.assertEqual(args[args.index("--at") + 1], "47")
            self.assertEqual("--locked" in args, i >= 3)
            self.assertEqual("--soft-light" in args, i % 3 == 2)
        self.assertEqual(rows.writerow.call_count, 5)

    def test_odd_join_counts_one_pixel_once_and_keeps_the_whole_canvas(self):
        whole = np.zeros((540, 960, 4), dtype="uint8")
        split = whole.copy()
        split[71, 416, :3] = [3, 41, 17]
        split[521, 959, 0] = 50
        result = light.panel_delta(whole, split)
        self.assertEqual(result["changed_pixels"], 2)
        self.assertEqual(result["peak_rgb"], 50)
        self.assertEqual((result["peak_x"], result["peak_y"]), (959, 521))
        self.assertEqual(result["edge_peak"], 41)
        self.assertEqual(result["edge_over_5"], 1)
        self.assertAlmostEqual(result["edge_mean"], 41 / (16 * 540))

    def test_an_uneven_seam_or_a_lost_alpha_value_fails_the_panel_check(self):
        whole = np.zeros((540, 960, 4), dtype="uint8")
        split = whole.copy()
        split[23, 2, 3] = 1
        with self.assertRaisesRegex(ValueError, "alpha"):
            light.panel_delta(whole, split)
        split[:] = whole
        split[:9, 417, 2] = 6
        with self.assertRaisesRegex(AssertionError, "seam"):
            light.panel_delta(whole, split)

    def test_compare_finishes_both_cameras_and_flags_a_one_level_difference(self):
        players = Path("player"), Path("player"), Path("earlier")
        rows = Mock()
        streams = []

        def record(command):
            streams.append(command)
            data = bytes([1 if len(streams) == 3 else 0]) + bytes(4 * FPS - 1)
            return nullcontext(io.BytesIO(data))

        with (
            patch.multiple(
                light, SHOTS={"cue": "--cue eclipse"}, WIDTH=1, HEIGHT=1, FRAMES=FPS
            ),
            patch.object(light, "recording", side_effect=record),
            self.assertRaisesRegex(SystemExit, "raw pictures differ"),
        ):
            light.compare(players, Path("pack"), rows)
        self.assertEqual([s[0] for s in streams], [p.resolve() for p in players] * 2)
        self.assertEqual(["--locked" in s for s in streams], [False] * 3 + [True] * 3)
        self.assertFalse(any("--soft-light" in s for s in streams))
        results = [c.args[0] for c in rows.writerow.call_args_list[1:]]
        self.assertEqual(len(results), 4)
        self.assertEqual(results[1][7:11], (1, 1, 1, 0))
        self.assertEqual(results[-1][0], "cue-shore")

    def test_black_white_and_middle_grey_are_distinct_in_linear_light(self):
        for code, relative in (
            (0, 0),
            (10, 10 / 255 / 12.92),
            (128, 0.21586050011389926),
            (255, 1),
        ):
            frame = np.full((4, 8, 4), code, dtype="uint8")
            frame[:, ::2, 3] = 255 - code
            luma, linear = brightness(frame)
            np.testing.assert_allclose(luma, [code] * 5, atol=1e-12)
            np.testing.assert_allclose(linear, [relative] * 5, atol=1e-12)

    def test_changing_one_corner_and_both_luma_and_luminance_weights(self):
        frame = np.zeros((4, 6, 4), dtype="uint8")
        frame[:2, :3, 0] = 255
        frame[:2, 3:, 1] = 255
        frame[2:, :3, 2] = 255
        expected = np.array([0.25, 0.2126, 0.7152, 0.0722, 0.0])
        luma, linear = brightness(frame)
        np.testing.assert_allclose(linear, expected)
        np.testing.assert_allclose(luma, expected * 255)
        # One white pixel in a six-pixel quadrant lifts its mean by 1/6.
        frame[-1, -1, :3] = 255
        _, after = brightness(frame)
        np.testing.assert_allclose(after - linear, [1 / 24, 0, 0, 0, 1 / 6])

    def test_linearize_each_pixel_before_averaging(self):
        frame = np.zeros((2, 4, 4), dtype="uint8")
        frame[:, ::2] = 255
        luma, linear = brightness(frame)
        np.testing.assert_allclose(luma, 127.5)
        np.testing.assert_allclose(linear, 0.5)

    def test_one_second_is_thirty_intervals(self):
        samples = np.ones((2 * FPS, 5))
        samples[1 : FPS + 1] = 0
        samples[-1] = (2, 4, 4, 0, 0)
        self.assertEqual(summary(samples), (0, 2, 1, 2, FPS - 1, 4))
