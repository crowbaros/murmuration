"""Use synthetic displays and batteries. Never launch a window in unit tests."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import screen_visit as visit
from discharge import Discharge


class Devices(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def supply(self, name, **spec):
        d = self.root / name
        d.mkdir()
        props = {"type": "Battery", "status": "Discharging", **spec}
        for key, value in props.items():
            (d / key).write_text(f"{value}\n")
        return d

    def test_only_system_discharge_is_counted(self):
        self.supply("device-a", power_now=6000000)
        self.supply(
            "device-b", scope="System", current_now=-500000, voltage_now=12000000
        )
        self.supply("mouse", scope="Device", power_now=900000)
        self.supply("empty", present=0, power_now=12000000)
        self.supply("mains", type="Mains")
        meter = Discharge(self.root)
        self.assertEqual(meter.read(), 12)
        self.assertEqual(meter.read(), 12)
        report = meter.summary([(0.3, 7)], [(0.2, 24), (1.1, 11), (2.2, 13)], 1, 2)
        self.assertNotIn("device-", str(report))
        self.assertEqual(report["methods"], ["current × voltage", "power"])
        self.assertEqual(report["baseline_w"], 7)
        self.assertEqual(report["flight_w"], 12)
        self.assertEqual(report["extra_w"], 5)
        self.assertEqual(report["extra_wh"], 0.00278)

    def test_charging_missing_or_conflicting_data_cannot_be_counted(self):
        for args in [
            {},
            {"power_now": 0},
            {"power_now": "x"},
            {"power_now": 5000000, "status": "Charging"},
            {"power_now": 1000000, "scope": "Device"},
            {"voltage_now": -1, "current_now": 750000},
        ]:
            with self.subTest(args=args):
                d = self.supply("unavailable", **args)
                meter = Discharge(self.root)
                self.assertIsNone(meter.read())
                summary = meter.summary([], [], 0, 10)
                self.assertEqual(set(summary), {"unavailable"})
                self.assertNotIn("device", str(summary))
                for f in d.iterdir():
                    f.unlink()
                d.rmdir()

    def test_replacing_a_battery_or_a_late_reading_invalidates_estimate(self):
        one = self.supply("one", power_now=5800000)
        meter = Discharge(self.root)
        meter.read()
        self.assertIn("unavailable", meter.summary([(0.2, 5)], [(1.1, 9)], 0, 1))
        one.rename(self.root / "two")
        self.assertIsNone(meter.read())
        self.assertIn("unavailable", meter.summary([], [], 0, 1))

    def test_missing_measurements_do_not_imply_a_complete_baseline(self):
        self.supply("one", power_now=5000000)
        meter = Discharge(self.root)
        meter.read()
        good = [(0.1, 5), (1.2, 5)]
        for baseline, active in [(good[:1], good * 2), (good, good[:1]), ([], [])]:
            result = meter.summary(baseline, active, 2, 2)
            self.assertEqual(set(result), {"unavailable"})
        complete = [(i + 0.1, 5) for i in range(4)]
        self.assertEqual(meter.summary(good, complete, 2, 2)["extra_w"], 0)
        self.assertEqual(set(meter.summary(good[:1], complete, 2, 2)), {"unavailable"})

    def test_source_change_during_warmup_prevents_an_estimate(self):
        one = self.supply("one", power_now=7700000)
        meter = Discharge(self.root)
        self.assertEqual(meter.read(), 7.7)
        (one / "status").write_text("Not charging")
        self.assertIsNone(meter.read())
        (one / "status").write_text("Discharging")
        self.assertIsNone(meter.read())
        self.assertIn("unavailable", meter.summary([], [], 0, 1))


class Visits(unittest.TestCase):
    def test_both_profiles_and_camera_flags_have_known_duration(self):
        for profile, n, hz in [("eco", "1024", "30"), ("balanced", "2048", "60")]:
            for length, seconds in [("check", 18), ("five", 363), ("twenty", 1263)]:
                args = visit.options(
                    [
                        "player",
                        "pack",
                        "output",
                        "--display",
                        "virtual",
                        "--profile",
                        profile,
                        "--length",
                        length,
                        "--natural",
                        "--locked",
                    ]
                )
                flags = visit.direction(args)
                for option, expected in [
                    ("--flock", n),
                    ("--fps", hz),
                    ("--stop-after", str(seconds)),
                ]:
                    self.assertEqual(flags[flags.index(option) + 1], expected)
                for flag in ("--idle", "--adaptive", "--span", "--natural", "--locked"):
                    self.assertIn(flag, flags)
                self.assertNotIn("--audio", flags)
                self.assertNotIn("--desktop-v1", flags)
                self.assertEqual(args.power, "unknown")

    def test_system_pressure_never_changes_the_flight_or_saves_absolute_counters(self):
        command = ["player", "pack", "output", "--display", "virtual", "--natural"]
        ordinary = visit.options(command)
        measured = visit.options([*command, "--pressure"])
        self.assertFalse(ordinary.pressure)
        self.assertTrue(measured.pressure)
        self.assertEqual(visit.direction(ordinary), visit.direction(measured))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "log"
            counters = [
                {
                    "cpu_some_us": 9000000,
                    "memory_some_us": 3000000,
                    "io_some_us": 120000,
                },
                {
                    "cpu_some_us": 9100000,
                    "memory_some_us": 3020000,
                    "io_some_us": 121000,
                },
                {
                    "cpu_some_us": 9300000,
                    "memory_some_us": 3020000,
                    "io_some_us": 125000,
                },
            ]
            for enabled in (False, True):
                with (
                    patch.object(visit, "first_picture"),
                    patch.object(visit, "hold"),
                    patch.object(
                        visit.time, "monotonic", side_effect=[0, 0.1, 1.1, 2.1]
                    ),
                    patch.object(visit, "process_counters", return_value=(7, 2048)),
                    patch.object(
                        visit, "pressure_counters", side_effect=counters
                    ) as read,
                    patch.object(visit.subprocess, "Popen") as player,
                ):
                    child = player.return_value.__enter__.return_value
                    child.poll.return_value = None

                    def finish(child=child, **kwargs):
                        log.write_text("visit timer elapsed")
                        child.poll.return_value = 0
                        return 0

                    child.wait.side_effect = finish
                    visit.play([], root, log, None, 2, pressure=enabled)
                self.assertEqual(read.call_count, 3 if enabled else 0)
                path = root / "process.csv"
                data = path.read_text().splitlines()
                self.assertEqual(
                    data[0],
                    "second,elapsed_s,cpu_s,peak_kib"
                    + (",cpu_some_us,memory_some_us,io_some_us" if enabled else ""),
                )
                if enabled:
                    self.assertEqual(
                        [r.split(",")[4:] for r in data[1:]],
                        [
                            ["0", "0", "0"],
                            ["100000", "20000", "1000"],
                            ["300000", "20000", "5000"],
                        ],
                    )
                    costs = visit.process_usage(path, 1, 1)
                    self.assertEqual(costs["cpu_some_pct"], 20)
                    self.assertEqual(costs["memory_some_pct"], 0)
                    self.assertEqual(costs["io_some_pct"], 0.4)
                path.unlink()

    def test_missing_pressure_fails_before_opening_a_window(self):
        args = visit.options(
            ["player", "pack", "output", "--display", "virtual", "--pressure"]
        )
        for problem in (FileNotFoundError(), ValueError()):
            with (
                patch.dict("os.environ", WAYLAND_DISPLAY="test"),
                patch.object(visit, "pressure_counters", side_effect=problem),
                patch.object(visit, "play") as play,
                self.assertRaisesRegex(ValueError, "Omit --pressure"),
            ):
                visit.visit(args)
            play.assert_not_called()

    def test_the_current_session_is_required(self):
        args = visit.options(["player", "pack", "output", "--display", "virtual"])
        with (
            patch.dict("os.environ", {}, clear=True),
            self.assertRaisesRegex(ValueError, "Wayland"),
        ):
            visit.visit(args)

    def test_cancellation_keeps_only_numeric_logs_and_leaves_the_desktop_alone(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            player, pack = root / "player", root / "pack"
            for path in (player, pack):
                path.write_bytes(b"test")
            args = visit.options(
                [str(player), str(pack), str(root / "output"), "--display", "virtual"]
            )

            def cancel(command, scratch, log, meter, duration, *, pressure):
                self.assertFalse(pressure)
                self.assertNotIn(args.output, scratch.parents)
                self.assertNotIn("--desktop-v1", command)
                self.assertEqual(duration, 15)
                self.assertIsNone(meter)
                log.write_text("private driver details")
                for name in ["windows.csv", "process.csv"]:
                    (scratch / name).write_text("1,2,3")
                self.assertEqual(list((args.output / "readings").iterdir()), [])
                raise RuntimeError("Stopped early")

            with (
                patch.dict("os.environ", WAYLAND_DISPLAY="test"),
                patch.object(visit, "play", cancel),
                patch("builtins.print"),
                self.assertRaisesRegex(RuntimeError, "Stopped early"),
            ):
                visit.visit(args)
            files = sorted(f for f in args.output.rglob("*") if f.is_file())
            self.assertEqual([f.name for f in files], ["process.csv", "windows.csv"])
            self.assertTrue(all(f.read_text() == "1,2,3" for f in files))

    def test_use_actual_pixels_scale_and_millihertz_in_panel_order(self):
        a = "display=0 pixels=2160x3840 scale=1.25000 refresh_mhz=59945\n"
        b = "display=1 pixels=1920x1080 scale=1.00000 refresh_mhz=120000\n"
        modes = visit.displays("outputs=2\n" + b + a + b + a)
        self.assertEqual(
            modes,
            [
                {
                    "current_mode": {"width": 2160, "height": 3840, "refresh": 59945},
                    "scale": 1.25,
                },
                {
                    "current_mode": {"width": 1920, "height": 1080, "refresh": 120000},
                    "scale": 1.0,
                },
            ],
        )
        for invalid in (
            a,
            a + b + "outputs=2\n",
            a + b + a.replace("3840", "3820"),
            a + b + a.replace("1.25", "1.75"),
            a + b + b.replace("120000", "60000"),
            a + b.replace("120000", "0"),
            a + b.replace("display=1", "display=2"),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                visit.displays("outputs=2\n" + invalid)


if __name__ == "__main__":
    unittest.main()
