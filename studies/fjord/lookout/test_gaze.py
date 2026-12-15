import unittest

import numpy as np

import gaze
from choreography import FPS, SECONDS, membrane


class Eye(unittest.TestCase):
    def test_landmarks_match_the_rig(self):
        for track, n, x, y in [
            ("fixed", 99, 2294, 267),
            ("fixed", 339, 2239, 285),
            ("detail", 99, 1958, 471),
            ("detail", 339, 1760, 541),
            ("moving", 190, 2312, 282),
        ]:
            u, v, _ = gaze.project(n / FPS, track)
            with self.subTest(camera=track, frame=n):
                self.assertAlmostEqual(u * 3840, x, delta=1)
                self.assertAlmostEqual(v * 1600, y, delta=1)

    def test_the_eye_stays_inside_the_crop(self):
        for readings in gaze.cameras().values():
            for sample in readings:
                x, y, s = gaze.window(sample)
                self.assertGreaterEqual(min(x, y), 0)
                self.assertLessEqual(max(x, y) + s, 1)
                self.assertGreater(s, 0)
                self.assertLess(s, 1)
                self.assertAlmostEqual((sample[0] - x) / s, 0.402, places=5)
                self.assertAlmostEqual((sample[1] - y) / s, 0.455, places=5)

    def test_measure_only_the_eye(self):
        frame = np.ones((200, 480, 3), np.uint8)
        frame[90:110, 229:251, :] = 80
        sample = gaze.eye(frame, (0.5, 0.5, 0.02))
        self.assertAlmostEqual(sample, 80)

    def test_two_blind_intervals(self):
        signal = np.array([membrane(i / FPS) for i in range(FPS * SECONDS)])
        result = gaze.blinks(7 + signal * 88)
        self.assertEqual(result, [[188, 193], [514, 518]])
        for unusable in [
            signal,
            np.ones_like(signal),
            np.roll(signal * 80, 6),
            np.full_like(signal, np.nan),
        ]:
            with self.assertRaises(ValueError):
                gaze.blinks(unusable)


if __name__ == "__main__":
    unittest.main()
