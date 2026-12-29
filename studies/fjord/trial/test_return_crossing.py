import json
import math
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import return_crossing as trial
from return_crossing import (
    BIRD,
    FLOCK,
    MOMENT,
    SEED,
    active_modes,
    crossing,
    motion,
    origin,
    projections,
    sample_flags,
)
from separation import handoff


class VirtualRates(unittest.TestCase):
    def test_fractional_rates_survive_capture_and_replay(self):
        for rates in (
            [59.94],
            [59.94, 59.94],
            [59.94, 119.88],
            [119.88, 59.94],
            [60, 119.88],
        ):
            with (
                self.subTest(rates=rates),
                patch(
                    "sys.argv",
                    [
                        "visit",
                        "player",
                        "pack",
                        "out",
                        "--measure-only",
                        "--refresh",
                        *map(str, rates),
                    ],
                ),
                patch.object(trial, "sha", return_value="known"),
                patch.object(trial, "capture") as capture,
            ):
                trial.main()
                args = capture.call_args.args[0]
                self.assertEqual(args.refresh, rates)
                modes = [
                    {
                        "rect": {"x": i * 1920, "y": 0, "width": 1920, "height": 1080},
                        "scale": 1,
                        "transform": "normal",
                        "current_mode": {
                            "width": 1920,
                            "height": 1080,
                            "refresh": round(hz * 1000),
                        },
                    }
                    for i, hz in enumerate(rates)
                ]
                visit = {
                    "flight": trial.FLIGHT,
                    "cap": trial.CAP,
                    "warmup": trial.WARMUP,
                    "seconds": trial.SECONDS,
                    "refresh": args.refresh,
                    "panels": [{"mode": mode} for mode in modes],
                }
                self.assertEqual(trial.checked_modes(visit), modes)
                modes[0]["current_mode"]["refresh"] += 1
                with self.assertRaisesRegex(ValueError, "layout"):
                    trial.checked_modes(visit)

    def test_unsupported_rates_stop_before_startup(self):
        for rates in (
            "59.941 119.88",
            "nan 120",
            "120",
            "119.88 120",
            "50 100",
            "60 120 60",
        ):
            with (
                self.subTest(rates=rates),
                patch(
                    "sys.argv",
                    ["visit", "player", "pack", "out", "--refresh", *rates.split()],
                ),
                patch.object(trial, "sha", side_effect=AssertionError),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit) as result,
            ):
                trial.main()
            self.assertEqual(result.exception.code, 2)


