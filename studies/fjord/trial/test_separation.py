import json
import tempfile
import unittest
from pathlib import Path

from separation import (
    from_trial,
    measure,
    separation,
    visible_gaps,
    world_pacing,
    world_window,
)


class PanelTime(unittest.TestCase):
    def test_uneven_steps_at_fractional_rates_use_the_actual_frame_period(self):
        for ns, expected in [
            (8_341_675, 1),
            (8_341_676, 0),
            (25_025_025, 0),
            (25_025_026, 1),
        ]:
            track = [(0, 165900.0), (ns, 165900.0 + ns / 1e9)]
            self.assertEqual(world_pacing(track, 59.94)["uneven_steps"], expected)
        for rate in (0, -10, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                world_pacing(track, rate)

    def test_split_submissions_and_a_discard_preserve_the_last_picture(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            work = root / "pair"
            work.mkdir()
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
            summary = {
                "layouts": {"pair": {"panels": [{"mode": mode}] * 2}},
                "warmup": 0.01,
                "seconds": 0.05,
            }
            (root / "summary.json").write_text(json.dumps(summary))
            self.assertEqual(from_trial(root, "pair"), result)
            detail = from_trial(root, "pair", bounds=(0.03, 0.05), threshold_ms=6)
            self.assertEqual(detail["gaps"]["holds"], 2)
            self.assertAlmostEqual(detail["gaps"]["apart_pct"], 30)
            self.assertEqual(
                detail["gaps"]["longest_picture"]["world_s"], [0.03, 0.022]
            )
            feedback.write_text(feedback.read_text().replace(events[3], ""))
            with self.assertRaisesRegex(ValueError, "Missing presentation"):
                measure(work, [mode, mode], 0.01, 0.05)

    def test_three_outputs_in_one_submission(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            stamps = "panel,frame,elapsed_ms,interval_ms,width,height,paths,detail,world_s,submission\n"
            feedback = "panel,frame,submission,status,relative_ns,refresh_ns,flags\n"
            for i in range(7):
                for p in range(3):
                    stamps += (
                        f"{p},{i + 1},{10 * i},10,800,600,8,Full,{i * 0.01},{i + 1}\n"
                    )
                    feedback += f"{p},{i + 1},{i + 1},presented,{(i * 10 + p) * 1_000_000},0,0\n"
            (work / "windows.csv").write_text(stamps)
            (work / "feedback.csv").write_text(feedback)
            mode = {"current_mode": {"width": 800, "height": 600, "refresh": 100000}}
            result = measure(work, [mode] * 3, 0.01, 0.05)
            self.assertAlmostEqual(result["duration_s"], 0.038)
            self.assertAlmostEqual(result["same_pct"], 100 * 32 / 38)
            self.assertAlmostEqual(result["mean_ms"], 60 / 38)
            self.assertEqual(result["maximum_ms"], 10)

    def test_lead_changes_are_weighted_by_visible_time_in_the_selected_pair(self):
        # The two outer screens share 20 ns. The middle screen changes a
        # picture in that window, but cannot interrupt a hold at the edges.
        first = [(0, 0.0), (8, 0.010), (18, 0.020), (20, 0.030)]
        middle = [(5, 0.0), (11, 0.1), (12, 0.2)]
        last = [(0, 0.0), (13, 0.020), (21, 0.030)]
        data = separation(first, middle, last, between=(1, 3), threshold_ms=8)
        self.assertEqual(data["duration_s"], 20e-9)
        self.assertEqual(data["same_pct"], 50)
        self.assertEqual(data["first_ahead_pct"], 25)
        self.assertEqual(data["second_ahead_pct"], 25)
        self.assertEqual(data["mean_ms"], 5)
        self.assertEqual(data["gaps"]["holds"], 1)
        self.assertEqual(data["gaps"]["longest_ms"], 10e-6)
        self.assertEqual(data["gaps"]["longest_picture_ms"], 5e-6)
        self.assertEqual(data["gaps"]["longest_start_s"], 8e-9)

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

    def test_widest_gap_on_three_panels_only_while_all_are_known(self):
        def frames(*samples):
            return [(t * 1_000_000, scene / 1000) for t, scene in samples]

        left = frames((0, 0), (8, 10), (12, 20), (20, 30))
        centre = frames((1, 0), (8, 10), (11, 20), (15, 30), (18, 40))
        right = frames((3, 0), (5, 7), (8, 10), (17, 50), (23, 75))
        result = separation(left, centre, right)
        self.assertEqual(result["duration_s"], 0.015)
        self.assertAlmostEqual(result["same_pct"], 100 / 3)
        self.assertAlmostEqual(result["mean_ms"], 131 / 15)
        self.assertEqual(result["p50_ms"], 7)
        self.assertEqual(result["p95_ms"], 30)
        self.assertEqual(result["maximum_ms"], 30)
        self.assertEqual(result, separation(centre, right, left))
        self.assertEqual(result, separation(centre, right, left, left))
        with self.assertRaisesRegex(ValueError, "at least two"):
            separation(left)
        with self.assertRaises(ValueError):
            separation(left, centre, right[:1])
        with self.assertRaises(ValueError):
            separation(left, centre, frames((18, 0), (25, 10)))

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

    def test_a_gap_can_persist_across_several_changes_of_picture(self):
        left = [(0, 11), (2, 11.012), (5, 11.020), (9, 11.034), (17, 11.04)]
        right = [(1, 11), (7, 11.020), (11, 11.034), (12, 11.049), (16, 11.05)]
        gaps = visible_gaps(left, right, threshold_ms=8)
        self.assertEqual(gaps["holds"], 3)
        self.assertAlmostEqual(gaps["apart_pct"], 1100 / 15)
        self.assertAlmostEqual(gaps["longest_ms"], 5e-6)
        self.assertEqual(gaps["over_16ms"], 0)
        self.assertEqual(
            gaps["longest_picture"],
            {
                "from_ns": 12,
                "until_ns": 16,
                "gap_ms": 15,
                "world_s": [11.034, 11.049],
            },
        )

    def test_first_longest_hold_starts_on_the_common_presentation_clock(self):
        a = [(2, 11), (12, 11.022), (17, 11.04), (20, 11.05), (32, 11.06)]
        b = [(8, 11), (11, 11.010), (19, 11.04), (28, 11.05), (42, 11.06)]
        # Common time starts at 8 ns. The clocks differ by over 8 ms
        # from 11 to 19 and 20 to 28. The first run spans three poses.
        gaps = separation(a, b, threshold_ms=8)["gaps"]
        self.assertEqual(gaps["holds"], 2)
        self.assertEqual(gaps["longest_ms"], 8e-6)
        self.assertEqual(gaps["longest_start_s"], 3e-9)
        self.assertEqual(gaps["longest_picture_ms"], 8e-6)
        self.assertEqual(gaps["longest_picture"]["from_ns"], 20)
        self.assertNotIn("gaps", separation(a, b))
        self.assertIsNone(visible_gaps(a, a, threshold_ms=0)["longest_start_s"])

    def test_window_follows_first_panels_presentations_and_clips_the_hold(self):
        a = [(0, 1), (10, 1.02), (20, 1.04), (32, 1.06), (48, 1.08)]
        b = [(1, 1), (15, 1.02), (22, 1.06), (42, 1.08), (50, 1.1)]
        c = [(4, 1), (14, 1.02), (35, 1.04), (39, 1.06), (53, 1.08)]
        region = world_window(a, b, c, bounds=(1.015, 1.06))
        self.assertEqual(separation(*region)["duration_s"], 22e-9)
        gaps = visible_gaps(*region, threshold_ms=20)
        self.assertAlmostEqual(gaps["apart_pct"], 1000 / 22)
        self.assertEqual(gaps["longest_picture"]["world_s"], [1.04, 1.06, 1.02])
        self.assertEqual(gaps["longest_picture"]["from_ns"], 22)
        self.assertEqual(gaps["longest_picture"]["until_ns"], 32)
        self.assertEqual(gaps["threshold_ms"], 20)
        high = visible_gaps(*region, threshold_ms=40)
        self.assertEqual(high["holds"], 0)
        self.assertEqual(high["longest_ms"], 0)
        self.assertIsNone(high["longest_picture"])
        for bounds in [
            (1, 1.06),
            (0.98, 1.02),
            (1.01, 1.018),
            (1.075, 1.2),
            (1.06, 1.06),
            (1.04, 1.02),
            (float("nan"), 1.08),
        ]:
            with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                world_window(a, b, c, bounds=bounds)

    def test_strict_thresholds_do_not_count_equal_clocks_or_roundoff(self):
        a = [
            (0, 267.0),
            (16_000_000, 267.024),
            (32_000_000, 267.047),
            (60_000_000, 267.056),
        ]
        b = [
            (0, 267.008),
            (16_000_000, 267.034),
            (32_000_000, 267.047),
            (60_000_000, 267.056),
        ]
        gaps = visible_gaps(a, b, threshold_ms=8)
        self.assertEqual(
            (gaps["holds"], gaps["longest_ms"], gaps["over_16ms"]), (1, 16, 0)
        )
        whole = visible_gaps(a, b, threshold_ms=0)
        self.assertEqual(
            (whole["holds"], whole["longest_ms"], whole["over_16ms"]), (1, 32, 1)
        )
        self.assertEqual(whole["longest_picture"]["from_ns"], 0)
        self.assertEqual(whole["longest_picture_ms"], 16)
        self.assertEqual(visible_gaps(a, a, threshold_ms=0)["longest_picture_ms"], 0)
        self.assertEqual(visible_gaps(a, a, threshold_ms=0)["apart_pct"], 0)
        for threshold in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                visible_gaps(a, b, threshold_ms=threshold)
        with self.assertRaises(ValueError):
            visible_gaps(a, [(60_000_000, 1), (70_000_000, 2)], threshold_ms=0)
        with self.assertRaises(ValueError):
            world_window(a, [(0, 1), (1, 0.9)], bounds=(267, 267.02))
