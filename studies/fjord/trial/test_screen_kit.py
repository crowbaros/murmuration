"""Test the offline checks with a substitute pair and no display."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import screen_kit


class ScreenKit(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.root = Path(space.name)
        self.output = self.root / "Fjord checks"
        self.source = [self.root / name for name in ("record", "player", "pack")]

    def assemble(self):
        def stage(command, *, check):
            self.assertTrue(check)
            self.assertEqual(command[-4:-1], self.source)
            target = command[-1]
            target.mkdir()
            (target / "fjord").write_bytes(b"example")
            (target / "Fjord.pack").write_bytes(b"checked")

        with patch.object(screen_kit.subprocess, "run", stage):
            screen_kit.build(*self.source, self.output)

    def test_keep_existing_and_clean_up_mistakes(self):
        with (
            patch.object(screen_kit.subprocess, "run", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            screen_kit.build(*self.source, self.output)
        self.assertFalse(self.output.exists())
        self.output.mkdir()
        (self.output / "prior").touch()
        with self.assertRaises(FileExistsError):
            self.assemble()
        self.assertTrue((self.output / "prior").exists())

    def test_a_kit_inside_a_checkout_keeps_to_its_own_checked_helper(self):
        self.output = self.root / "output/Fjord checks"
        self.output.parent.mkdir()
        outside = self.root / "engine/tests"
        outside.mkdir(parents=True)
        (outside / "wayland.py").write_text("raise SystemExit('unchecked helper')\n")
        self.assemble()
        result = subprocess.run(
            [self.output / "Check", "report", "--help"],
            check=False,
            env={"PATH": os.environ["PATH"], "HOME": str(self.root)},
            text=True,
            capture_output=True,
            timeout=8,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("unchecked helper", result.stderr)

    def test_all_files_move_together_and_changed_files_stop_the_run(self):
        self.assemble()
        home = self.output.rename(self.root / "Flight & measurements")
        self.assertEqual(home.stat().st_mode & 0o777, 0o700)
        pins = (home / "SHA256SUMS").read_text()
        self.assertNotIn(str(self.root), pins)
        self.assertEqual(
            {p.relative_to(home).as_posix() for p in home.rglob("*") if p.is_file()},
            {"SHA256SUMS", *[r[66:] for r in pins.splitlines()]},
        )

        def run(*args):
            return subprocess.run(
                [home / "Check", *args],
                cwd=self.root,
                check=False,
                env={"PATH": os.environ["PATH"], "HOME": str(self.root)},
                text=True,
                capture_output=True,
                timeout=8,
            )

        help_result = run()
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("physical", help_result.stdout)
        self.assertIn("virtual", help_result.stdout)
        self.assertIn("./Check report VISIT", help_result.stdout)
        self.assertIn("--sections minutes|moments", help_result.stdout)
        self.assertEqual(help_result.stdout.count("--gap-ms MS"), 3)
        self.assertEqual(help_result.stdout.count("--between A B"), 2)
        self.assertIn("--between 1 3", (home / "Read me.txt").read_text())
        self.assertIn("./Check compare FIRST SECOND", help_result.stdout)
        self.assertIn("--motion NEW_FOLDER", help_result.stdout)
        self.assertIn("compare --crossings FIRST SECOND", help_result.stdout)
        self.assertTrue((home / "trial/join_motion.py").is_file())
        for cmd in [
            ("visit", "virtual"),
            ("crossing", "physical"),
            ("replay",),
            ("compare",),
            ("report",),
        ]:
            result = run(*cmd, "--help")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("usage:", result.stdout)
        self.assertNotEqual(run("visit", "results").returncode, 0)
        self.assertNotEqual(run("crossing", "other", "results").returncode, 0)
        self.assertFalse((self.root / "results").exists())
        # Use a shell substitute to inspect the arguments without a compositor.
        runner = self.root / "python3"
        runner.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\n')
        runner.chmod(0o700)
        with patch.dict(
            os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"]
        ):
            run_name = "desk & screen"
            for command, flags in [
                (
                    ("visit", "physical", run_name, "--power", "battery"),
                    ["--display", "physical", run_name, "--power", "battery"],
                ),
                (
                    ("crossing", "virtual", run_name),
                    ["--current", "virtual", "--measure-only", run_name],
                ),
                (("replay", run_name, "--strips"), ["--replay", run_name, "--strips"]),
                (
                    ("replay", run_name, "--motion", "Review films"),
                    ["--replay", run_name, "--motion", "Review films"],
                ),
                (("compare", run_name, "A & B"), [run_name, "A & B"]),
                (
                    ("report", run_name, "--sections", "moments"),
                    [run_name, "--sections", "moments"],
                ),
                (
                    ("report", "--hitches", run_name, "B & C", "--gap-ms", "8"),
                    ["--hitches", run_name, "B & C", "--gap-ms", "8"],
                ),
                (
                    ("compare", "--crossings", run_name, "B & C"),
                    ["--crossings", run_name, "B & C"],
                ),
            ]:
                result = run(*command)
                self.assertEqual(result.returncode, 0, result.stderr)
                call = result.stdout.splitlines()
                self.assertEqual(call[0], str(self.root))
                if command[0] == "report":
                    self.assertEqual(
                        call[1:3], ["-BS", str(home / "trial/screen_report.py")]
                    )
                self.assertEqual(
                    call[-len(flags) - 2 :],
                    [
                        str(home / "player/fjord"),
                        str(home / "player/Fjord.pack"),
                        *flags,
                    ],
                )
            (home / "trial/screen_visit.py").write_bytes(b"changed")
            failed = run("visit", "physical", run_name)
            self.assertNotEqual(failed.returncode, 0)
            self.assertNotIn(run_name, failed.stdout)
        self.assertFalse(list(home.rglob("__pycache__")))


if __name__ == "__main__":
    unittest.main()
