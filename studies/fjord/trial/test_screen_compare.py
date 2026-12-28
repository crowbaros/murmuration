"""Replay two synthetic visits without starting a player or using Wayland."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from builds import sha
from discharge import estimate
from screen_visit import direction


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

    def flight(self, dest, profile="eco", power="unknown", locked=True, natural=False):
        folder = dest / "readings"
        folder.mkdir(parents=True, exist_ok=True)
        flags = direction(
            SimpleNamespace(
                length="check", profile=profile, natural=natural, locked=locked
            )
        )
        meta = {
            "binary": sha(self.player),
            "pack": sha(self.pack),
            "warmup": 5,
            "seconds": 10,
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
                "length": "check",
            },
        }
        if power == "battery":
            idle = [(n, 8) for n in range(5)]
            active = [(n, 20 if n < 5 else 11) for n in range(15)]
            meta["discharge"] = {
                "methods": ["power"],
                "baseline_readings": idle,
                "visit_readings": active,
                **estimate(idle, active, 5, 10),
            }
        (folder / "visit.json").write_text(json.dumps(meta))
        stamps = [
            "panel,frame,submission,world_s,elapsed_ms,interval_ms,width,height,paths,detail"
        ]
        callbacks = ["panel,frame,submission,status,relative_ns,refresh_ns,flags"]
        for panel, hz in enumerate((50, 20)):
            for n in range(16 * hz + 1):
                dt = 1000 // hz
                key = f"{panel},{n + 1},{n * dt + 1}"
                stamps.append(
                    f"{key},{165895 + n / hz},{n * dt},{dt},1920,1080,42,Full"
                )
                if panel == 0 and 310 <= n < 314:
                    callbacks.append(f"{key},discarded,,,")
                else:
                    callbacks.append(f"{key},presented,{n * dt * 1000000},0,0")
        (folder / "windows.csv").write_text("\n".join(stamps) + "\n")
        (folder / "feedback.csv").write_text("\n".join(callbacks) + "\n")
        (folder / "process.csv").write_text(
            "second,elapsed_s,cpu_s,peak_kib\n"
            + "".join(f"{i},{i + 0.1},{i / 4},2048\n" for i in range(16))
        )

    def invoke(self, first=None, second=None, success=True):
        result = subprocess.run(
            [
                sys.executable,
                "-BS",
                Path(__file__).with_name("screen_compare.py"),
                self.player,
                self.pack,
                first or self.a,
                second or self.b,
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
