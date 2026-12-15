import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import live


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.directory = self.out / "timing"
        self.directory.mkdir()
        self.modes = [
            {"current_mode": {"width": 1920, "height": 800, "refresh": 60000}}
        ]
        self.stamps = self.directory / "windows.csv"
        self.answers = self.directory / "feedback.csv"
        self.log = self.out / "game.log"
        self.frames = 792
        self.make_trace()
        treatment = patch.object(live, "treatment", return_value={})
        treatment.start()
        self.addCleanup(treatment.stop)

    def make_trace(self, drop=(), miss=(), prefix=0):
        with self.stamps.open("w") as table, self.answers.open("w") as paper:
            table.write(
                "panel,frame,submission,world_s,elapsed_ms,interval_ms,width,height,paths,detail\n"
            )
            paper.write("panel,frame,submission,status,relative_ns,refresh_ns,flags\n")
            for k in range(self.frames):
                key = f"0,{k + 1},{k + 1}"
                world = (k - 60) / 60 + prefix
                table.write(
                    f"{key},{world},{k * 1000 / 60},{1000 / 60},1920,800,0,Full\n"
                )
                if k not in miss:
                    note = (
                        "discarded,,,"
                        if k in drop
                        else f"presented,{round(k * 1e9 / 60)},16666667,0"
                    )
                    paper.write(f"{key},{note}\n")
        self.log.write_text(
            f"Lookout playback {self.frames} frames 1920 x 800 bearing 1.1 49.2 closures 2\n"
        )

    def review(self):
        return live.review(self.out, self.modes, 1, 60)

    def test_discards_and_gaps(self):
        self.make_trace(drop=[0, 194, 195, 269, 781], miss=[791])
        data = self.review()
        self.assertEqual(data["submitted"], 720)
        self.assertEqual(data["presentation"]["presented"], 717)
        self.assertEqual(data["presentation"]["discarded"], 3)
        self.assertEqual(data["presentation"]["over_125"], 2)
        self.assertEqual(data["submission"]["over_125"], 0)
        self.assertAlmostEqual(data["longest_gap_ms"], 50)
        self.assertEqual(data["first_world_s"], 0)
        self.assertAlmostEqual(data["last_world_s"], 719 / 60)
        self.assertTrue(all(x > 0 for x in data["presented_blink_samples"]))
        self.assertAlmostEqual(data["gesture"]["yaw_span_deg"], 48.1)

    def test_blink_drawn_but_never_shown(self):
        self.make_trace(drop=range(240, 260))
        data = self.review()
        self.assertEqual(data["gesture"]["drawn_blinks"], 2)
        self.assertEqual(data["presented_blink_samples"][0], 0)
        self.assertGreater(data["presented_blink_samples"][1], 0)

    def test_world_clock_matters(self):
        self.make_trace(prefix=0.5)
        with self.assertRaisesRegex(ValueError, "Incomplete live"):
            self.review()

    def test_missing_callbacks(self):
        self.make_trace(miss=[770])
        with self.assertRaisesRegex(ValueError, "Missing presentation"):
            self.review()

    def test_frozen_or_incomplete(self):
        report = self.log.read_text()
        for old, new in [
            ("1.1", "39.1"),
            ("1920", "3840"),
            ("792", "781"),
            ("playback", "frame 1"),
        ]:
            self.log.write_text(report.replace(old, new))
            with self.assertRaises(ValueError):
                self.review()

    def test_native_uses_the_same_clip_at_the_fjord_epoch(self):
        import native_live
        from native_take import MOMENT

        self.make_trace(drop=[0, 194, 195, 269, 781], miss=[791], prefix=MOMENT)
        report = native_live.review(self.out, self.modes, 1, 60)
        self.assertEqual(report["submitted"], 720)
        self.assertEqual(report["presentation"]["presented"], 717)
        self.assertEqual(report["presentation"]["over_125"], 2)
        self.assertAlmostEqual(report["first_world_s"], 0.0)
        self.assertAlmostEqual(report["last_world_s"], 719 / 60, places=6)
        self.assertAlmostEqual(report["longest_gap_ms"], 50, places=5)
        self.assertEqual(report["detail"], ["Full"])
        self.assertTrue(min(report["presented_blink_samples"]) > 0)
        self.make_trace(drop=range(240, 260), prefix=MOMENT)
        self.assertEqual(
            native_live.review(self.out, self.modes, 1, 60)["presented_blink_samples"][
                0
            ],
            0,
        )
        self.make_trace(miss=[500], prefix=MOMENT)
        with self.assertRaisesRegex(ValueError, "Missing presentation"):
            native_live.review(self.out, self.modes, 1, 60)
        self.make_trace(prefix=MOMENT + 0.75)
        with self.assertRaisesRegex(ValueError, "Incomplete live"):
            native_live.review(self.out, self.modes, 1, 60)

    def test_native_launch_starts_before_the_same_gesture(self):
        import native_live
        from native_take import shot

        for name in ("moving", "detail", "fixed"):
            take = shot(name)
            command = native_live.command(
                self.out / "fjord", self.out / "pack", self.directory, name, 60, 30
            )
            self.assertIn("--span", command)
            self.assertNotIn("--adaptive", command)
            self.assertEqual("--locked" in command, take["locked"])
            for flag, value in {
                "cue": take["cue"],
                "moment": take["moment"],
                "at": -60,
                "seed": take["seed"],
                "fps": 30,
                "timings": self.stamps,
                "feedback": self.answers,
            }.items():
                self.assertEqual(
                    str(command[command.index("--" + flag) + 1]), str(value)
                )

    def test_camera_clock_and_window(self):
        args = argparse.Namespace(
            observer=self.out / "observer.so",
            settle=30,
            cap=60,
            build=self.out,
            engine=self.out,
            threaded=False,
            size=(1920, 800),
            jobs=4,
        )
        args.observer.touch()
        args.build.joinpath("Lookout/Content/Vigil").mkdir(parents=True)
        args.build.joinpath("Lookout/Lookout.uproject").touch()
        args.build.joinpath("Lookout/Content/Vigil/TheShore.umap").touch()
        flags = live.command(args, self.out)
        self.assertIn("-LookoutFPS=60", flags)
        self.assertIn("-LookoutCount=721", flags)
        self.assertIn("-LookoutSteps=2", flags)
        env = dict.fromkeys(
            ("WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "WLR_BACKENDS", "XDG_SESSION_TYPE"),
            "",
        )
        with (
            patch("shoot.editor", return_value="editor"),
            patch("shoot.wayland.desktop") as compositor,
            patch("shoot.windows.configure", return_value=self.modes),
            patch("shoot.unreal_player.environment", return_value=env),
        ):
            compositor.return_value.__enter__.return_value = env
            for threads in (False, True):
                args.threaded = threads
                with live.display(args, self.out, live=True) as (cmd, _, modes):
                    self.assertIn("-VSync", cmd)
                    self.assertNotIn("-NoVSync", cmd)
                    self.assertIn("-vulkanpresentmode=2", cmd)
                    self.assertEqual("-norenderthread" in cmd, not threads)
                    self.assertEqual(modes, self.modes)
            args.prepare = False
            with live.display(args, self.out) as (cmd, _, _):
                self.assertIn("-NoVSync", cmd)
                self.assertIn("-norenderthread", cmd)
                self.assertNotIn("-VSync", cmd)


if __name__ == "__main__":
    unittest.main()
