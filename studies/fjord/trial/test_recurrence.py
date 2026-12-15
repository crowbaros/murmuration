import math
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from screening.recurrence import closest, compare, thumbnails


class Recurrence(unittest.TestCase):
    def test_seconds_in_a_sheet_run_left_to_right_then_down(self):
        sheet = Image.new("RGB", (15, 6))
        for i in range(15):
            x = i % 5 * 3
            y = i // 5 * 2
            sheet.paste((17 * i, 255 - 17 * i, i), (x, y, x + 3, y + 2))
        pictures = thumbnails(sheet, (1, 1))
        self.assertEqual(pictures.shape, (15, 3))
        self.assertEqual(pictures[9].tolist(), [153, 102, 9])
        self.assertEqual(pictures[14].tolist(), [238, 17, 14])

    def test_a_shifted_repeat_is_found_even_at_the_end_of_the_visit(self):
        a = np.array(
            [[0], [255], [2], [75], [3], [100], [255], [2], [75]], dtype=np.uint8
        )
        check = closest(a, a, 3, same=True)
        self.assertEqual(check["comparisons"], 10)
        self.assertEqual(check["identical"], 1)
        self.assertEqual((check["first_s"], check["second_s"]), (1, 6))
        self.assertEqual(check["minimum_rmse"], 0)
        b = np.array([[2], [75], [3], [60]], dtype=np.uint8)
        check = closest(a, b, 3, same=False)
        self.assertEqual(check["comparisons"], 14)
        self.assertEqual((check["first_s"], check["second_s"]), (2, 0))

    def test_one_day_and_one_week_are_compared_with_the_same_camera(self):
        def flight(key):
            return {
                "sheets": {
                    mode: (key, mode) for mode in ("open", "quiet", "shore", "still")
                }
            }

        book = {
            **flight("first"),
            "returns": {"day": flight("day"), "week": flight("week")},
        }
        colors = {"open": 0, "quiet": 30, "shore": 60, "still": 90}

        def visit(folder, source):
            key, mode = source
            self.assertEqual(folder.name, "clock" if key == "first" else key)
            level = colors[mode] + {"first": 0, "day": 1, "week": 2}[key]
            return np.full((120, 3), level, dtype=np.uint8)

        with (
            patch("screening.recurrence.load", return_value=book),
            patch("screening.recurrence.sha", return_value="pack"),
            patch("screening.recurrence.visit", side_effect=visit),
        ):
            records = list(compare(Path("show"), Path("pack")))
        self.assertEqual(len(records), 24)
        for r in records:
            if r["first"] == r["second"]:
                self.assertEqual(r["identical"], 1)
                self.assertEqual(r["comparisons"], 1)
            else:
                self.assertEqual(r["identical"], 0)
                self.assertEqual(r["comparisons"], 61**2)
                self.assertIn(r["minimum_rmse"], (1.0, 2.0))

    def test_overlap_never_counts_as_a_second_visit(self):
        held = np.zeros((7, 3), dtype=np.uint8)
        mark = closest(held, held, 3, same=True)
        self.assertEqual(mark["identical"], 3)
        self.assertEqual(mark["second_s"], 3)
        with self.assertRaises(ValueError):
            closest(held, held, 4, same=True)

    def test_every_start_and_colour_contributes_to_the_distance(self):
        rng = np.random.default_rng(92092)
        a = rng.integers(256, size=(31, 9), dtype=np.uint8)
        for same in (True, False):
            b = a if same else rng.integers(256, size=(29, 9), dtype=np.uint8)
            n = 7
            pairs = {}
            for i, j in product(range(len(a) - n + 1), range(len(b) - n + 1)):
                if same and j - i < n:
                    continue
                delta = a[i : i + n].astype(float) - b[j : j + n]
                pairs[i, j] = math.sqrt(float(np.square(delta).mean()))
            check = closest(a, b, n, same=same)
            self.assertEqual(check["comparisons"], len(pairs))
            self.assertEqual(
                (check["first_s"], check["second_s"]), min(pairs, key=pairs.get)
            )
            self.assertAlmostEqual(check["minimum_rmse"], min(pairs.values()), places=6)
            self.assertAlmostEqual(
                check["median_rmse"], float(np.median(list(pairs.values()))), places=6
            )
