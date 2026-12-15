import argparse
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from measure import sample_for
from report import live_sensors
from windows import live_options, watch


class LivePower(unittest.TestCase):
    def test_presentation_needs_no_sensor_or_ambient_run_by_default(self):
        with patch("sys.argv", ["trial"]):
            settings = live_options(argparse.ArgumentParser(), warmup=3)
        self.assertFalse(settings.sensors)
        self.assertEqual((settings.warmup, settings.seconds), (3, 60))

    def test_power_is_measured_inside_the_presentation_window(self):
        settings = SimpleNamespace(sensors=True, baseline=3, warmup=10, seconds=60)
        player = Mock()
        player.wait.return_value = 0
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("windows.baseline") as ambient,
            patch("windows.subprocess.Popen", return_value=nullcontext(player)),
            patch("windows.wayland.wait"),
            patch("windows.time.monotonic", side_effect=[1, 71]),
            patch("windows.sample_for") as sample,
            patch("windows.live_sensors", return_value={"samples": 60}) as report,
        ):
            folder = Path(tmp)
            readings = watch(["player"], {}, folder / "log", ["ready"], settings)
        ambient.assert_called_once_with(folder, 3)
        sample.assert_called_once_with(folder / "sensors.csv", 70, player)
        report.assert_called_once_with(folder, 10, 60)
        self.assertEqual(readings, {"samples": 60})
        self.assertAlmostEqual(player.wait.call_args_list[0].kwargs["timeout"], 0.6)

    @patch("measure.time.sleep")
    @patch("measure.time.monotonic", side_effect=[0, 0.04, 1.1, 2.5])
    def test_readings_follow_elapsed_seconds(self, timer, sleep):
        sample = Mock()
        app = Mock(pid=12)
        app.poll.return_value = None
        with patch("measure.sensors", return_value=nullcontext(sample)):
            sample_for("board.csv", 3, app)
        self.assertEqual([args.args for args in sample.call_args_list], [(12,)] * 3)
        for call, correct in zip(sleep.call_args_list, [0.96, 0.9, 0.5], strict=True):
            self.assertAlmostEqual(call.args[0], correct)

    def test_an_early_exit_stops_sampling(self):
        app = Mock()
        app.poll.return_value = 1
        with (
            patch("measure.sensors", return_value=nullcontext(Mock())),
            self.assertRaises(RuntimeError),
        ):
            sample_for("board.csv", 60, app)

    def test_only_measured_live_pictures_contribute_to_energy(self):
        header = "seconds,watts,rss_kib,board_mib,celsius,clock_mhz,utilization,software_thermal,hardware_thermal\n"

        def sample(t, w):
            return f"{t},{w},512,80,45,2000,30,Not Active,Not Active\n"

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "ambient.csv").write_text(header + sample(0.1, 22))
            (folder / "sensors.csv").write_text(
                header + sample(0, 60) + sample(1, 160) + sample(2, 120) + sample(3, 90)
            )
            trial = live_sensors(folder, 1, 2)
            self.assertEqual(trial["ambient"]["watts"]["mean"], 22)
            self.assertEqual(trial["sensors"]["watts"]["mean"], 140)
            self.assertAlmostEqual(
                trial["sensors"]["estimated_delta_wh"], 118 * 2 / 3600
            )
            with self.assertRaises(ValueError):
                live_sensors(folder, 8, 100)
            (folder / "ambient.csv").unlink()
            with self.assertRaises(ValueError):
                live_sensors(folder, 1, 2)
