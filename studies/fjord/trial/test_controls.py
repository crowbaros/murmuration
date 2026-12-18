import unittest

import numpy as np

from controls import agreement, held_time


class LiveControls(unittest.TestCase):
    def test_a_frozen_turn_requires_consecutive_samples_then_cues_and_the_clock(self):
        start = [1083, 1090, 1095, 1100, 1104]
        turn = [1105.72] * 8
        tail = [
            1106,
            590.01,
            691.05,
            386529.63,
            7632.03,
            386529.72,
            1810528.12,
            1275.1,
            30000000,
            30000000.3,
        ]
        times = [1083, 1087, 1090, 1095, 1100, 1104] + turn + tail
        self.assertEqual(held_time(times, 30000000.2), 1105.72)
        for bad in (
            [],
            start + turn + tail,
            times[:-2],
            times[:-4] + tail[-3:],
            times[:-6] + tail[-5:],
            times[:-4] + [386530.58] + tail[-3:],
            times[:6] + turn[:4] + [1105.73] + turn[4:] + tail,
            times[:6] + [1102] * 8 + tail,
            times + [float("nan")],
        ):
            with self.assertRaises(ValueError):
                held_time(bad, 30000000.2)
        with self.assertRaises(ValueError):
            held_time(times, 30000006)

    def test_live_agreement_limits_both_exposure_and_local_errors(self):
        image = np.full((10, 10, 3), 122, np.int16)
        self.assertEqual(agreement(image, image - 1), {"mean_rgb": 1, "peak": 1})
        with self.assertRaises(ValueError):
            agreement(image, image + 2)
        mark = image.copy()
        mark[3, 4, 0] = 105
        with self.assertRaises(ValueError):
            agreement(image, mark)
