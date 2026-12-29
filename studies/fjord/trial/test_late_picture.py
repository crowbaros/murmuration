import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, call, patch

import late_picture as app


def row(panel, time):
    return {
        "panel": str(panel),
        "world_s": str(app.OPENING + time),
        "width": "1920",
        "height": "1080",
    }


class LatePictureTests(unittest.TestCase):
    def test_wait_for_each_new_picture_even_when_both_mirrors_are_stale(self):
        reads = iter(
            [
                (b"pause", b"pause"),
                (b"pause", b"pause"),
                (b"pause", b"step"),
                (b"step", b"step"),
                (b"step", b"pause"),
                (b"step", b"step"),
                (b"step", b"step"),
            ]
        )
        mirror = Mock(side_effect=(side for pair in reads for side in pair))
        self.assertEqual(app.mirror_pair(mirror, b"pause"), b"step")
        self.assertEqual(mirror.call_args_list, [call(1), call(2)] * 7)

    @patch("late_picture.monotonic", side_effect=[5, 5.1, 9])
    def test_allow_an_unchanged_first_step_only_after_waiting(self, _):
        mirror = Mock(return_value=b"pause")
        self.assertEqual(app.mirror_pair(mirror, b"pause", may_be_still=True), b"pause")
        self.assertEqual(mirror.call_args_list, [call(1), call(2)] * 3)

    def test_both_openings_start_in_motion_with_only_the_chosen_differences(self):
        moving = app.opening("moving")
        shore = app.opening("shore")
        self.assertEqual(shore, replace(moving, fixed=True, spectacles="Occasional"))
        self.assertEqual(
            (moving.fixed, moving.flock, moving.spectacles), (False, 2048, "None")
        )
        for view in (moving, shore):
            args = view.watch(Path("unused"))
            self.assertNotIn("--from-launch", args)
            self.assertNotIn("--paused", args)
            self.assertNotIn("--state", args)
            self.assertIn("--mirror", args)
            self.assertIn("--adaptive", args)
            self.assertEqual(args[args.index("--fps") + 1], "60")

    @patch("builtins.print")
    def test_both_last_submissions_match_the_real_pause_and_full_rewind(self, _):
        times = [row(0, 1061.3), row(1, 1061.3), row(0, 1060.3), row(1, 1060.3)]
        app.check_times(times, 1061.1, "17:40:09")
        app.check_times(times[:2], 1061.1, None)
        for invalid in [
            times[:-1],
            times[1:],
            times + [row(1, 1060.4)],
            times + [row(1, float("nan"))],
            times + [row(0, 1061.4)],
            times + [row(2, 1060.3)],
            [dict(x, width="320") for x in times],
        ]:
            with self.assertRaises(ValueError):
                app.check_times(invalid, 1061.1, "17:40:09")
        with self.assertRaises(ValueError):
            app.check_times(times, 5, None)

    def test_missing_report_and_invalid_report_are_different(self):
        player = Mock()
        player.poll.return_value = player.wait.return_value = 0
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            log = root / "log"
            log.write_text("ready\n")
            args = player, log, app.opening("moving"), root
            self.assertIsNone(app.hold(*args))
            for msg in ("shot-ready", "snapshot=bad"):
                log.write_text(msg + "\n")
                with self.assertRaises(ValueError):
                    app.hold(*args)
            player.stdin.write.assert_not_called()

    @patch("builtins.print")
    def test_png_alone_never_launches_a_guessed_replay(self, _):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "windows.csv").write_text(
                "panel,world_s,width,height\n0,165903,1,1\n1,165903,1,1\n"
            )
            earlier = root / "earlier.rgb"
            earlier.write_bytes(b"rgb")
            with (
                patch.object(app, "STRIDE", 4),
                patch.object(app, "SIZE", (1, 1)),
                patch.object(app, "pixels", return_value=b"rgb\xff"),
                patch.object(app, "run") as render,
            ):
                args = None, None, root, app.opening("shore"), 3, None
                app.verify(*args)
                earlier.write_bytes(b"bad")
                with self.assertRaisesRegex(ValueError, "mirrors"):
                    app.verify(*args)
                render.assert_not_called()
                self.assertFalse((root / "scene.json").exists())

    def test_pause_must_fit_the_selected_visit(self):
        for v in (1.99, float("nan"), 1197.01):
            with self.assertRaisesRegex(ValueError, "pause"):
                app.trial(None, None, None, "moving", v)
        for ms in (-1, 1001):
            with self.assertRaisesRegex(ValueError, "stall"):
                app.trial(None, None, None, "moving", 4, ms)

    @patch("late_picture.monotonic", return_value=7)
    @patch("late_picture.sleep")
    def test_interruption_releases_only_the_test_player_even_on_failure(self, sleep, _):
        player = Mock()
        player.wait.side_effect = app.subprocess.TimeoutExpired("flight", 1)
        app.fly(player, 7, 4, 0)
        player.send_signal.assert_not_called()
        sleep.assert_not_called()
        player.reset_mock()
        app.fly(player, 7, 4, 250)
        self.assertEqual(player.wait.call_args_list, [call(timeout=2), call(timeout=4)])
        sleep.assert_called_once_with(0.25)
        signals = [call(app.signal.SIGSTOP), call(app.signal.SIGCONT)]
        self.assertEqual(player.send_signal.call_args_list, signals)
        player.reset_mock()
        sleep.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            app.fly(player, 7, 4, 250)
        self.assertEqual(player.send_signal.call_args_list, signals)

    @patch("builtins.print")
    def test_both_mirrors_must_have_a_gap_during_the_interruption(self, _):
        rows = [
            dict(row(i, at), interval_ms=str(ms))
            for i in (0, 1)
            for at, ms in ((0, 0), (2, 16), (2.066, 256), (4, 18), (3, 480))
        ]
        app.check_times(rows, 4, "0:03:00", 250)
        for index in (2, 7):
            for gap in ("16", "nan", "inf"):
                damaged = list(rows)
                damaged[index] = dict(rows[index], interval_ms=gap)
                with self.assertRaisesRegex(ValueError, "interruption"):
                    app.check_times(damaged, 4, "0:03:00", 250)

    @patch("builtins.print")
    def test_the_whole_second_and_the_opposite_camera_must_match(self, _):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            scene = app.opening("moving")
            moment = replace(scene, mark="17:40:09")
            (root / "windows.csv").write_text(
                "panel,world_s,width,height\n"
                + "".join(
                    f"{i},{t + app.OPENING},1,1\n"
                    for t in (1061.3, 1060.3)
                    for i in (0, 1)
                )
            )
            rgba = [bytes([i, 2, 3, 255]) for i in range(32)]
            frame = rgba[1]
            raw = b"".join(rgba[1:-1])
            (root / "earlier.rgb").write_bytes(frame[:3])
            (root / "paused.rgb").write_bytes(rgba[-1][:3])
            (root / "preview.rgba").write_bytes(raw)

            def verify(film, copy=frame, other=rgba[12]):
                with (
                    patch.object(app, "STRIDE", 4),
                    patch.object(app, "SIZE", (1, 1)),
                    patch.object(app, "pixels", side_effect=[frame, frame, rgba[12]]),
                    patch.object(app, "probe_file"),
                    patch.object(app, "verify_timeline"),
                    patch.object(
                        app, "run", side_effect=[film, b"scene", copy, frame + other]
                    ) as execute,
                ):
                    app.verify(None, None, root, scene, 1061.1, moment)
                    samples = execute.call_args_list[0].args[2][-1].split(",")
                    self.assertEqual(len(samples), 32)
                    self.assertEqual(
                        (samples[0], samples[1], samples[-1]), ("0", "1060.3", "1061.3")
                    )
                    self.assertIn("--locked", execute.call_args_list[-1].args[2])

            full = b"".join(rgba)
            verify(full)
            for index in (1, 17, 30, 31):
                bad = list(rgba)
                bad[index] = rgba[0]
                with self.assertRaisesRegex(ValueError, "independent"):
                    verify(b"".join(bad))
            with self.assertRaisesRegex(ValueError, "opposite"):
                verify(full, other=frame)
            with self.assertRaisesRegex(ValueError, "saved scene"):
                verify(full, copy=rgba[10])
