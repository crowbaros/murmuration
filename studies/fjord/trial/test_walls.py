import unittest

import numpy as np

from crossing import HEIGHT, MIDDLE, delta, project
from walls import compare


class Wall(unittest.TestCase):
    def setUp(self):
        self.base = np.full((40, 80, 3), 16, dtype=np.uint8)
        self.tiled = self.base.copy()
        self.tiled[:, 30:36] = 0
        self.layout = ((80, 40), ((0, 0, 30, 40), (36, 0, 44, 40)))

    def test_measures_both_sides_of_a_gap(self):
        self.tiled[10, 29, 2] += 1
        self.tiled[10, 36, 1] -= 3
        self.tiled[10, 44, 0] += 4
        stats = compare(self.base, self.tiled, *self.layout)
        self.assertEqual(stats["edge_px"], 16 * 40)
        self.assertEqual(stats["px"], 74 * 40)
        self.assertEqual(stats["edge"], 3)
        self.assertEqual(stats["peak"], 4)
        self.assertAlmostEqual(stats["edge_avg"], 4 / (16 * 40))
        self.assertAlmostEqual(stats["mean"], 8 / (74 * 40))

    def test_stacked_panels(self):
        panels = ((0, 0, 80, 20), (0, 20, 80, 20))
        self.tiled = self.base.copy()
        self.tiled[19:21, 20, 1] += 2
        stats = compare(self.base, self.tiled, (80, 40), panels)
        self.assertEqual(stats["edge_px"], 16 * 80)
        self.assertEqual(stats["edge"], 2)
        self.assertAlmostEqual(stats["edge_avg"], 4 / (16 * 80))

    def test_uncovered_pixels_and_missing_strips(self):
        self.tiled[0, 33, 0] = 1
        with self.assertRaisesRegex(AssertionError, "gap"):
            compare(self.base, self.tiled, *self.layout)
        self.tiled[:, 29:36, :] = 0
        with self.assertRaisesRegex(AssertionError, "seam"):
            compare(self.base, self.tiled, *self.layout)
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            compare(self.base, self.base, (80, 40), ((0, 0, 70, 40), (60, 0, 20, 40)))

    def test_one_bad_frame_at_the_join_is_visible(self):
        strip = np.zeros((2160, 128, 4), dtype=np.uint8)
        other = strip.copy()
        other[:, 64, 3] = 255
        other[16, 63, 1] = 2
        self.assertEqual(delta(strip, other)["edge_peak"], 2)
        other[:50, 64, 1] = 255
        with self.assertRaisesRegex(AssertionError, "Moving seam"):
            delta(strip, other)

    def test_reflected_witness_does_not_count_as_a_crossing(self):
        sample = {
            "common": {"uView": [0, 0.786, 2, 1]},
            "cast": [
                {"uPassing": [4], "uCentre": [0, 9, -5.3, 0.535]},
                {"uPassing": [0], "uCentre": [0, 9, 5.3, 0.535]},
            ],
        }
        self.assertEqual(project(sample), [MIDDLE, HEIGHT / 2])
        sample["cast"][-1]["uCentre"][1] = -1
        with self.assertRaisesRegex(ValueError, "projection"):
            project(sample)
