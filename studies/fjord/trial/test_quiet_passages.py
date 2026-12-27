import io
import unittest

import numpy as np

from quiet_passages import BLOCK, BLOCKS, VIEWS, measure, passages, pictures


class QuietPassages(unittest.TestCase):
    def test_luma_and_direction_of_change_use_signed_components(self):
        data = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0])
        frames = list(pictures(io.BytesIO(data), 2, 2, 1))
        np.testing.assert_allclose(frames[0], [[0.2126 * 255, 0.7152 * 255]], rtol=1e-6)
        (row,), _ = measure(frames, 2)
        self.assertAlmostEqual(
            row["mean_step"], (0.2126 + 0.7152 - 0.0722) * 255 / 2, places=4
        )
        with self.assertRaisesRegex(ValueError, "Extra"):
            list(pictures(io.BytesIO(data), 1, 2, 1))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            list(pictures(io.BytesIO(data[:-1]), 2, 2, 1))

    def test_one_large_pan_between_blocks_is_not_part_of_either_block(self):
        frames = [np.full((1, 2), n, np.float32) for n in (40, 38, 41, 121, 120, 121)]
        (a, b), light = measure(frames, 3)
        self.assertEqual((a["mean_step"], b["mean_step"]), (2.5, 1))
        self.assertEqual((a["peak_frame"], b["peak_frame"]), (2, 4))
        self.assertEqual(light["bright_frames"], 0)
        self.assertIsNone(light["first_frame"])
        with self.assertRaisesRegex(ValueError, "whole"):
            measure(frames[:-1], 3)

    def test_bright_samples_stay_in_place_across_blocks(self):
        frames = [np.full((2, 3), 204, np.float32) for _ in range(8)]
        for i in range(2, 7):
            frames[i][1, 2] = 205
        frames[4][0, 1] = 255
        frames[5][0, 0] = 255
        frames[7][0, 2] = 255
        _, light = measure(frames, 4)
        self.assertEqual(
            light,
            {
                "bright_frames": 5,
                "first_frame": 2,
                "row": 1,
                "column": 2,
                "peak_bright_cells": 2,
            },
        )

    def test_picks_one_joint_minimum_per_four_minutes_and_breaks_ties_early(self):
        groups = {
            view: [{"start_frame": i * BLOCK, "mean_step": 3.0} for i in range(BLOCKS)]
            for view in VIEWS
        }
        groups[VIEWS[0]][0]["mean_step"] = 0
        for view in VIEWS:
            groups[view][3]["mean_step"] = 2
        rows = passages(groups)
        self.assertEqual(
            [r["start_s"] for r in rows if r["selected"]], [90, 240, 480, 720, 960]
        )
        self.assertEqual(rows[0]["joint"], 2.25)
        with self.assertRaisesRegex(ValueError, "both cameras"):
            passages({VIEWS[0]: groups[VIEWS[0]]})
        groups[VIEWS[2]][1]["start_frame"] -= 1
        with self.assertRaisesRegex(ValueError, "Mismatched time"):
            passages(groups)
        with self.assertRaisesRegex(ValueError, "twenty-minute"):
            passages({k: v[:1] for k, v in groups.items()})


if __name__ == "__main__":
    unittest.main()
