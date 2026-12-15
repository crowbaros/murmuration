import tempfile
import unittest
from pathlib import Path

from separation import measure, separation


class PanelTime(unittest.TestCase):
    def test_split_submissions_and_a_discard_preserve_the_last_picture(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            (work / "windows.csv").write_text(
                "panel,frame,elapsed_ms,interval_ms,width,height,paths,detail,world_s,submission\n"
                + "".join(
                    f"{p},{i + 1},{i * 10},10,800,600,8,Full,{i * 0.01 + p * 0.002},{2 * i + p + 1}\n"
                    for i in range(7)
                    for p in range(2)
                )
            )
            events = [
                f"{p},{i + 1},{2 * i + p + 1},presented,{(i * 10 + p * 3) * 1_000_000},0,0\n"
                for i in range(6)
                for p in range(2)
            ]
            events[4] = "0,3,5,discarded,,,\n"
            feedback = work / "feedback.csv"
            feedback.write_text(
                "panel,frame,submission,status,relative_ns,refresh_ns,flags\n"
                + "".join(reversed(events))
            )
            mode = {"current_mode": {"width": 800, "height": 600, "refresh": 100000}}
            result = measure(work, [mode, mode], 0.01, 0.05)
            self.assertAlmostEqual(result["duration_s"], 0.037)
            self.assertEqual(result["same_pct"], 0)
            self.assertAlmostEqual(result["mean_ms"], (2 * 24 + 12 * 7 + 8 * 6) / 37)
            self.assertEqual(result["p95_ms"], 12)
            self.assertEqual(result["maximum_ms"], 12)
            feedback.write_text(feedback.read_text().replace(events[3], ""))
            with self.assertRaisesRegex(ValueError, "Missing presentation"):
                measure(work, [mode, mode], 0.01, 0.05)

    def test_time_weighting_and_simultaneous_updates(self):
        left = [(0, 0.0), (19_000_000, 0.019), (20_000_000, 0.02)]
        right = [(0, 0.0), (20_000_000, 0.020)]
        result = separation(left, right)
        self.assertEqual(result["duration_s"], 0.02)
        self.assertEqual(result["same_pct"], 95)
        self.assertEqual(result["mean_ms"], 0.95)
        self.assertEqual(result["p95_ms"], 0)
        self.assertEqual(result["p99_ms"], 19)
        self.assertEqual(separation(right, left), result)
        self.assertEqual(separation(left, left)["maximum_ms"], 0)

    def test_neither_window_can_supply_an_unknown_tail(self):
        first = [(0, 0.0), (1, 0.01)]
        for other in (
            [],
            [(0, 0.001)],
            [(1, 0.01), (2, 0.02)],
            [(1, 0.01), (0, 0.02)],
            [(0, 0.0), (0, 0.01)],
        ):
            with self.subTest(other=other), self.assertRaises(ValueError):
                separation(first, other)
