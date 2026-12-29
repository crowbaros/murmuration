import csv
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from measure import order, players
from report import cadence, distribution, report, sensors
from shots import series
from windows import configure, direction, review, settings


class Trial(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_pacing(self):
        self.assertIsNone(distribution([]))
        self.assertEqual(distribution([4, 2, 6])["p95"], 5.8)
        values = cadence(list(enumerate([10, 12.5, 13, 20, 21])), 100)
        self.assertEqual(values["over_budget"], 4)
        self.assertEqual(values["over_125"], 3)
        self.assertEqual(values["within_125_pct"], 40)
        self.assertEqual(values["hitches"], [{"frame": 4, "interval_ms": 21}])
        for invalid in (0, -1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                cadence([(1, 4), (2, invalid), (3, 9)], 60)

    def sensor_file(self):
        path = self.root / "sensors.csv"
        path.write_text(
            "seconds,rss_kib,watts,celsius,utilization,board_mib,clock_mhz,software_thermal,hardware_thermal\n"
            "0,,10,30,1,512,200,No,No\n"
            "1,1024,40,40,35,1024,500,No,No\n"
            "2,2048,60,50,N/A,1024,600,Yes,No\n"
            "3,4096,500,70,90,8192,800,Yes,Yes\n"
        )
        return path

    def test_sensor_window_excludes_warmup_and_teardown(self):
        path = self.sensor_file()
        ambient = sensors(path, 0, 1)
        data = sensors(path, 1, 2, ambient)
        self.assertEqual(data["samples"], 2)
        self.assertEqual(data["watts"]["mean"], 50)
        self.assertEqual(data["utilization"]["samples"], 1)
        self.assertEqual(data["rss_kib"]["peak"], 2048)
        self.assertEqual(data["software_thermal"], {"No": 1, "Yes": 1})
        self.assertEqual(data["hardware_thermal"], {"No": 2})
        self.assertAlmostEqual(data["estimated_delta_wh"], 80 / 3600)
        self.assertIsNone(sensors(path, None, 2))
        self.assertIsNone(sensors(path, 5, 1))
        self.assertIsNone(sensors(self.root / "missing.csv", 0, 5))

    def test_ambient_observations_have_no_infinite_energy(self):
        baseline = sensors(self.sensor_file(), 0, math.inf)
        self.assertEqual(baseline["samples"], 4)
        self.assertNotIn("estimated_wh", baseline)
        json.dumps(baseline, allow_nan=False)

    def recording(self, engine="native", name="scene", frames=3, **changes):
        folder = self.root / engine / name
        folder.mkdir(parents=True, exist_ok=True)
        request = {
            "fps": 50,
            "frames": frames,
            "moment": 691,
            "at": 31,
            "gentle": False,
        }
        meta = {
            "engine": engine,
            "shot": request,
            "pack": "same",
            "executable": engine,
            "observed_start_s": 0,
            "wall_s": 0.1,
        }
        (folder / "record.json").write_text(json.dumps(meta))
        (folder / "runtime.log").write_text("loaded_ms=12.03")
        with (folder / "frames.csv").open("w") as out:
            for i in range(3):
                row = {
                    "frame": i,
                    "world_s": 722 + i / 50,
                    "elapsed_ms": 5 + 20 * i,
                    "interval_ms": 20 if i else 5,
                    "work_ms": 5,
                    "plan_ms": 0.5,
                    "submit_ms": 0.2,
                    "gpu_ms": 4 if i else -1,
                    "paths": 430,
                    "draws": 6,
                    "buffer_w": 3840,
                    "buffer_h": 2160,
                }
                if i == 1:
                    row.update(changes)
                if not i:
                    log = csv.DictWriter(out, fieldnames=row.keys())
                    log.writeheader()
                log.writerow(row)

    def test_paired_capture(self):
        for engine in ("godot", "native"):
            self.recording(engine)
        pair = report(self.root)["shots"]["scene"]["results"]
        self.assertEqual(pair["native"]["sequence"], pair["godot"]["sequence"])
        for result in pair.values():
            self.assertEqual(result["intervals"], 2)
            self.assertEqual(result["interval_ms"]["median"], 20)
            self.assertEqual(result["gpu_samples"], 2)
            self.assertEqual(result["cpu_ms"]["median"], 0.7)
            self.assertEqual(result["loaded_ms"], 12.03)
        for key in ("draws", "paths", "buffer_w", "buffer_h"):
            self.recording("godot", **{key: 5})
            with self.assertRaisesRegex(ValueError, "Frame plans differ"):
                report(self.root)
        self.recording("godot")
        self.recording("native", "unpaired")
        with self.assertRaisesRegex(ValueError, "Incomplete pair"):
            report(self.root)

    def test_damaged_trace(self):
        for change in (
            {"frames": 4},
            {"frame": 2},
            {"world_s": 722.04},
            {"elapsed_ms": 19},
            {"submit_ms": -1},
        ):
            self.recording(**change)
            with self.assertRaises(ValueError):
                report(self.root)

    def test_missing_recordings_are_detected(self):
        self.recording()
        path = self.root / "plan.json"
        scene = report(self.root)["shots"]["scene"]["shot"]
        for engines, shots in [
            (["native", "godot"], {"scene": scene}),
            (["native"], {"scene": scene, "another": scene}),
            (["native"], {"scene": {**scene, "gentle": True}}),
        ]:
            path.write_text(json.dumps({"engines": engines, "shots": shots}))
            with self.assertRaisesRegex(ValueError, "plan"):
                report(self.root)

    def test_open_flight_does_not_stage_the_gathering(self):
        self.assertEqual(direction(None, False), ["--cue", "gathering", "--at", "27"])
        for moment in (0, -5.5, 4820):
            normal = direction(moment, False)
            self.assertEqual(normal, ["--moment", str(moment)])
            self.assertEqual(direction(moment, True), [*normal, "--natural"])
        for moment in (-1e10, 1e10, math.inf, math.nan):
            with self.assertRaises(ValueError):
                direction(moment, True)

    def test_live_lenses_use_the_requested_start_even_during_warmup(self):
        for lens in ("gaze", "catchlight"):
            self.assertEqual(direction(None, False, lens), ["--cue", lens])
            for natural in (True, False):
                flags = direction(386469.55, natural, lens)
                self.assertEqual(flags[:4], ["--cue", lens, "--moment", "386469.55"])
                self.assertEqual("--natural" in flags, natural)
                self.assertNotIn("gathering", flags)
        with self.assertRaises(ValueError):
            direction(float("nan"), False, "gaze")

    def test_rate_overrides_keep_each_output_and_its_scale(self):
        cap, outputs, flags = settings("portrait", 72, [60, 144])
        self.assertEqual(cap, 72)
        self.assertEqual(outputs, [(3840, 2160, 60, 1.5), (1440, 2560, 144, 1.25)])
        self.assertEqual(flags, ["--adaptive"])
        self.assertEqual(settings("portrait")[1][1][2], 60)
        self.assertEqual(settings("mixed144", 72)[1][1][2], 144)
        self.assertEqual(settings("pair", refresh=[60, 120])[0], 60)
        self.assertEqual(settings("5k")[1], [(5120, 2880, 60, 1.25)])
        for cap, rates in [
            (361, None),
            (0, None),
            (60, [60]),
            (60, [0, 144]),
            (60, [60, 361]),
            (60, [59.9399, 120]),
        ]:
            with self.assertRaises(ValueError):
                settings("pair", cap, rates)

    @patch("windows.subprocess.check_output")
    def test_the_staggered_desk_matches_the_film_and_the_odd_join_keeps_every_column(
        self, command
    ):
        for name, rects in (
            ("desk", [(0, 1480, 1920, 1080), (1984, 0, 1440, 2560)]),
            ("odd4k", [(0, 0, 3841, 2160), (3841, 0, 3839, 2160)]),
        ):
            cap, outputs, extra = settings(name, refresh=[60, 75])
            self.assertEqual((cap, extra), (60, ["--adaptive"]))
            records = [
                {
                    "active": True,
                    "rect": {"x": x, "y": y, "width": w, "height": h},
                    "current_mode": {"width": w, "height": h, "refresh": hz * 1000},
                    "scale": 1,
                    "transform": "normal",
                }
                for (x, y, w, h), hz in zip(rects, (60, 75), strict=True)
            ]

            def responses(records):
                return ['[{"success":true}]'] * 2 + [json.dumps(records[::-1])]

            command.reset_mock()
            command.side_effect = responses(records)
            configure({}, outputs, layout=name)
            for i, (x, y, w, h) in enumerate(rects):
                self.assertEqual(
                    command.call_args_list[i].args[0][-1],
                    f"output HEADLESS-{i + 1} mode {w}x{h}@{(60, 75)[i]}Hz scale 1 pos {x} {y}",
                )
            records[0]["rect"]["y"] += 1
            command.side_effect = responses(records)
            with self.assertRaisesRegex(ValueError, "apply layout"):
                configure({}, outputs, layout=name)

    @patch("windows.subprocess.check_output")
    def test_virtual_rates_must_match_to_the_millihertz(self, command):
        _, outputs, _ = settings("hd", refresh=[64.001])
        for actual in (64001, 64000):
            screen = {
                "active": True,
                "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080},
                "current_mode": {"width": 1920, "height": 1080, "refresh": actual},
                "scale": 1,
                "transform": "normal",
            }
            command.side_effect = ['[{"success":true}]'] * 2 + [json.dumps([screen])]
            if actual == 64001:
                configure({}, outputs)
            else:
                with self.assertRaisesRegex(ValueError, "apply layout"):
                    configure({}, outputs)

    def test_mode_and_cap(self):
        table = self.root / "windows.csv"
        table.write_text(
            "panel,frame,elapsed_ms,interval_ms,width,height,paths,detail,world_s,submission\n"
            "0,1,0,0,800,600,50,Full,5.0,1\n"
            "0,2,20,20,800,600,51,Full,5.02,2\n"
            "0,3,40,20,800,600,52,Low,5.04,3\n"
            "0,4,60,20,800,600,53,Low,5.06,4\n"
        )
        mode = {"current_mode": {"width": 800, "height": 600, "refresh": 50000}}
        values = review(table, [mode], 120, 0, 0.06)[0]
        self.assertEqual(values["budget_ms"], 20)
        self.assertEqual(values["maximum_paths"], 52)
        self.assertEqual(values["detail"], ["Full", "Low"])
        self.assertEqual(review(table, [mode], 25, 0, 0.06)[0]["budget_ms"], 40)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            review(table, [mode], 120, 0, 1)
        mode["current_mode"]["width"] = 900
        with self.assertRaisesRegex(ValueError, "unexpected size"):
            review(table, [mode], 120, 0, 0.06)

    def test_panel_timing_and_shared_clock(self):
        table = self.root / "windows.csv"
        mode = {"current_mode": {"width": 800, "height": 600, "refresh": 50000}}
        header = "panel,frame,elapsed_ms,interval_ms,width,height,paths,detail,world_s,submission\n"
        good = header + "".join(
            f"{panel},{i + 1},{20 * i + panel},20,800,600,52,Full,{i * 0.02},{i + 1}\n"
            for i in range(6)
            for panel in range(2)
        )
        table.write_text(good)
        both = review(table, [mode, mode], 60, 0, 0.09)
        self.assertEqual(both[0]["shared_frames"], 4)
        self.assertEqual(both[1]["shared_frames"], 5)
        for error in [
            good.replace("1,3,41,20", "1,3,41,15"),
            good.replace("1,3,41,20", "1,4,41,20"),
            good.replace("0.04,3", "0.03,3", 1),
            good.replace("1,3,41", "-1,3,41"),
        ]:
            table.write_text(error)
            with self.assertRaises(ValueError):
                review(table, [mode, mode], 60, 0, 0.09)

    def test_presented_and_discarded_are_separate_from_queue_time(self):
        table = self.root / "windows.csv"
        feedback = self.root / "feedback.csv"
        mode = {"current_mode": {"width": 800, "height": 600, "refresh": 50000}}
        table.write_text(
            "panel,frame,elapsed_ms,interval_ms,width,height,paths,detail,world_s,submission\n"
            + "".join(
                f"{p},{i + 1},{20 * i},20,800,600,52,Full,{i * 0.02},{i + 1}\n"
                for i in range(6)
                for p in range(2)
            )
        )
        header = "panel,frame,submission,status,relative_ns,refresh_ns,flags\n"
        lines = [
            f"{p},{i + 1},{i + 1},presented,{20_000_000 * i + 500_000 * p},20000000,1\n"
            for i in range(5)
            for p in range(2)
        ]
        lines[2] = "0,2,2,discarded,,,\n"
        feedback.write_text(header + "".join(reversed(lines)))
        readings = review(table, [mode, mode], 120, 0, 0.1, feedback)
        self.assertEqual(readings[0]["interval_ms"]["maximum"], 20)
        left, right = [r["presentation"] for r in readings]
        self.assertEqual(left["presented"], 4)
        self.assertEqual(left["discarded"], 1)
        self.assertEqual(left["over_125"], 1)
        self.assertEqual(left["interval_ms"]["maximum"], 40)
        self.assertEqual(right["shared_presentations"], 4)
        self.assertEqual(right["presentation_skew_ms"]["maximum"], 0.5)
        self.assertEqual(right["refresh_ns"], [20000000])
        self.assertEqual(right["flags"], {1: 5})
        for invalid in (
            lines[:-1],
            lines + [lines[4]],
            lines + ["2,1,1,discarded,,,\n"],
            ["0,1,1,unknown,,,\n", *lines[1:]],
        ):
            feedback.write_text(header + "".join(invalid))
            with self.assertRaises(ValueError):
                review(table, [mode, mode], 120, 0, 0.1, feedback)

    def test_each_player_goes_first_once_per_round_of_shots(self):
        for supplied in ("game", None):
            engines = players(supplied)
            runs = [order(engines, i) for i in range(len(engines))]
            for position in zip(*runs, strict=True):
                self.assertEqual(set(position), set(engines))
            self.assertEqual(order(engines, len(engines)), engines)

    def test_matching_requests(self):
        matrix = series("matrix")
        self.assertEqual(len({s.name for s in matrix}), len(matrix))
        for s in [*matrix, *series("sustained"), *series("thermal"), *series("power")]:
            request = s.request()
            args = s.native()
            self.assertEqual(request["paced"], "--uncapped" not in args)
            self.assertEqual(request["gentle"], "--gentle" in args)
            self.assertEqual(request["locked"], "--locked" in args)
            self.assertEqual(request["samples"] == 1, "--single-sample" in args)
            self.assertEqual(bool(request["panels"]), "--panels" in args)
            for key in ("fps", "moment", "at", "warmup", "seed", "frames", "cue"):
                self.assertEqual(args[args.index("--" + key) + 1], str(request[key]))

    def test_power_changes_only_cadence_then_motion(self):
        high, low, gentle = series("power")

        def content(shot):
            return {
                k: v
                for k, v in shot.request().items()
                if k not in {"fps", "gentle", "warmup", "frames"}
            }

        self.assertEqual(content(high), content(low))
        self.assertEqual(content(low), content(gentle))
        self.assertFalse(high.gentle or low.gentle)
        self.assertTrue(gentle.gentle)
        for shot in (high, low, gentle):
            self.assertEqual(shot.warmup, shot.frames)
            self.assertEqual(shot.frames / shot.fps, 60)
            self.assertTrue(shot.paced)
