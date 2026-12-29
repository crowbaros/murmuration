"""Replay synthetic visits without starting a player or using Wayland."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from builds import sha
from discharge import estimate
from screen_visit import LENGTHS, direction


class Compare(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.root = Path(space.name)
        self.player, self.pack = self.root / "player", self.root / "pack"
        self.player.write_bytes(b"never executable")
        self.pack.write_bytes(b"content")
        self.a = self.root / "Private name"
        self.b = self.root / "Other & private"
        self.flight(self.a)
        self.flight(self.b, profile="balanced")

    def flight(
        self,
        dest,
        profile="eco",
        power="unknown",
        locked=True,
        natural=False,
        length="check",
        offset=0,
    ):
        warmup, seconds = LENGTHS[length]
        folder = dest / "readings"
        folder.mkdir(parents=True, exist_ok=True)
        flags = direction(
            SimpleNamespace(
                length=length, profile=profile, natural=natural, locked=locked
            )
        )
        meta = {
            "binary": sha(self.player),
            "pack": sha(self.pack),
            "warmup": warmup,
            "seconds": seconds,
            "flight": flags,
            "modes": [
                {
                    "current_mode": {"width": 1920, "height": 1080, "refresh": hz},
                    "scale": scale,
                }
                for hz, scale in [(60000, 1.0), (24000, 1.25)]
            ],
            "targets_ms": [[1000 / (30 if profile == "eco" else 60)], [1000 / 24]],
            "captures_s": {},
            "has_sensors": False,
            "declared": {
                "display": "virtual",
                "gpu": "integrated",
                "power": power,
                "profile": profile,
                "length": length,
            },
        }
        if power == "battery":
            idle = [(n, 8) for n in range(warmup)]
            active = [(n, 20 if n < warmup else 11) for n in range(warmup + seconds)]
            meta["discharge"] = {
                "methods": ["power"],
                "baseline_readings": idle,
                "visit_readings": active,
                **estimate(idle, active, warmup, seconds),
            }
        (folder / "visit.json").write_text(json.dumps(meta))
        stamps = [
            "panel,frame,submission,world_s,elapsed_ms,interval_ms,width,height,paths,detail"
        ]
        callbacks = ["panel,frame,submission,status,relative_ns,refresh_ns,flags"]
        # A slow test mode keeps the long fixtures small.
        for panel, hz in enumerate((50, 20) if length == "check" else (4, 4)):
            for n in range((warmup + seconds + 1) * hz + 1):
                dt = 1000 // hz
                key = f"{panel},{n + 1},{n * dt + 1}"
                stamps.append(
                    f"{key},{165900 - warmup + n / hz},{n * dt},{dt},1920,1080,42,Full"
                )
                if panel == 0 and 310 <= n < 314:
                    callbacks.append(f"{key},discarded,,,")
                else:
                    callbacks.append(f"{key},presented,{n * dt * 1000000 + offset},0,0")
        (folder / "windows.csv").write_text("\n".join(stamps) + "\n")
        (folder / "feedback.csv").write_text("\n".join(callbacks) + "\n")
        (folder / "process.csv").write_text(
            "second,elapsed_s,cpu_s,peak_kib\n"
            + "".join(
                f"{i},{i + 0.1},{i / 4},2048\n" for i in range(warmup + seconds + 1)
            )
        )

    def invoke(self, first=None, second=None, success=True):
        return self.offline(
            "screen_compare", first or self.a, second or self.b, success=success
        )

    def offline(self, tool, *visits, success=True):
        result = subprocess.run(
            [
                sys.executable,
                "-BS",
                Path(__file__).with_name(f"{tool}.py"),
                self.player,
                self.pack,
                *visits,
            ],
            check=False,
            cwd=self.root,
            env={"PATH": os.defpath},
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertNotIn(str(self.root), result.stdout + result.stderr)
        self.assertNotIn("private", (result.stdout + result.stderr).lower())
        self.assertNotIn("Traceback", result.stderr)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            return result.stdout
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        return result.stderr

    def change(self, key, value):
        path = self.b / "readings/visit.json"
        meta = json.loads(path.read_text())
        item = meta
        for part in key[:-1]:
            item = item[part]
        item[key[-1]] = value
        path.write_text(json.dumps(meta))

    def test_report_recomputes_in_supplied_order_without_naming_or_editing(self):
        self.flight(self.b, offset=8)
        (self.b / "tables").mkdir()
        (self.b / "tables/live.csv").write_text("private information\n")
        (self.b / "readings/process.csv").unlink()
        before = {f: sha(f) for f in self.root.rglob("*") if f.is_file()}
        out = self.offline("screen_report", self.b, self.a / "readings", "--hitches")
        self.assertIn("Setup checks 2", out)
        self.assertIn("Screen 2", out)
        self.assertIn("41.67 ms", out)
        self.assertIn("52.08 ms", out)
        self.assertRegex(out, r"1/495\s+check")
        self.assertIn("World gap", out)
        self.assertRegex(out, r"(?m)^\s*1\s+unavailable\s+unavailable$")
        self.assertRegex(out, r"(?m)^\s*2\s+0\.2500\s+2\.00$")
        self.assertRegex(
            out, r"(?m)^\s*2\s+1\s+315\s+1\.280\s+100\.000\s+100\.000\s+20\.000$"
        )
        self.assertEqual(
            before, {f: sha(f) for f in self.root.rglob("*") if f.is_file()}
        )

    def test_minutes_count_every_interval_on_each_screen_and_find_the_longest(self):
        self.flight(self.a, length="five")
        out = self.offline(
            "screen_report", self.a, "--sections", "minutes", "--hitches"
        )
        # Four discarded pictures in minute one make one 1250 ms gap.
        # Later minutes include the interval ending on the boundary.
        self.assertRegex(
            out,
            r"(?m)^\s*1\s+1\s+00:00\s+235/235\s+0\.0000\s+235\s+1250\.00\s+18\.500$",
        )
        self.assertRegex(
            out, r"(?m)^\s*1\s+2\s+00:00\s+239/239\s+0\.0000\s+239\s+250\.00\s+0\.250$"
        )
        self.assertRegex(
            out, r"(?m)^\s*1\s+1\s+01:00\s+240/240\s+0\.0000\s+240\s+250\.00\s+60\.000$"
        )
        self.assertEqual(out.count("04:00"), 2)
        self.assertNotIn("05:00", out)
        self.assertIn("Step and Next", out)
        self.assertNotIn("Sections", self.offline("screen_report", self.a))

    def test_moments_compare_identical_windows_even_with_spectacles_off(self):
        for natural in (False, True):
            self.flight(self.a, length="five", natural=natural)
            out = self.offline("screen_report", self.a, "--sections", "moments")
            self.assertEqual(out.count("00:57 Passage"), 2)
            self.assertEqual(out.count("04:03 Feather"), 2)
            self.assertNotIn("Stillness", out)
            self.assertEqual(out.count("120/120"), 4)
            self.assertRegex(out, r"Between\s+955/955")
            self.assertRegex(out, r"Between\s+959/959")
        self.flight(self.b, length="twenty")
        out = self.offline("screen_report", self.b, "--sections", "moments")
        self.assertIn("07:37 Stillness", out)
        self.assertIn("11:22 Great Crow", out)
        self.assertIn("13:36 Last Bird", out)
        self.assertIn("19:14 Inversion", out)
        self.assertEqual(out.count("120/120"), 12)

    def test_short_setup_has_real_budgets_and_no_invented_moments(self):
        self.flight(self.b, offset=9)
        out = self.offline(
            "screen_report", self.b, self.a, "--sections", "moments", "--gap-ms", "50"
        )
        self.assertNotIn("Passage", out)
        self.assertIn("Setup checks 2", out)
        self.assertIn("Longest hold", out)
        self.assertRegex(
            out, r"(?m)^\s*1\s+1\s+Between\s+1/495\s+99\.7980\s+1\s+100\.00\s+1\.280$"
        )
        self.assertRegex(
            out, r"(?m)^\s*2\s+2\s+Between\s+0/199\s+100\.0000\s+0\s+50\.00\s+0\.050$"
        )

    def test_sections_count_boundary_exposures_once_and_show_missing_intervals(self):
        from screen_report import section_rows
        from screen_visit import OPENING

        # Two wait times exactly on the 1.25× and 2× boundaries at 25 Hz.
        # A world clock jump skips Feather, so that row earns no score.
        track = [
            (0, OPENING - 0.2),
            (50_000_000, OPENING - 0.1),
            (130_000_000, OPENING + 42),
            (210_000_001, OPENING + 72),
            (260_000_001, OPENING + 300.1),
        ]
        panel = {"hz": 25, "cap": 60, "duration_s": 300}
        turns = list(section_rows(track, panel, "moments"))
        self.assertEqual(turns[0][1:4], ["1/1", "0.0000", 0])
        self.assertEqual(turns[1][1:], ["—/0", "—", "—", "—", "—"])
        self.assertEqual(turns[2][1:4], ["1/3", "66.6667", 1])
        self.assertEqual(turns[2][-1], "72.000")
        minutes = list(section_rows(track, panel, "minutes"))
        self.assertEqual(
            [row[1] for row in minutes], ["1/2", "1/1", "—/0", "—/0", "0/1"]
        )

    def test_time_past_each_allowance_and_a_delayed_step_at_the_end(self):
        # An ordinary late 60 ms presentation and a final 90 ms stall.
        # Each picture advances the world only 20 ms. The last hitch
        # has no next presentation inside the window.
        path = self.a / "readings/feedback.csv"
        updated = []
        for line in path.read_text().splitlines():
            if line.startswith("0,"):
                row = line.split(",")
                frame = int(row[1])
                if frame >= 500:
                    delay = 40_000_000 + (70_000_000 if frame >= 750 else 0)
                    row[4] = str(int(row[4]) + delay)
                    line = ",".join(row)
            updated.append(line)
        path.write_text("\n".join(updated) + "\n")
        out = self.offline("screen_report", self.a, "--hitches")
        self.assertRegex(out, r"Beyond 1\.25×\s+Beyond 2×")
        # Eco 30 Hz, gaps of 100, 60 and 90 ms over allowances of
        # 41.67 and 66.67 ms. The second screen runs within its 24 Hz budget.
        self.assertRegex(out, r"(?m)^\s*1\s+125\.00\s+56\.67\s+0\.9891")
        self.assertRegex(out, r"(?m)^\s*1\s+0\.00\s+0\.00\s+1\.0")
        self.assertRegex(out, r"Gap \(ms\)\s+Step \(ms\)\s+Next \(ms\)")
        self.assertRegex(out, r"(?m)750\s+9\.980\s+90\.000\s+20\.000\s+—$")
        self.assertNotIn("500  4.980", out)
        self.assertIn("Beyond 1.25×", self.offline("screen_report", self.a))
        self.assertRegex(self.invoke(), r"Beyond 1\.25× \(ms\)\s+125\.00\s+79\.17")

    def test_gap_report_uses_presentations_and_keeps_only_the_first_longest_hold(self):
        self.flight(self.b, offset=8)
        report = self.offline(
            "screen_report", self.a, self.b, "--gap-ms", "50", "--hitches"
        )
        self.assertIn("World gap above 50 ms", report)
        self.assertIn("first common presentation", report)
        # The first screen holds 1.18 through four discards. At 1.25
        # the second screen moves 70 ms ahead, until 1.28 on the first.
        self.assertRegex(
            report, r"(?m)^\s*1\s+0\.302\s+1\s+1\s+30\.000\s+1\.250000\s+30\.000$"
        )
        self.assertRegex(
            report, r"(?m)^\s*2\s+0\.302\s+1\s+1\s+30\.000\s+1\.250000\s+30\.000$"
        )
        self.assertIn("Hitches · end time", report)
        self.assertNotIn("Longest hold", self.offline("screen_report", self.a))
        text = self.offline("screen_compare", self.a, self.b, "--gap-ms", "50")
        self.assertRegex(text, r"Longest hold \(ms\)\s+30\.000\s+30\.000")
        self.assertRegex(text, r"Starts at \(s\)\s+1\.250000\s+1\.250000")
        no_gap = self.offline("screen_report", self.a, "--gap-ms", "70")
        self.assertRegex(no_gap, r"(?m)^\s*1\s+0\.000\s+0\s+0\s+0\.000\s+—\s+0\.000$")

    def add_copy(self, root, delay_ns):
        folder = root / "readings"
        info = folder / "visit.json"
        meta = json.loads(info.read_text())
        for key in ("modes", "targets_ms"):
            meta[key].append(meta[key][0])
        info.write_text(json.dumps(meta))
        for name in ("windows.csv", "feedback.csv"):
            data = folder / name
            rows = data.read_text().splitlines()
            with data.open("a") as out:
                for row in rows:
                    if row.startswith("0,"):
                        fields = row.split(",")
                        fields[0] = "2"
                        if name == "feedback.csv" and fields[3] == "presented":
                            fields[4] = str(int(fields[4]) + delay_ns)
                        print(",".join(fields), file=out)

    def test_choose_one_join_without_ignoring_the_remaining_screen(self):
        self.add_copy(self.a, 0)
        self.add_copy(self.b, 5_000_000)
        args = ("--between", "1", "3", "--gap-ms", "8")
        out = self.offline("screen_compare", self.a, self.b, *args)
        self.assertIn("World gap between screens 1 and 3", out)
        self.assertIn("Screen 2 ·", out)
        self.assertRegex(out, r"Same picture time \(%\)\s+100\.000\s+75\.238")
        self.assertRegex(out, r"Screen 1 ahead \(%\)\s+0\.000\s+24\.762")
        self.assertRegex(out, r"Screen 3 ahead \(%\)\s+0\.000\s+0\.000")
        self.assertRegex(out, r"Time apart \(%\)\s+0\.000\s+24\.762")
        out = self.offline(
            "screen_report", self.b, "--between", "3", "1", "--sections", "minutes"
        )
        self.assertIn("World gap between screens 3 and 1", out)
        self.assertIn("Screen 2 ·", out)
        self.assertIn("Sections ·", out)
        self.assertRegex(out, r"3 ahead %\s+1 ahead %")
        self.assertRegex(out, r"(?m)^\s*1\s+75\.238\s+0\.000\s+24\.762\s+")
        self.assertNotIn("ahead %", self.offline("screen_report", self.a))
        # The second screen contributes no gap, but its feedback still matters.
        path = self.a / "readings/feedback.csv"
        path.write_text(path.read_text().replace("1,111,", "1,10111,", 1))
        self.assertIn(
            "inconsistent", self.offline("screen_report", self.a, *args, success=False)
        )

    def test_reject_unknown_or_repeated_screens_and_a_crossing_override(self):
        for tool, visits in [
            ("screen_report", [self.a]),
            ("screen_compare", [self.a, self.b]),
        ]:
            for a, b in [(0, 1), (1, 1), (1, 3), (-1, 2)]:
                error = self.offline(
                    tool, *visits, "--between", str(a), str(b), success=False
                )
                self.assertIn("two different screen numbers", error)
        error = self.offline(
            "screen_compare",
            self.a,
            self.b,
            "--crossings",
            "--between",
            "1",
            "2",
            success=False,
        )
        self.assertIn("two screens", error)

    def test_a_gap_needs_two_panels_and_a_nonnegative_finite_threshold(self):
        for tool, visits in [
            ("screen_report", [self.a]),
            ("screen_compare", [self.a, self.b]),
        ]:
            for bad in ("-1", "inf", "nan"):
                error = self.offline(tool, *visits, "--gap-ms", bad, success=False)
                self.assertIn("finite", error)
        self.change(
            ["modes"],
            [
                {
                    "current_mode": {"width": 1920, "height": 1080, "refresh": 60000},
                    "scale": 1,
                }
            ],
        )
        self.change(["targets_ms"], [[1000 / 60]])
        error = self.offline("screen_report", self.b, "--gap-ms", "8", success=False)
        self.assertIn("two screens", error)

    def test_setup_checks_never_count_as_sustained_visits(self):
        self.flight(self.b, length="five")
        third = self.root / "long"
        self.flight(third, length="twenty")
        out = self.offline("screen_report", self.a, self.b, third)
        self.assertIn("Setup checks 1", out)
        self.assertIn("Five minutes 1 (plan 3)", out)
        self.assertIn("Twenty minutes 1 (plan 1)", out)
        self.assertIn("1195/1195", out)
        self.assertRegex(out, r"4795/4795\s+no")
        self.assertIn("Every screen reached 99% in 0 of 2 sustained visits", out)
        self.assertIn("Setup checks 1", self.offline("screen_report", self.a))

    def test_one_panel_can_reach_the_target_and_still_hitch(self):
        self.flight(self.b, length="five")
        path = self.b / "readings"
        mode = {"width": 1920, "height": 1080, "refresh": 4000}
        self.change(["modes"], [{"current_mode": mode, "scale": 1}])
        self.change(["targets_ms"], [[250]])
        for filename in ("windows.csv", "feedback.csv"):
            source = path / filename
            source.write_text(source.read_text().split("\n1,1,")[0] + "\n")
        out = self.offline("screen_report", self.b, "--hitches")
        self.assertIn("Every screen reached 99% in 1 of 1 sustained visit.", out)
        self.assertRegex(out, r"1/1195\s+yes")
        self.assertRegex(out, r"315\s+18\.500\s+1250\.000")
        self.assertNotIn("World gap", out)
        self.assertNotIn("Screen 2", out)

    def test_target_counts_intervals_before_rounding(self):
        from screen_report import at_target

        self.assertTrue(at_target({"presented": 101, "over_125": 1}))
        self.assertFalse(at_target({"presented": 100, "over_125": 1}))
        # At four decimal places these round to the same percentage.
        self.assertFalse(at_target({"presented": 50000, "over_125": 500}))
        self.assertTrue(at_target({"presented": 50001, "over_125": 500}))

    def test_report_rejects_reused_data_mismatched_settings_and_partial_visits(self):
        copy = self.root / "copy"
        shutil.copytree(self.a, copy)
        for second in (self.a, self.a / "readings", copy):
            error = self.offline("screen_report", self.a, second, success=False)
            self.assertIn("separate visits", error)
        for options in (
            {"profile": "balanced"},
            {"locked": False},
            {"natural": True},
            {"power": "ac"},
        ):
            self.flight(self.b, offset=8, **options)
            self.offline("screen_report", self.a, self.b, success=False)
        for key, value in [
            (["binary"], "a" * 64),
            (["pack"], "b" * 64),
            (["declared", "display"], "physical"),
            (["declared", "gpu"], "other"),
            (["modes", 1, "current_mode", "refresh"], 23976),
        ]:
            self.flight(self.b, offset=8)
            self.change(key, value)
            self.offline("screen_report", self.a, self.b, success=False)
        self.flight(self.b, offset=8)
        (self.b / "readings/feedback.csv").write_text("private\n")
        self.offline("screen_report", self.a, self.b, success=False)

    def test_report_keeps_battery_methods_separate(self):
        self.flight(self.a, power="battery")
        self.flight(self.b, power="battery", offset=8)
        out = self.offline("screen_report", self.a, self.b)
        self.assertRegex(out, r"8\.0000\s+11\.0000\s+3\.0000\s+0\.03056\s+0\.00833")
        self.change(["discharge", "methods"], ["current × voltage"])
        out = self.offline("screen_report", self.a, self.b)
        self.assertIn("methods differ", out)
        self.assertNotIn("0.00833", out)
        self.change(["discharge"], {"unavailable": "private"})
        out = self.offline("screen_report", self.a, self.b)
        self.assertIn("0.00833", out)
        self.assertRegex(out, r"2\s+unavailable\s+unavailable\s+unavailable")

    def test_recompute_only_from_raw_files_and_keep_each_budget(self):
        (self.b / "tables").mkdir()
        (self.b / "tables/live.csv").write_text("private information\n")
        before = {f: sha(f) for f in self.root.rglob("*") if f.is_file()}
        output = self.invoke()
        self.assertIn("Profile", output)
        self.assertIn("Balanced", output)
        self.assertIn("Screen 2", output)
        self.assertIn("1.25", output)
        self.assertRegex(output, r"Allowance.*41\.67\s+20\.83")
        self.assertRegex(output, r"Allowance.*52\.08\s+52\.08")
        self.assertRegex(output, r"Longest.*100\.00\s+100\.00")
        self.assertRegex(output, r"Beyond 2× \(ms\).*33\.33\s+66\.67")
        self.assertRegex(output, r"Hitches\s+1\s+1")
        self.assertRegex(output, r"Discarded\s+4\s+4")
        self.assertRegex(output, r"World s per second\s+1\.00000\s+1\.00000")
        # Four discarded submissions cause one 100 ms jump on the first
        # display. A 50 ms step on the 24 Hz panel is within its own budget.
        self.assertRegex(output, r"Uneven steps\s+1\s+1")
        self.assertRegex(output, r"Uneven steps\s+0\s+0")
        self.assertRegex(output, r"World step error p99 \(ms\)\s+0\.000\s+0\.000")
        self.assertIn("Mean world gap (ms)", output)
        self.assertIn("Largest world gap (ms)", output)
        self.assertRegex(output, r"CPU.*0\.2500\s+0\.2500")
        self.assertIn("unavailable", output)
        self.assertEqual(output, self.invoke(self.a / "readings", self.b / "readings"))
        self.assertEqual(
            before, {f: sha(f) for f in self.root.rglob("*") if f.is_file()}
        )

    def test_repeat_or_one_changed_setting(self):
        for options, expected in [
            ({}, "Repeat"),
            ({"natural": True}, "Spectacles"),
            ({"locked": False}, "Camera"),
            ({"power": "ac"}, "Power"),
        ]:
            self.flight(self.b, **options)
            self.assertIn(expected, self.invoke().splitlines()[0])
        self.flight(self.b, natural=True, locked=False)
        self.assertIn("one setting", self.invoke(success=False))

    def test_reject_unmatched_or_corrupt_measurements(self):
        for key, value in [
            (["binary"], "f" * 64),
            (["pack"], "a" * 64),
            (["warmup"], 4),
            (["seconds"], 0),
            (["flight", 11], "666"),
            (["declared", "display"], "physical"),
            (["declared", "gpu"], "discrete"),
            (["declared", "profile"], "eco"),
            (["declared", "power"], "private"),
            (["declared", "length"], "twenty"),
            (["modes", 1, "scale"], 2.0),
            (["modes", 1, "current_mode", "refresh"], 23976),
            (["targets_ms", 1], []),
            (["targets_ms", 0, 0], float("nan")),
        ]:
            with self.subTest(key=key):
                self.flight(self.b, "balanced")
                self.change(key, value)
                self.invoke(success=False)
        self.flight(self.b, "balanced")
        self.invoke(second=self.a / "readings", success=False)
        (self.b / "readings/feedback.csv").write_text("incomplete\n")
        self.invoke(success=False)
        self.invoke(first=self.root / "missing", success=False)

    def test_a_wrong_world_time_or_incomplete_window_cannot_pass(self):
        path = self.b / "readings/windows.csv"
        stamps = path.read_text()
        path.write_text(stamps.replace("1659", "1658"))
        self.invoke(success=False)
        path.write_text(stamps.split("1,275,")[0])
        self.invoke(success=False)

    def test_only_measured_pressure_appears_beside_a_mixed_set_of_logs(self):
        self.flight(self.b, offset=8)
        self.assertNotIn("System pressure", self.invoke())
        path = self.a / "readings/process.csv"
        header, *rows = path.read_text().splitlines()
        data = [header + ",cpu_some_us,memory_some_us,io_some_us"]
        for i, row in enumerate(rows):
            # Ignore the much busier warmup when reporting the measured window.
            cpu = 500000 * min(i, 5) + 125000 * max(0, i - 5)
            data.append(f"{row},{cpu},{i * 710},{i * 121}")
        path.write_text("\n".join(data) + "\n")
        out = self.invoke()
        self.assertIn("System pressure", out)
        self.assertRegex(out, r"CPU wait.*12\.5000\s+unavailable")
        self.assertRegex(out, r"Memory wait.*0\.0710\s+unavailable")
        self.assertRegex(out, r"I/O wait.*0\.0121\s+unavailable")
        report = self.offline("screen_report", self.b, self.a)
        self.assertIn("System pressure", report)
        self.assertRegex(
            report, r"(?m)^\s*1\s+unavailable\s+unavailable\s+unavailable$"
        )
        self.assertRegex(report, r"(?m)^\s*2\s+12\.5000\s+0\.0710\s+0\.0121$")
        # A reversed counter cannot become a negative or huge wait estimate.
        path.write_text("\n".join([*data[:-1], rows[-1] + ",0,0,0"]) + "\n")
        self.assertNotIn("System pressure", self.invoke())
        self.assertIn("Screen 2", self.offline("screen_report", self.a))

    def test_missing_process_samples_preserve_timing(self):
        log = self.a / "readings/process.csv"
        log.write_text(log.read_text().replace("4,4.1,", "4,5.1,"))
        self.assertRegex(self.invoke(), r"CPU.*unavailable\s+0\.2500")
        log.unlink()
        self.assertRegex(self.invoke(), r"Peak.*unavailable\s+2\.00")

    def test_compare_only_matching_battery_methods(self):
        self.flight(self.a, power="battery")
        self.flight(self.b, profile="balanced", power="battery")
        output = self.invoke()
        self.assertRegex(output, r"Above desktop.*3\.0000\s+3\.0000")
        self.assertRegex(output, r"Extra energy.*0\.00833\s+0\.00833")
        self.change(["discharge", "methods"], ["current × voltage"])
        self.assertIn("methods differ", self.invoke())
        self.assertNotIn("0.00833", self.invoke())
        self.change(["discharge", "extra_w"], 37.9)
        self.invoke(success=False)
        self.change(["discharge"], {"unavailable": "private"})
        self.assertRegex(self.invoke(), r"Above desktop.*3\.0000\s+unavailable")
        self.flight(self.b, power="ac")
        self.assertRegex(self.invoke(), r"Above desktop.*3\.0000\s+unavailable")
        self.change(["discharge"], {"unavailable": "private"})
        self.invoke(success=False)


if __name__ == "__main__":
    unittest.main()
