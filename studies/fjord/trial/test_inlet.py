import io
import json
import tarfile
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from flight_plan import command
from inlet import launch, options, pressure_counters
from inlet_report import describe, report
from report import rows


class FilmTiming(unittest.TestCase):
    def visit(self, *flags):
        return options(["player", "pack", "output", *flags])

    def test_fractional_refresh_changes_the_virtual_outputs_only(self):
        start = self.visit("--layout", "hdpair", "--locked", "--natural")
        self.assertEqual([r[2] for r in start.outputs], [60, 120])
        for left, right in [(59.94, 119.88), (119.88, 59.94), (59.951, 120)]:
            args = self.visit(
                "--layout",
                "hdpair",
                "--locked",
                "--natural",
                "--refresh",
                str(left),
                str(right),
            )
            self.assertEqual(
                args.outputs, [(1920, 1080, left, 1), (1920, 1080, right, 1)]
            )
            self.assertEqual(launch(args), launch(start))
        for rates in ("60", "60 120 60", "0 60", "nan 120", "59.9401 120", "60 361"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.visit("--layout", "hdpair", "--refresh", *rates.split())

    def test_pressure_is_opt_in_and_does_not_change_the_flight(self):
        ordinary = self.visit("--take", "split")
        measured = self.visit("--take", "split", "--pressure")
        self.assertFalse(ordinary.pressure)
        self.assertTrue(measured.pressure)
        self.assertEqual(launch(ordinary), launch(measured))

    def test_diagnostics_are_opt_in_and_leave_the_opening_unchanged(self):
        ordinary = self.visit("--take", "open", "--pressure")
        traced = self.visit("--take", "open", "--pressure", "--diagnostics")
        self.assertFalse(ordinary.diagnostics)
        self.assertTrue(traced.diagnostics)
        self.assertEqual(launch(ordinary), launch(traced))

    def test_pressure_uses_the_some_total_for_each_resource(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for n, kind in enumerate(("cpu", "memory", "io"), 1):
                (root / kind).write_text(
                    f"some avg10=2.0 avg60=0.6 avg300=0.25 total={n}\n"
                    "full avg10=0.1 avg60=0.1 avg300=0.1 total=0\n"
                )
            self.assertEqual(
                pressure_counters(root),
                {"cpu_some_us": 1, "memory_some_us": 2, "io_some_us": 3},
            )
            (root / "cpu").write_text("full avg10=0.1 total=0\n")
            with self.assertRaisesRegex(ValueError, "cpu pressure"):
                pressure_counters(root)

    def test_default_still_starts_a_minute_before_the_measured_evening(self):
        args = self.visit()
        self.assertEqual((args.moment, args.warmup, args.seconds), (165900, 60, 1200))
        self.assertEqual(
            launch(args),
            [
                "--flock",
                "2048",
                "--seed",
                "9801",
                "--moment",
                "165840",
                "--span",
                "--adaptive",
                "--fps",
                "60",
                "--stats",
            ],
        )
        self.assertIsNone(args.take)

    def test_launch_and_steering_match_the_display_comparisons(self):
        for name, start, lead, length in [
            ("headland", 383754, 13, 28),
            ("split", 383604, 4, 28),
            ("crow", 676.6, 0, 72),
            ("waterfall", 383600, 0, 152),
            ("overlook", 165900, 0, 172),
            ("climb", 165540, 0, 228),
            ("squall", 91280, 0, 150),
            ("clearing", 383600, 0, 1200),
        ]:
            args = self.visit("--take", name, "--cap", "30", "--locked")
            self.assertEqual(
                (args.moment, args.warmup, args.seconds), (start, lead, length)
            )
            record = command(name, "dual", True, True)
            live = launch(args)
            for option in (
                "--flock",
                "--seed",
                "--moment",
                "--weather",
                "--at",
                "--cue",
            ):
                self.assertEqual(option in record, option in live)
                if option in live:
                    self.assertEqual(
                        live[live.index(option) + 1], record[record.index(option) + 1]
                    )
            self.assertEqual("--natural" in live, name != "crow")
            self.assertEqual(live[live.index("--fps") + 1], "30")
            self.assertIn("--locked", live)

    def test_compare_both_films_from_the_same_initial_frame(self):
        for name in ("evening", "open"):
            args = self.visit("--take", name)
            self.assertEqual(
                (args.moment, args.warmup, args.seconds), (165900, 0, 1200)
            )
            flight = launch(args)
            self.assertEqual("--natural" in flight, name == "open")
            self.assertNotIn("--weather", flight)
            self.assertNotIn("--state", flight)

    def test_a_named_take_owns_its_time_and_cast(self):
        for option in (
            ["--moment", "900"],
            ["--seconds", "15"],
            ["--warmup", "5"],
            ["--flock", "512"],
            ["--natural"],
        ):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                self.visit("--take", "crow", *option)


class InletReport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.visit = self.root / "eco"
        self.visit.mkdir()
        self.data = {
            "binary": "a" * 64,
            "pack": "b" * 64,
            "warmup": 1,
            "seconds": 2,
            "flight": ["--flock", "1024", "--fps", "30", "--natural"],
            "panels": [
                {
                    "mode": {
                        "current_mode": {
                            "width": 640,
                            "height": 360,
                            "refresh": 60000,
                        },
                        "scale": 1,
                    }
                }
            ],
            "pipelines": 29,
            "weather_steps": 350,
            "captures_s": {},
            "last_reported_tick": 165,
        }
        (self.visit / "summary.json").write_text(json.dumps(self.data))
        (self.visit / "runtime.log").write_text(
            "private path\ndecoded_ms=17.3 prepare_ms=21.6\n"
            "panel=0 frame=1 elapsed_ms=10 target_ms=33.333 steering=1024 tick=0\n"
        )
        (self.visit / "windows.csv").write_text(
            "panel,frame,submission,world_s,elapsed_ms,interval_ms,width,height,paths,detail\n"
            "0,1,1,9,10,0,640,360,3000,Full\n"
            "0,2,2,10,1010,1000,640,360,3000,Full\n"
            "0,3,3,10.03,1040,30,640,360,4000,Medium\n"
            "0,4,4,10.07,1080,40,640,360,4000,Medium\n"
            "0,5,5,10.1,1110,30,640,360,500,Medium\n"
            "0,6,6,12,3010,1900,640,360,1,Low\n"
        )
        (self.visit / "feedback.csv").write_text(
            "panel,frame,submission,status,relative_ns,refresh_ns,flags\n"
            "0,2,2,presented,1000000000,0,0\n"
            "0,3,3,discarded,,,\n"
            "0,4,4,presented,1070000000,0,0\n"
            "0,5,5,presented,1100000000,0,0\n"
        )
        (self.visit / "process.csv").write_text(
            "second,elapsed_s,cpu_s,peak_kib\n0,0,1,1024\n1,1,2,2048\n"
            "2,2,3,2048\n3,3,3,3072\n"
        )

    def test_keep_the_largest_reported_rss_when_a_later_estimate_is_lower(self):
        log = self.visit / "process.csv"
        log.write_text(
            "second,elapsed_s,cpu_s,peak_kib\n"
            "0,0,1,956020\n1,1,2,966060\n2,2,3,966012\n3,3,3,965820\n"
        )
        output = self.root / "variable-peak"
        report(output, [self.visit], archive=True)
        (row,) = rows(output / "resources.csv")
        self.assertEqual(float(row["peak_mib"]), round(966060 / 1024, 3))
        self.assertEqual(float(row["cpu_seconds"]), 1)
        with tarfile.open(output / "readings.tar.xz") as archive:
            self.assertEqual(
                archive.extractfile("eco/process.csv").read(), log.read_bytes()
            )
        log.write_text(log.read_text().replace("966012", "0"))
        with self.assertRaisesRegex(ValueError, "process readings"):
            report(self.root / "zero-peak", [self.visit])

    def test_pressure_skips_the_lead_in_and_uses_actual_elapsed_time(self):
        (self.visit / "process.csv").write_text(
            "second,elapsed_s,cpu_s,peak_kib,cpu_some_us,memory_some_us,io_some_us\n"
            "0,0,1,1024,0,0,0\n1,1.25,2,2048,600000,200000,20000\n"
            "2,2.50,3,2048,700000,250000,25000\n3,3.75,3,3072,850000,250000,45000\n"
        )
        output = self.root / "pressure"
        report(output, [self.visit], archive=True)
        (row,) = rows(output / "resources.csv")
        self.assertEqual(float(row["cpu_some_pct"]), 10)
        self.assertEqual(float(row["memory_some_pct"]), 2)
        self.assertEqual(float(row["io_some_pct"]), 1)
        with tarfile.open(output / "readings.tar.xz") as archive:
            archive.extractall(self.root / "raw", filter="data")
        again = self.root / "second"
        report(again, [self.root / "raw/eco"])
        self.assertEqual(
            (output / "resources.csv").read_bytes(),
            (again / "resources.csv").read_bytes(),
        )

    def test_missing_or_reversed_pressure_readings_fail(self):
        path = self.visit / "process.csv"
        sample = (
            "second,elapsed_s,cpu_s,peak_kib,cpu_some_us,memory_some_us,io_some_us\n"
            "0,0,1,1024,0,0,0\n1,1,2,2048,600,900,3\n"
            "2,2,3,2048,700,950,8\n3,3,3,3072,800,950,8\n"
        )
        for old, new in [
            ("io_some_us", "other"),
            ("950,8", "950,"),
            ("700", "500"),
            ("1024,0,0,0", "1024,1,0,0"),
        ]:
            with self.subTest(new=new):
                path.write_text(sample.replace(old, new))
                with self.assertRaisesRegex(ValueError, "pressure"):
                    report(self.root / "bad-pressure", [self.visit])

    def test_raw_files_reproduce_the_visit_without_desktop_logs(self):
        (self.visit / "diagnostics.csv").write_text("private path")
        output = self.root / "first"
        report(output, [self.visit], archive=True)
        (panel,) = rows(output / "live.csv")
        self.assertEqual((panel["discarded"], panel["presented"]), ("1", "3"))
        self.assertEqual(
            (panel["full"], panel["medium"], panel["low"]), ("1", "3", "0")
        )
        self.assertEqual((panel["max_paths"], panel["min_paths"]), ("4000", "500"))
        self.assertEqual(float(panel["within_125_pct"]), 50)
        self.assertEqual(float(panel["target_max_ms"]), 33.333)
        self.assertEqual(panel["tier_changes"], "1")
        (late,) = rows(output / "hitches.csv")
        self.assertEqual((late["frame"], float(late["interval_ms"])), ("4", 70))
        (resource,) = rows(output / "resources.csv")
        self.assertEqual(float(resource["average_cores"]), 0.5)
        self.assertEqual(float(resource["peak_mib"]), 3)
        self.assertNotIn("cpu_some_pct", resource)
        with tarfile.open(output / "readings.tar.xz") as archive:
            self.assertEqual(
                set(archive.getnames()),
                {
                    "eco/" + name
                    for name in (
                        "windows.csv",
                        "feedback.csv",
                        "visit.json",
                        "process.csv",
                    )
                },
            )
            for entry in archive:
                self.assertEqual((entry.uid, entry.gid, entry.mtime), (0, 0, 0))
                self.assertNotIn(b"private path", archive.extractfile(entry).read())
            archive.extractall(self.root / "raw", filter="data")
        again = self.root / "again"
        report(again, [self.root / "raw/eco"], archive=True)
        for file in output.iterdir():
            self.assertEqual(file.read_bytes(), (again / file.name).read_bytes())

    def test_only_an_explicit_trace_is_archived_and_can_be_rebuilt(self):
        self.data["has_diagnostics"] = True
        (self.visit / "summary.json").write_text(json.dumps(self.data))
        trace = self.visit / "diagnostics.csv"
        trace.write_text("submission,steering_ms,steering_steps\n1,1.2,1\n")
        report(self.root / "first", [self.visit], archive=True)
        with tarfile.open(self.root / "first/readings.tar.xz") as archive:
            archive.extractall(self.root / "raw", filter="data")
        self.assertEqual(
            (self.root / "raw/eco/diagnostics.csv").read_bytes(), trace.read_bytes()
        )
        report(self.root / "again", [self.root / "raw/eco"], archive=True)
        self.assertEqual(
            (self.root / "first/readings.tar.xz").read_bytes(),
            (self.root / "again/readings.tar.xz").read_bytes(),
        )

    def test_motion_uses_the_world_times_of_the_pictures_actually_shown(self):
        # Frame three was discarded. The next visible bird advances 55 ms
        # in 70 ms, then 45 ms in 30 ms. Exclude both warmup and shutdown.
        stamps = self.visit / "windows.csv"
        stamps.write_text(stamps.read_text().replace("10.07,", "10.055,"))
        output = self.root / "flight"
        report(output, [self.visit])
        (motion,) = rows(output / "motion.csv")
        self.assertEqual((motion["visit"], motion["panel"]), ("eco", "0"))
        self.assertEqual(int(motion["intervals"]), 2)
        self.assertAlmostEqual(float(motion["world_s_per_s"]), 1)
        self.assertEqual(int(motion["uneven_steps"]), 1)
        self.assertEqual(float(motion["step_maximum_ms"]), 55)
        self.assertEqual(float(motion["step_median_ms"]), 50)
        self.assertEqual(float(motion["error_p99_ms"]), 15)
        self.assertEqual(float(motion["within_125_pct"]), 0)
        (live,) = rows(output / "live.csv")
        self.assertEqual(float(live["within_125_pct"]), 50)
        self.assertFalse((output / "separation.csv").exists())

    def test_world_speed_uses_presentations_at_both_ends(self):
        # The last submission disappears. Only frames two and four survive.
        # The bird advances 70 ms between pictures held 80 ms apart.
        path = self.visit / "feedback.csv"
        path.write_text(
            path.read_text()
            .replace("1070000000", "1080000000")
            .replace("presented,1100000000,0,0", "discarded,,,")
        )
        report(self.root / "check", [self.visit])
        (motion,) = rows(self.root / "check/motion.csv")
        self.assertAlmostEqual(float(motion["world_s_per_s"]), 0.875)
        self.assertEqual(int(motion["uneven_steps"]), 1)

    def test_panel_gap_counts_independent_pictures_until_the_next_presentation(self):
        # The left panel holds the previous picture through its discarded
        # frame. The right panel advances alone at 50 ms. At 70 ms the
        # left overtakes it, then they agree again from 90 to 100 ms.
        self.data["panels"] *= 2
        (self.visit / "summary.json").write_text(json.dumps(self.data))
        with (self.visit / "runtime.log").open("a") as f:
            f.write("panel=1 frame=1 elapsed_ms=10 target_ms=33.333\n")
        with (self.visit / "windows.csv").open("a") as f:
            f.write(
                "1,1,11,9,10,0,640,360,3000,Full\n"
                "1,2,12,10,1010,1000,640,360,3000,Full\n"
                "1,3,13,10.05,1060,50,640,360,4000,Full\n"
                "1,4,14,10.07,1100,40,640,360,4000,Full\n"
                "1,5,15,10.1,1110,10,640,360,500,Full\n"
                "1,6,16,12,3010,1900,640,360,1,Full\n"
            )
        with (self.visit / "feedback.csv").open("a") as f:
            f.write(
                "1,2,12,presented,1000000000,0,0\n"
                "1,3,13,presented,1050000000,0,0\n"
                "1,4,14,presented,1090000000,0,0\n"
                "1,5,15,presented,1100000000,0,0\n"
            )
        output = self.root / "pair"
        report(output, [self.visit], archive=True)
        self.assertEqual([r["shared"] for r in rows(output / "live.csv")], ["0", "0"])
        (held,) = rows(output / "separation.csv")
        self.assertEqual((held["visit"], held["panels"]), ("eco", "2"))
        self.assertEqual(float(held["duration_s"]), 0.1)
        self.assertEqual(float(held["same_pct"]), 60)
        self.assertEqual(float(held["mean_ms"]), 14)
        self.assertEqual(float(held["p50_ms"]), 0)
        self.assertEqual(float(held["p95_ms"]), 50)
        with tarfile.open(output / "readings.tar.xz") as archive:
            archive.extractall(self.root / "held", filter="data")
        again = self.root / "again"
        report(again, [self.root / "held/eco"])
        self.assertEqual(
            (output / "separation.csv").read_bytes(),
            (again / "separation.csv").read_bytes(),
        )

    def test_missing_or_mismatched_measurements_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            report(self.root / "bad", [self.visit, self.visit])
        other = self.root / "other"
        other.mkdir()
        (other / "visit.json").write_text(json.dumps(dict(self.data, pack="c" * 64)))
        with self.assertRaisesRegex(ValueError, "matched"):
            report(self.root / "bad", [self.visit, other])
        (self.visit / "process.csv").write_text("second,elapsed_s,cpu_s,peak_kib\n")
        with self.assertRaisesRegex(ValueError, "process"):
            report(self.root / "bad", [self.visit])

    def test_an_incomplete_presentation_interval_is_never_silently_shortened(self):
        (self.visit / "feedback.csv").write_text(
            "panel,frame,submission,status,relative_ns,refresh_ns,flags\n"
        )
        with self.assertRaisesRegex(ValueError, "Missing presentation"):
            report(self.root / "bad", [self.visit])

    def power(self):
        self.data["ambient"] = {"samples": 1}
        self.data["sensors"] = {}
        (self.visit / "summary.json").write_text(json.dumps(self.data))
        header = (
            "seconds,rss_kib,watts,celsius,utilization,board_mib,clock_mhz,"
            "software_thermal,hardware_thermal\n"
        )
        (self.visit / "ambient.csv").write_text(
            header + "0.01,,20,40,1,1000,400,Not Active,Not Active\n"
        )
        (self.visit / "sensors.csv").write_text(
            header
            + "0.01,1000,300,90,100,5000,2000,Active,Active\n"
            + "1.01,1000,40,50,10,1200,1200,Active,Active\n"
            + "2.01,2000,60,60,20,1400,1500,N/A,Not Active\n"
        )

    def test_battery_table_recomputes_whole_machine_drain_from_the_samples(self):
        meta = describe(self.visit)
        meta["declared"] = {"power": "battery"}
        meta["discharge"] = {
            "methods": ["power"],
            "baseline_readings": [[0.1, 7]],
            "visit_readings": [[0.1, 100], [1.1, 11], [2.2, 13]],
            "baseline_w": 7,
            "flight_w": 12,
            "extra_w": 5,
            "flight_wh": 0.00667,
            "extra_wh": 0.00278,
        }
        path = self.visit / "visit.json"
        path.write_text(json.dumps(meta))
        output = self.root / "battery"
        report(output, [self.visit])
        (battery,) = rows(output / "battery.csv")
        self.assertEqual(battery["methods"], "power")
        self.assertEqual(float(battery["flight_w"]), 12)
        self.assertEqual(float(battery["extra_wh"]), 0.00278)
        (cost,) = rows(output / "resources.csv")
        self.assertNotIn("active_w", cost)
        output = self.root / "timing"
        report(output, [self.visit], timing_only=True)
        self.assertFalse((output / "battery.csv").exists())
        for change in [
            {"flight_w": 13},
            {"baseline_readings": [[1.2, 7]]},
            {"visit_readings": []},
            {"methods": ["some device"]},
        ]:
            with self.subTest(change=change):
                path.write_text(
                    json.dumps({**meta, "discharge": {**meta["discharge"], **change}})
                )
                with self.assertRaisesRegex(ValueError, "discharge"):
                    report(self.root / "bad", [self.visit])
        meta["discharge"] = {"unavailable": "No discharge rate."}
        path.write_text(json.dumps(meta))
        report(self.root / "unknown", [self.visit])
        self.assertFalse((self.root / "unknown/battery.csv").exists())

    def test_power_excludes_warmup_and_distinguishes_thermal_flags(self):
        self.power()
        report(self.root / "power", [self.visit], archive=True)
        (cost,) = rows(self.root / "power/resources.csv")
        self.assertEqual((cost["samples"], cost["idle_samples"]), ("2", "1"))
        self.assertEqual(float(cost["delta_w"]), 30)
        self.assertAlmostEqual(float(cost["delta_wh"]), 30 * 2 / 3600, places=4)
        self.assertEqual(float(cost["peak_c"]), 60)
        self.assertEqual(cost["software_active"], "1")
        self.assertEqual(cost["hardware_active"], "1")
        self.assertEqual(cost["software_unknown"], "1")
        self.assertEqual(cost["hardware_unknown"], "0")
        with tarfile.open(self.root / "power/readings.tar.xz") as archive:
            for table in ("sensors.csv", "ambient.csv"):
                self.assertEqual(
                    archive.extractfile("eco/" + table).read(),
                    (self.visit / table).read_bytes(),
                )

    def test_partial_readings_cannot_stand_for_the_whole_visit(self):
        self.power()
        for name, old, new in [
            ("process", "2,2,3", "2,nan,3"),
            ("process", "2,2,3", "2,2,1"),
            ("sensors", "2000,60", "2000,nan"),
            ("sensors", "2.01", "3.01"),
        ]:
            source = self.visit / (name + ".csv")
            original = source.read_text()
            with self.subTest(name=name, old=old, new=new):
                source.write_text(original.replace(old, new))
                with self.assertRaisesRegex(ValueError, "readings"):
                    report(self.root / f"partial-{new}", [self.visit])
            source.write_text(original)

    def test_late_samples_allow_timing_evidence_but_no_cost_estimates(self):
        self.power()
        path = self.visit / "process.csv"
        path.write_text(path.read_text().replace("2,2,3", "2,3.01,3"))
        with self.assertRaisesRegex(ValueError, "process readings"):
            report(self.root / "bad", [self.visit])
        output = self.root / "timing"
        report(output, [self.visit], archive=True, timing_only=True)
        self.assertFalse((output / "resources.csv").exists())
        (late,) = rows(output / "hitches.csv")
        self.assertEqual((late["frame"], float(late["interval_ms"])), ("4", 70))
        with tarfile.open(output / "readings.tar.xz") as archive:
            self.assertEqual(
                archive.extractfile("eco/process.csv").read(), path.read_bytes()
            )
            archive.extractall(self.root / "late", filter="data")
        raw = self.root / "late/eco"
        with self.assertRaisesRegex(ValueError, "process readings"):
            report(self.root / "still-bad", [raw])
        (raw / "feedback.csv").write_text(
            (raw / "feedback.csv").read_text().split("0,5,5")[0]
        )
        with self.assertRaisesRegex(ValueError, "Missing presentation"):
            report(self.root / "bad-timing", [raw], timing_only=True)

    def test_missing_end_of_the_baseline_and_missing_targets_are_rejected(self):
        self.power()
        self.data["ambient"]["samples"] = 2
        (self.visit / "summary.json").write_text(json.dumps(self.data))
        with self.assertRaisesRegex(ValueError, "power readings"):
            report(self.root / "baseline", [self.visit])
        (self.visit / "runtime.log").write_text("decoded_ms=7 prepare_ms=8\n")
        with self.assertRaisesRegex(ValueError, "target"):
            report(self.root / "target", [self.visit])


if __name__ == "__main__":
    unittest.main()
