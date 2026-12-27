import io
import unittest

import numpy as np

from light_changes import DELTA, FPS, Turns, measure, pictures


def analyse(rows, radii=(1,)):
    return measure(pictures(io.BytesIO(bytes(rows)), len(rows), 1, 1), radii)


class LightChanges(unittest.TestCase):
    def test_a_single_step_even_at_either_end_is_not_a_pulse(self):
        for start in (1, 15, 30):
            levels = [235] * start + [16] * (31 - start)
            summary, (row,) = analyse(levels)
            self.assertEqual(
                (summary["step_frame"], summary["mean_step"]), (start, -219)
            )
            self.assertEqual(row["either_cells"], 0)
            self.assertIsNone(row["either_frame"])
            self.assertEqual(summary["repeated_cells"], 0)
            self.assertIsNone(summary["second_end_frame"])

    def test_same_cell_must_clear_both_neighbours_and_signs_do_not_cancel(self):
        data = bytearray([50, 200] * 31)
        data[2:4] = bytes([50 + DELTA, 200 - DELTA])
        data[-4:-2] = bytes([50 + DELTA - 1, 200 - DELTA])
        summary, (row,) = measure(pictures(io.BytesIO(data), 31, 2, 1), (1,))
        self.assertEqual(row["centres"], 29)
        self.assertEqual(row["either_frame"], 1)
        self.assertEqual(
            (row["rise_cells"], row["dip_cells"], row["either_cells"]), (1, 1, 2)
        )
        self.assertEqual((summary["step_frame"], summary["mean_step"]), (29, -0.5))

    def test_a_wide_pulse_survives_only_the_longer_comparison(self):
        _, (short, wide) = analyse([16] * 28 + [235] * 3 + [16] * 3, (1, 3))
        self.assertEqual(short["either_cells"], 0)
        self.assertEqual((wide["rise_cells"], wide["rise_frame"]), (1, 28))
        self.assertEqual(wide["centres"], 28)

    def test_repeated_turns_span_a_second_boundary_and_expire_individually(self):
        levels = [40] * 27 + [62, 40] * 3 + [40] * 30
        summary, _ = analyse(levels)
        self.assertEqual(
            (summary["second_end_frame"], summary["repeated_cells"]), (32, 1)
        )
        turns = Turns(np.array([40], dtype=np.int16))
        counts = [int(turns.add(np.array([n], dtype=np.int16))[0]) for n in levels[1:]]
        self.assertEqual(counts[55:], [6, 5, 4, 3, 2, 1, 0])

    def test_slow_ramp_counts_once_per_direction_and_traces_the_moving_peak(self):
        levels = [20, 40, 42, 70, 120, 98, 89, 90, 110, 111, 200, 179, 178]
        turns = Turns(np.array([levels[0]], dtype=np.int16))
        counts = [int(turns.add(np.array([n], dtype=np.int16))[0]) for n in levels[1:]]
        self.assertEqual(counts, [0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 4])

    def test_short_and_extra_input(self):
        with self.assertRaisesRegex(ValueError, "full second"):
            analyse([20] * FPS)
        with self.assertRaisesRegex(ValueError, "both flanks"):
            analyse([20] * 32, (16,))
        for size, message in ((31, "Incomplete"), (33, "Extra")):
            with self.assertRaisesRegex(ValueError, message):
                list(pictures(io.BytesIO(bytes(size)), 16, 2, 1))
