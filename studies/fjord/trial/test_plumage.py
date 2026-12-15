import unittest

from plumage import PAIRS, SHOTS, check, order


class Plumage(unittest.TestCase):
    def test_each_player_starts_half_the_pairs(self):
        draws = list(order())
        self.assertEqual(len(draws), 2 * PAIRS)
        for i in range(PAIRS):
            pair = draws[i * 2 : i * 2 + 2]
            self.assertEqual(pair[0][0], i + 1)
            self.assertEqual(pair[1][0], i + 1)
            self.assertEqual({v for _, v in pair}, {"trial", "feathered"})
            self.assertEqual(pair[i % 2][1], "trial")

    def test_reject_different_flight_or_missing_measurements(self):
        shot = SHOTS[0]
        data = {
            "gpu_samples": shot.frames,
            "buffers": [shot.size],
            "detail": [{"frame": 0, "detail": "Full"}],
            "sequence": "a",
        }
        self.assertEqual(check(shot, data, None), "a")
        self.assertEqual(check(shot, data, "a"), "a")
        for edit in (
            {"sequence": "b"},
            {"gpu_samples": shot.frames - 1},
            {"buffers": [(1920, 1080)]},
            {"detail": []},
        ):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                check(shot, data | edit, "a")
