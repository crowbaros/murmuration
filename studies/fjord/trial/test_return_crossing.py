import math
import unittest

from return_crossing import (
    BIRD,
    FLOCK,
    MOMENT,
    SEED,
    crossing,
    motion,
    origin,
    projections,
    sample_flags,
)
from separation import handoff


class SteeringJoin(unittest.TestCase):
    def setUp(self):
        # The middle pixel belongs to the right panel in either direction.
        self.early = [
            (0, 1922, 503),
            (5_000_000, 1920, 501),
            (9_000_000, 1918, 500),
            (28_000_000, 1916, 500),
        ]
        self.late = [(t + 1_000_000, x, y) for t, x, y in self.early]

    def test_leftward_handoff_reverses_the_meaning_of_a_late_right_panel(self):
        def sample(left, right):
            return handoff(left, right, (3840, 1080), rightward=False)

        a = sample(self.early, self.late)
        b = sample(self.late, self.early)
        self.assertEqual(a["centre"], "both")
        self.assertEqual(b["centre"], "neither")
        self.assertEqual(sample(self.early, self.early)["centre"], "once")
        for result in (a, b):
            self.assertEqual(result["interval_ms"], 1)
            self.assertAlmostEqual(result["gap_px"], math.sqrt(5))
        self.assertEqual(a["stamps"], (9_000_000, 6_000_000))
        self.assertEqual(b["stamps"], (6_000_000, 9_000_000))
        with self.assertRaises(ValueError):
            handoff(self.early, self.late, (3840, 1080), rightward=True)
        with self.assertRaises(ValueError):
            sample(self.early, self.late[2:])

    def test_pose_split_is_different_from_a_step_across_the_join(self):
        points = {i / 60: (1922 - 2 * i, 500) for i in range(4)}
        panels = [
            [(t, i / 60) for i, (t, _, _) in enumerate(frames)]
            for frames in (self.early, self.late)
        ]
        result = crossing(panels, points, False)
        self.assertEqual(result["world_s"], [2 / 60, 1 / 60])
        self.assertEqual(result["interval_ms"], 1)
        self.assertAlmostEqual(result["world_gap_ms"], 1000 / 60)
        self.assertAlmostEqual(result["mean_split_px"], 4 / 27)
        self.assertEqual(result["step_px"], 2)
        synced = crossing([panels[0]] * 2, points, False)
        self.assertEqual(synced["gap_px"], 0)
        self.assertEqual(synced["step_px"], 2)
        self.assertEqual(synced["mean_split_px"], 0)

    def test_world_speed_and_uneven_steps_are_measured_from_both_clocks(self):
        track = [
            (0, 0.0),
            (10_000_000, 0.007),
            (30_000_000, 0.027),
            (60_000_000, 0.060),
        ]
        result = motion(track)
        self.assertAlmostEqual(result["world_s_per_s"], 1)
        self.assertEqual(result["uneven_steps"], 2)
        self.assertAlmostEqual(result["longest_step_ms"], 33)
        for bad in (
            track[:1],
            list(reversed(track)),
            [track[0]] * 2,
            [(0, 0), (1, math.nan)],
        ):
            with self.assertRaises(ValueError):
                motion(bad)

    def test_the_first_submission_anchors_both_early_and_late_poses(self):
        start = MOMENT + 0.032269614
        history = [
            (1, start),
            (1, start),
            (2, start + 0.014),
            (3, start + 0.014),
            (4, start + 8 / 60),
        ]

        def trace(records):
            return origin({"world_s": t, "submission": frame} for frame, t in records)

        self.assertEqual(trace(history), start)
        for invalid in (
            [],
            history[2:],
            history[:2] + history[3:],
            [(1, float("nan"))],
            history + [(4, start)],
            history + [(5, start)],
            history + [(5, start + 17 / 60)],
        ):
            with self.subTest(trace=invalid), self.assertRaises(ValueError):
                trace(invalid)

        times = [start, start + 0.014, start + 5.11315, start + 20.1245]
        flags = sample_flags(start, times)
        self.assertNotIn("--from-launch", flags)
        first = MOMENT + float(flags[flags.index("--at") + 1])
        offsets = flags[flags.index("--sample-at") + 1].split(",")
        self.assertEqual([first + float(s) for s in offsets], times)
        with self.assertRaises(ValueError):
            sample_flags(start, times[1:])

    def test_exact_times_stable_identity_and_visibility_are_required(self):
        def frame(i, identity=0.31, full=FLOCK):
            bank = {
                "kind": 9,
                "count": FLOCK,
                "seed": [SEED],
                "visibility": {"full": full},
                "samples": [[BIRD, 0, 597, 21, 0.5, 0.25, identity]],
            }
            return {"frame": i, "time": MOMENT + i, "bands": [bank]}

        times = [MOMENT, MOMENT + 1]
        self.assertEqual(projections([frame(0), frame(1)], times)[MOMENT], (1920, 270))
        for invalid in (frame(2), frame(1, 0.35), frame(1, full=FLOCK - 1)):
            with self.assertRaises(ValueError):
                projections([frame(0), invalid], times)
        with self.assertRaises(ValueError):
            projections([frame(0)], times)