class CurrentPair(unittest.TestCase):
    LAYOUT = (
        "outputs=2\n"
        "display=0 pixels=1920x1080 scale=1.00000 refresh_mhz=59940\n"
        "display=1 pixels=1920x1080 scale=1.00000 refresh_mhz=119880\n"
        "viewport=0 film=3840x1080 crop=1920x1080+0+0\n"
        "viewport=1 film=3840x1080 crop=1920x1080+1920+0\n"
    )

    def test_screen_positions_must_match_the_survey(self):
        modes = active_modes(self.LAYOUT)
        self.assertEqual([m["current_mode"]["refresh"] for m in modes], [59940, 119880])
        self.assertEqual(modes[0]["rect"]["x"], 0)
        self.assertEqual(modes[1]["rect"]["x"], 1920)
        for text in (
            self.LAYOUT.replace("viewport=1", "viewport=0"),
            self.LAYOUT.replace("film=3840", "film=3841"),
            self.LAYOUT.replace("+1920+0", "+1920+1"),
            self.LAYOUT.replace("scale=1.00000", "scale=1.25000"),
            self.LAYOUT.replace("pixels=1920", "pixels=1919"),
            self.LAYOUT.replace("119880", "75000"),
            self.LAYOUT.replace("59940", "120000"),
            self.LAYOUT + self.LAYOUT,
            self.LAYOUT.split("viewport")[0],
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                active_modes(text)
        for pair in ((60000, 60000), (60000, 120000), (119880, 59940)):
            current = (
                self.LAYOUT.replace("59940", "left")
                .replace("119880", str(pair[1]))
                .replace("left", str(pair[0]))
            )
            self.assertEqual(
                [m["current_mode"]["refresh"] for m in active_modes(current)],
                list(pair),
            )

    def test_check_the_pair_before_opening_windows_and_keep_the_names_private(self):
        hd = {"connector": "private", "pixels": [1920, 1080]}
        for reply in ([], [hd], [hd, hd, hd], [hd, {"pixels": [1080, 1920]}], None):
            with (
                self.subTest(reply=reply),
                tempfile.TemporaryDirectory() as tmp,
                patch.dict("os.environ", WAYLAND_DISPLAY="private"),
                patch("screen_visit.play", side_effect=AssertionError),
                patch.object(trial.wayland, "desktop", side_effect=AssertionError),
                patch("subprocess.run") as query,
            ):
                folder = Path(tmp) / "flight"
                args = SimpleNamespace(
                    output=folder, binary="player", pack="pack", current="virtual"
                )
                query.return_value.stdout = json.dumps(reply).encode()
                with self.assertRaisesRegex(ValueError, "1920 × 1080") as problem:
                    trial.capture(args, {})
                self.assertNotIn("private", str(problem.exception))
                self.assertFalse(folder.exists())
                query.assert_called_once()
                self.assertEqual(query.call_args.args[0], ["player", "--list-screens"])
                self.assertTrue(query.call_args.kwargs["capture_output"])
                self.assertTrue(query.call_args.kwargs["check"])

    def test_a_current_pair_needs_explicit_consent_and_no_compositor_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "flight"
            args = SimpleNamespace(
                output=folder, binary="player", pack="pack", current="virtual"
            )
            with (
                patch.dict("os.environ", {}, clear=True),
                self.assertRaisesRegex(ValueError, "Wayland"),
            ):
                trial.capture(args, {})
            self.assertFalse(folder.exists())

            def ended(command, scratch, log, meter, seconds):
                self.assertEqual(command[:2], ["player", "watch"])
                self.assertEqual(seconds, 27)
                self.assertEqual(command[command.index("--stop-after") + 1], "30")
                for key in (
                    "--span",
                    "--idle",
                    "--feedback",
                    "--timings",
                    "--stats",
                    "--natural",
                    "--locked",
                    "--adaptive",
                ):
                    self.assertIn(key, command)
                for key in (
                    "--audio",
                    "--state",
                    "--desktop-v1",
                    "--snapshot",
                    "--bookmarks",
                ):
                    self.assertNotIn(key, command)
                self.assertIsNone(meter)
                log.write_text("desktop detail")
                (scratch / "windows.csv").write_text("1,2,3")
                raise RuntimeError("Ended")

            with (
                patch.dict("os.environ", WAYLAND_DISPLAY="private"),
                patch("screen_visit.play", ended),
                patch.object(trial.wayland, "desktop", side_effect=AssertionError),
                patch("subprocess.run") as query,
                patch("builtins.print"),
                self.assertRaisesRegex(RuntimeError, "Ended"),
            ):
                query.return_value.stdout = json.dumps(
                    [
                        {"connector": name, "pixels": [1920, 1080]}
                        for name in ("private-a", "private-b")
                    ]
                ).encode()
                trial.capture(args, {})
            query.assert_called_once()
            self.assertEqual(query.call_args.args[0], ["player", "--list-screens"])
            self.assertEqual([p.name for p in folder.iterdir()], ["windows.csv"])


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
        # At the actual starting world time, binary roundoff can turn
        # exactly 1.5 frames into a false alarm.
        edge = [(0, 383600.0), (25_000_000, 383600.025)]
        self.assertEqual(motion(edge)["uneven_steps"], 0)
        slower = [(0, 383600.0), (25_000_001, 383600.025000001)]
        self.assertEqual(motion(slower)["uneven_steps"], 1)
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
