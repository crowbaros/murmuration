import unittest

import numpy as np

from minute_pairs import compare, ranges


class SameMinute(unittest.TestCase):
    def test_neighbouring_windows_share_their_boundary_picture(self):
        self.assertEqual(ranges([[0, 60], [1, 63], [150, 210]]), [(0, 124), (150, 271)])
        self.assertEqual(ranges([]), [])
        with self.assertRaises(ValueError):
            compare({}, 4, 63)

    def test_constant_brightness_shift_cannot_disguise_repeated_motion(self):
        def series(origin, lift):
            return {
                origin + i: (i + lift, np.full((2, 4, 3), i + lift, dtype=np.uint8))
                for i in range(61)
            }

        frames = series(0, 0) | series(100, 0) | series(200, 64)
        same = compare(frames, 0, 100)
        self.assertEqual(same["identical_frames"], 60)
        self.assertEqual(same["picture_rmse"], 0)
        lifted = compare(frames, 0, 200)
        self.assertEqual(lifted["identical_frames"], 0)
        self.assertEqual(lifted["picture_rmse"], 64)
        self.assertEqual(lifted["change_rmse"], 0)
        self.assertEqual(lifted["identical_changes"], 60)
        frames[260][1][0, 0, :] = 0
        altered = compare(frames, 0, 200)
        self.assertGreater(altered["change_rmse"], 0)
        self.assertEqual(altered["identical_changes"], 59)
