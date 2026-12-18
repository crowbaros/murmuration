import unittest

import numpy as np

from check_light import contrast, exposure, sample
from choreography import FPS, SECONDS, membrane


class Light(unittest.TestCase):
    def test_brow_and_eye_are_sampled_separately_in_a_crop(self):
        image = np.full((80, 104, 3), 12, dtype=np.uint8)
        image[31:49, 43:61] = 23
        image[40, 52] = 170
        image[10, 98] = 255
        blink, eye, brow, peak = sample(image, (0.5, 0.5, 12 / 104))
        self.assertAlmostEqual(blink, 23)
        self.assertTrue(23 < eye < 24)
        self.assertAlmostEqual(brow, 12)
        self.assertAlmostEqual(peak, 170)

    def test_the_membrane_does_not_count_as_a_flash(self):
        rows = [
            (12 + 88 * membrane(i / FPS), 21, 12, 255 if membrane(i / FPS) else 130)
            for i in range(FPS * SECONDS)
        ]
        report = exposure(rows)
        self.assertEqual(report["blinks"], [[188, 193], [514, 518]])
        self.assertEqual(report["peak"], 130)
        with self.assertRaises(ValueError):
            exposure([(a, b, c, 34) for a, b, c, _ in rows])
        for frame in [(12, 21, 12, 255), (12, 58, 12, 130)]:
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                exposure([*rows[:60], frame, *rows[61:]])
        with self.assertRaises(ValueError):
            exposure([(a, 13, c, d) for a, _, c, d in rows])

    def test_covering_bright_sky_counts_only_on_the_selected_panel(self):
        clear = np.full((16, 40, 3), 180, dtype=np.uint8)
        crow = clear.copy()
        crow[:8, :10] = 20
        crow[8:, :10] = 220
        crow[:, 20:] = 40
        self.assertAlmostEqual(contrast(clear, crow, 0), 40)
        self.assertAlmostEqual(contrast(clear, crow, 1), 140)
        self.assertAlmostEqual(contrast(crow, clear, 1), 0)


if __name__ == "__main__":
    unittest.main()
