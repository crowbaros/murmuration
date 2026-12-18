import json
import tempfile
import unittest
from pathlib import Path

from visit_trace import intervals, trace

SECOND = 1_000_000_000


class VisitTrace(unittest.TestCase):
    def test_holds_split_at_boundary_and_gaps_belong_to_later_picture(self):
        left = [(i * SECOND, i) for i in (0, 8, 10, 18, 22)]
        right = [(i * SECOND, i) for i in (1, 8, 12, 18, 20)]
        power = [(0, 80), (9.99, 100), (10, 75), (19, 95)]
        a, b = intervals([left, right], power, 20, [1, 1])
        self.assertEqual(
            [a["begin_s"], a["end_s"], b["begin_s"], b["end_s"]], [0, 10, 10, 20]
        )
        self.assertEqual([a["common_ns"], b["common_ns"]], [10 * SECOND, 9 * SECOND])
        self.assertEqual([a["same_ns"], b["same_ns"]], [2 * SECOND, 2 * SECOND])
        self.assertEqual(a["different_pct"], 80)
        self.assertAlmostEqual(b["different_pct"], 100 * 7 / 9)
        self.assertEqual([a["peak_ms"], b["peak_ms"]], [8000, 8000])
        self.assertEqual([a["left_intervals"], a["right_intervals"]], [2, 1])
        self.assertEqual([b["left_intervals"], b["right_intervals"]], [2, 3])
        self.assertEqual([a["outside"], b["outside"]], [3, 5])
        self.assertEqual([a["mean_w"], b["mean_w"]], [90, 85])

    def test_a_hold_can_cover_a_whole_interval(self):
        times = [(0, 0), (30 * SECOND, 30)]
        moving = [(i * SECOND, i) for i in range(31)]
        rows = intervals([times, moving], [(0, 80), (10, 70), (20, 60)], 30, [1, 1])
        self.assertEqual([p["left_intervals"] for p in rows], [0, 0, 1])
        self.assertEqual([p["right_intervals"] for p in rows], [9, 10, 11])
        self.assertEqual([p["same_ns"] for p in rows], [SECOND, 0, 0])
        self.assertEqual([p["outside"] for p in rows], [0, 0, 1])
        self.assertEqual([p["peak_ms"] for p in rows], [1000, 1000, 30000])

    def test_empty_or_invalid_readings_do_not_look_like_a_quiet_second(self):
        frames = [(i * SECOND, i) for i in range(21)]
        power = [(0, 110), (10, 90)]
        for bad in [
            [],
            [(0, 90)],
            [(0, 90), (10, float("nan"))],
            [(10, -10), (19, 20)],
            [(0, 30), (30, 60)],
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                intervals([frames, frames], bad, 20, [30, 30])
        with self.assertRaisesRegex(ValueError, "two"):
            intervals([frames], power, 20, [30, 30])
        with self.assertRaisesRegex(ValueError, "duration"):
            intervals([frames, frames], power, 21, [30, 30])
        with self.assertRaisesRegex(ValueError, "common"):
            intervals([frames, frames[:5]], power, 20, [30, 30])
        with self.assertRaisesRegex(ValueError, "increasing"):
            intervals([list(reversed(frames)), frames], power, 20, [30, 30])

    def test_full_pair_reads_presentations_not_submissions_and_omits_warmup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pair = root / "pair"
            pair.mkdir()
            mode = {"current_mode": {"width": 1280, "height": 720, "refresh": 60000}}
            experiment = {"cap": 2, "panels": [{"mode": mode}] * 2}
            (root / "summary.json").write_text(
                json.dumps(
                    {"seconds": 20, "warmup": 1, "layouts": {"pair": experiment}}
                )
            )
            stamps = "panel,frame,elapsed_ms,interval_ms,width,height,paths,detail,world_s,submission\n"
            feedback = "panel,frame,submission,status,relative_ns,refresh_ns,flags\n"
            for n in range(43):
                for p in (0, 1):
                    stamps += f"{p},{n},{500 * n},500,1280,720,10,Full,{n / 2},{n}\n"
                    status = (
                        "discarded,,,"
                        if p and n == 21
                        else f"presented,{n * SECOND // 2},0,0"
                    )
                    feedback += f"{p},{n},{n},{status}\n"
            (pair / "windows.csv").write_text(stamps)
            (pair / "feedback.csv").write_text(feedback)
            (pair / "sensors.csv").write_text(
                "seconds,watts\n0,500\n1,100\n3,60\n11,120\n21,500\n"
            )
            a, b = trace(root)
            self.assertEqual([a["samples"], b["samples"]], [2, 1])
            self.assertEqual([a["mean_w"], b["mean_w"]], [80, 120])
            self.assertEqual(
                [a["same_ns"], b["same_ns"]], [19 * SECOND // 2, 19 * SECOND // 2]
            )
            self.assertEqual([a["outside"], b["outside"]], [0, 1])
            self.assertEqual([a["peak_ms"], b["peak_ms"]], [500, 1000])
            self.assertEqual([a["different_pct"], b["different_pct"]], [5, 0])
            experiment["cap"] = 4
            experiment["panels"][0] = {
                "mode": {"current_mode": dict(mode["current_mode"], refresh=2000)}
            }
            (root / "summary.json").write_text(
                json.dumps(
                    {"seconds": 20, "warmup": 1, "layouts": {"pair": experiment}}
                )
            )
            a, b = trace(root)
            self.assertEqual([a["outside"], b["outside"]], [18, 20])
