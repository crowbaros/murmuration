"""Check limited-range comparisons, row selection and both ends of the sliding window."""

import unittest

import numpy as np

from scan import HEIGHT, SPAN, STOP, TOP, WIDTH, crossings


class StrokeTest(unittest.TestCase):
    def strip(self, row, left, right):
        image = np.full((HEIGHT, WIDTH), 160, dtype="u1")
        image[row - TOP + 12, left:right] = 110
        return image

    def test_edges(self):
        for y in (TOP, STOP - 1):
            for x in (0, WIDTH - SPAN):
                with self.subTest(y=y, x=x):
                    self.assertEqual(
                        crossings(self.strip(y, x, x + SPAN)),
                        (y, SPAN, y, SPAN, y, x, SPAN),
                    )

    def test_shore(self):
        # A single change from a dark bank to light water gives a strong step.
        bank = np.full((HEIGHT, WIDTH), 62, dtype="u1")
        bank[100:] = 129
        _, count, _, step, _, _, support = crossings(bank)
        self.assertEqual((count, step, support), (0, WIDTH, 0))

    def test_local(self):
        # The longest stroke belongs to a different row from the most dark sites.
        field = self.strip(745, 800, 800 + SPAN)
        field[450 - TOP + 12, ::5] = 110
        y, count, _, _, row, left, n = crossings(field)
        self.assertEqual((y, count), (450, 384))
        self.assertEqual((row, left, n), (745, 800, SPAN))

    def test_levels(self):
        y = 620
        # Keep the reference rows from becoming dark strokes themselves.
        field = np.full((HEIGHT, WIDTH), 110, dtype="u1")
        c = y - TOP + 12
        field[c - 12, :SPAN] = 123
        field[c + 4, :SPAN] = 131
        field[c + 8, :SPAN] = 128
        self.assertEqual(crossings(field)[1], SPAN)
        field[c - 12, 0] -= 1
        field[c + 4, 1] -= 1
        field[c + 8, 2] -= 1
        self.assertEqual(crossings(field)[1], SPAN - 3)


if __name__ == "__main__":
    unittest.main()
