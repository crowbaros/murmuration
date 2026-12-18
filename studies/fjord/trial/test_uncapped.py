import unittest

from uncapped import COLUMNS, summarize


class Offscreen(unittest.TestCase):
    def setUp(self):
        self.frames = [
            dict(zip(COLUMNS, line.split(","), strict=True), loaded_ms="1000")
            for line in (
                "0,383600,5,5,4,2,0.5,1,100,2,3840,2160,Full",
                "1,383600.0166667,25,20,19,3,1,17,200,2,3840,2160,Full",
            )
        ]

    def test_cpu_is_plan_plus_submission_and_gpu_is_an_independent_query(self):
        info = summarize("bank-2048", self.frames, 2)
        self.assertEqual(info["cpu_median_ms"], 3.25)
        self.assertEqual(info["gpu_median_ms"], 9)
        self.assertEqual(info["work_median_ms"], 11.5)
        self.assertEqual(info["fps"], 80)
        self.assertEqual(info["work_over_60hz"], 1)
        self.assertEqual(info["steering"], 2048)

    def test_partial_wrong_size_or_invalid_timing_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            summarize("bank-2048", self.frames)
        for change in [
            {"frame": "2"},
            {"world_s": "nan"},
            {"elapsed_ms": "inf", "interval_ms": "inf"},
            {"gpu_ms": "nan"},
            {"plan_ms": "-1"},
            {"buffer_w": "3072"},
            {"detail": "Low"},
            {"paths": "-1"},
            {"draws": "missing"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                summarize("bank-2048", [self.frames[0], self.frames[1] | change], 2)
