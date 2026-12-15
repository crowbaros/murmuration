import unittest

from live_crossing import compare_crossings


class Crossing(unittest.TestCase):
    def setUp(self):
        self.left = [
            (0, 3820, 1000),
            (10_000_000, 3840, 1001),
            (20_000_000, 3860, 1002),
        ]

    def test_simultaneous_handoff_matches_at_the_first_right_column(self):
        result = compare_crossings(self.left, self.left)
        self.assertEqual(result["interval_ms"], 0)
        self.assertEqual(result["centre"], "once")
        self.assertEqual(result["gap_px"], 0)

    def test_time_without_a_centre_and_time_with_two_centres(self):
        other = [(t + 600_000, x, y) for t, x, y in self.left]
        absent = compare_crossings(self.left, other)
        double = compare_crossings(other, self.left)
        self.assertEqual(absent["centre"], "neither")
        self.assertEqual(double["centre"], "both")
        for result in (absent, double):
            self.assertEqual(result["interval_ms"], 0.6)
            self.assertAlmostEqual(result["gap_px"], (20**2 + 1) ** 0.5)

    def test_a_long_delay_counts_intervening_pictures(self):
        later = [(0, 3820, 1000), (15_000_000, 3839, 1000), (25_000_000, 3850, 1001)]
        earlier = [*self.left, (30_000_000, 3880, 1004)]
        result = compare_crossings(earlier, later)
        self.assertEqual(result["stamps"], (20_000_000, 15_000_000))
        self.assertEqual(result["interval_ms"], 15)
        self.assertAlmostEqual(result["gap_px"], (21**2 + 2**2) ** 0.5)

    def test_missing_crossings_hidden_centres_and_unknown_edges_fail(self):
        for other in (
            self.left[:1],
            [(0, 3800, 1), (20_000_000, 3839, 2)],
            [(0, 3839, 1), (2, 3840, 2), (3, 3839, 2), (4, 3841, 2)],
            [(0, 3839, 1), (10_000_000, 3840, 2160)],
            [(10_000_000, 3839, 1), (30_000_000, 3850, 2)],
            [(0, 3840, 1), (10_000_000, 3830, 1), (15_000_000, 3840, 1)],
            [(0, 3830, 1), (0, 3850, 1)],
        ):
            with self.subTest(other=other), self.assertRaises(ValueError):
                compare_crossings(self.left, other)
