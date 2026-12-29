"""Compare two numerical crossing logs without opening a desktop."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from builds import sha
from return_crossing import CAP, FLIGHT, MOMENT, SECONDS, WARMUP, active_modes
from windows import review


class CompareCrossings(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.root = Path(space.name)
        self.pack = self.root / "Fjord.pack"
        self.pack.write_bytes(b"trial")
        self.player = self.root / "Player"
        # A CPU survey only. The centre crosses the middle at five and
        # twenty seconds. The marker never appears in the report.
        self.player.write_text(
            f"#!{sys.executable} -BS\n"
            "import json, sys\n"
            "args = sys.argv[1:]\n"
            "assert args[0] == 'track' and '--pack' in args\n"
            "for index, s in enumerate(args[args.index('--sample-at')+1].split(',')):\n"
            "    t = float(s)\n"
            "    x = 0.5 + (t-5)*(20-t)/1000\n"
            "    bird = [1026,0,1,0,x,0.5,71]\n"
            "    band = dict(kind=9,count=2048,seed=[9801],visibility=dict(full=2048),samples=[bird])\n"
            f"    print(json.dumps(dict(frame=index,time={MOMENT}+t,bands=[band])))\n"
        )
        self.player.chmod(0o700)
        self.first = self.root / "private desk"
        self.second = self.root / "private #2"
        self.capture(self.first, (59940, 119880), 4)
        self.capture(self.second, (120000, 60000), -2)

    def capture(self, folder, rates, skew, *, slow=False):
        folder.mkdir()
        modes = active_modes(
            "outputs=2\n"
            f"display=0 pixels=1920x1080 scale=1.00000 refresh_mhz={rates[0]}\n"
            f"display=1 pixels=1920x1080 scale=1.00000 refresh_mhz={rates[1]}\n"
            "viewport=0 film=3840x1080 crop=1920x1080+0+0\n"
            "viewport=1 film=3840x1080 crop=1920x1080+1920+0\n"
        )
        windows = [
            "panel,frame,submission,world_s,elapsed_ms,interval_ms,width,height,paths,detail"
        ]
        feedback = ["panel,frame,submission,status,relative_ns,refresh_ns,flags"]
        for n in range(28 * 50):
            for panel in range(2):
                key = f"{panel},{n + 1},{n + 1}"
                t = MOMENT + n / 50 + (0.25 if slow and n >= 400 else 0)
                windows.append(f"{key},{t},{20 * n},20,1920,1080,42,Full")
                stamp = (20 * n + 10 + skew * panel) * 1_000_000
                feedback.append(f"{key},presented,{stamp},0,0")
        a, b = folder / "windows.csv", folder / "feedback.csv"
        a.write_text("\n".join(windows) + "\n")
        b.write_text("\n".join(feedback) + "\n")
        trial = {
            "binary": sha(self.player),
            "pack": sha(self.pack),
            "current": "virtual",
            "warmup": WARMUP,
            "seconds": SECONDS,
            "cap": CAP,
            "flight": FLIGHT,
            "refresh": [hz / 1000 for hz in rates],
            "panels": review(a, modes, CAP, WARMUP, SECONDS, b),
        }
        (folder / "summary.json").write_text(json.dumps(trial))
        (folder / "crossing.json").write_text("earlier offline review")

    def report(self, second=None, *, valid=True, extra=()):
        def files():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        before = files()
        result = subprocess.run(
            [
                sys.executable,
                "-BS",
                Path(__file__).with_name("screen_compare.py"),
                self.player,
                self.pack,
                "--crossings",
                self.first,
                second or self.second,
                *extra,
            ],
            check=False,
            env={"PATH": os.defpath},
            capture_output=True,
            text=True,
            timeout=12,
        )
        self.assertEqual(files(), before)
        self.assertNotIn(str(self.root), result.stdout + result.stderr)
        self.assertNotIn("private", result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if valid:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        self.assertNotEqual(result.returncode, 0)
        return result.stderr

    def test_order_handoff_and_pacing_come_from_the_logs(self):
        report = self.report()
        self.assertIn("virtual", report)
        self.assertRegex(report, r"Refresh \(Hz\)\s+59\.940\s+120\.000")
        # The common interval spans 1,199 periods minus the initial skew.
        self.assertRegex(report, r"Same picture time \(%\)\s+80\.013\s+90\.008")
        self.assertRegex(report, r"Presented \(fps\)\s+50\.000\s+50\.000")
        self.assertRegex(report, r"Centre\s+neither\s+both")
        self.assertRegex(report, r"Centre\s+both\s+neither")
        self.assertEqual(report.count("Split (ms)"), 2)
        self.assertRegex(report, r"Split \(ms\)\s+4\.000\s+2\.000")
        self.assertRegex(report, r"World s per second\s+1\.00000\s+1\.00000")
        self.assertIn("Widest split (px)", report)

    def test_timing_holds_are_independent_of_the_bird_crossings(self):
        report = self.report(extra=("--gap-ms", "8"))
        self.assertIn("World gap above 8 ms", report)
        self.assertRegex(report, r"Time apart \(%\)\s+19\.987\s+9\.992")
        self.assertRegex(report, r"Holds\s+1198\s+1198")
        self.assertRegex(report, r"Longest hold \(ms\)\s+4\.000\s+2\.000")
        self.assertRegex(report, r"Starts at \(s\)\s+0\.016000\s+0\.018000")
        self.assertRegex(report, r"Holds over 16 ms\s+0\s+0")
        self.assertRegex(report, r"Unchanged \(ms\)\s+4\.000\s+2\.000")
        none = self.report(extra=("--gap-ms", "20"))
        self.assertRegex(none, r"Holds\s+0\s+0")
        self.assertRegex(none, r"Starts at \(s\)\s+—\s+—")
        self.assertNotIn("Longest hold", self.report())

    def test_skipped_ticks_keep_the_live_feedback_and_omit_only_the_projection(self):
        slow = self.root / "slow"
        self.capture(slow, (60000, 60000), 2, slow=True)
        report = self.report(slow)
        self.assertIn("skipped ticks at submission 401", report)
        self.assertRegex(report, r"Split \(ms\)\s+4\.000\s+unavailable")
        self.assertRegex(report, r"Presented \(fps\)\s+50\.000\s+50\.000")

    def test_failed_survey_keeps_private_paths_out_of_the_report(self):
        self.player.write_text(
            f"#!{sys.executable} -BS\nimport sys\nsys.exit('private ' + sys.argv[0])\n"
        )
        for folder in (self.first, self.second):
            path = folder / "summary.json"
            trial = json.loads(path.read_bytes())
            path.write_text(json.dumps({**trial, "binary": sha(self.player)}))
        self.assertIn("incomplete or inconsistent", self.report(valid=False))

    def test_separate_measurements_and_matching_settings_are_required(self):
        self.assertIn("separate", self.report(self.first, valid=False))
        path = self.second / "summary.json"
        saved = json.loads(path.read_bytes())
        for change in (
            {"current": "physical"},
            {"pack": "other"},
            {"binary": "other"},
            {"flight": []},
            {"refresh": [120, 59.94]},
            {"seconds": 5},
            {"panels": saved["panels"][:1], "refresh": [60]},
        ):
            with self.subTest(change=list(change)):
                path.write_text(json.dumps({**saved, **change}))
                self.report(valid=False)
        path.write_text(json.dumps(saved))
        log = self.second / "feedback.csv"
        log.write_text(
            log.read_text().replace("presented,8008000000,", "presented,8009000000,")
        )
        self.report(valid=False)


if __name__ == "__main__":
    unittest.main()
