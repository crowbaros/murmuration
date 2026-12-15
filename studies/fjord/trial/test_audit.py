import io
import unittest

import numpy as np

from screening.audit import compare, timing


class Audit(unittest.TestCase):
    def test_validate_display_order_despite_reordered_packets(self):
        packets = [
            {"pts": i * 256, "duration": 256, "flags": "K_" if i == 0 else "__"}
            for i in (0, 3, 1, 2)
        ]
        self.assertEqual(timing("1/15360", packets, 4), (1, 4))
        for change in ({"pts": 256}, {"pts": 770}, {"duration": 255}):
            bad = [packets[0], {**packets[1], **change}, *packets[2:]]
            with self.assertRaises(ValueError):
                timing("1/15360", bad, 4)
        with self.assertRaises(ValueError):
            timing("1/15360", packets[:-1], 4)
        with self.assertRaises(ValueError):
            timing("1/15360", [{**packets[0], "flags": "__"}, *packets[1:]], 4)

    def test_count_repeats_and_find_the_largest_step_without_unsigned_wrap(self):
        a = io.BytesIO(bytes([255, 255, 0, 255, 0, 255, 5, 250]))
        b = io.BytesIO(bytes([255, 255, 0, 255, 4, 249, 5, 250]))
        change, pair = compare([a, b], 4, 2)
        np.testing.assert_array_equal(change, [[127.5, 127.5], [0, 5], [5, 1]])
        np.testing.assert_array_equal(pair[:, 0], [0, 0, 5, 0])
        a.seek(0)
        b.seek(0)
        c = io.BytesIO(bytes([0, 255, 0, 255, 0, 255, 5, 250]))
        _, triple = compare([a, b, c], 4, 2)
        np.testing.assert_array_equal(triple[:, 0], pair[:, 0])
        np.testing.assert_array_equal(triple[:, 1], [127.5, 0, 0, 0])
        a.seek(0)
        single, solo = compare([a], 4, 2)
        np.testing.assert_array_equal(single[:, 0], change[:, 0])
        self.assertEqual(solo.shape, (4, 0))

    def test_decoder_must_produce_exactly_the_recorded_frames(self):
        for stream in (b"abc", b"abcde"):
            with self.assertRaises(ValueError):
                compare([io.BytesIO(stream)], 2, 2)


if __name__ == "__main__":
    unittest.main()
