import unittest
from pathlib import Path
from types import SimpleNamespace

from playback import CUES, MOMENTS, launch, validate


class Playback(unittest.TestCase):
    def test_the_close_cameras_visit_the_same_evening(self):
        for cue in ("gaze", "catchlight"):
            self.assertIn(cue, CUES)
            self.assertEqual(MOMENTS[cue], 386529.55)
        self.assertEqual(MOMENTS["awakening"], 1083)

    def test_each_engine_can_warm_up_before_the_camera_moves(self):
        args = SimpleNamespace(
            binary="native", pack="pack", godot="godot", unreal="game", hz=60
        )
        folder = Path("samples")
        for engine in ("native", "godot", "unreal"):
            cmd = launch(args, engine, "catchlight", folder, at=-60)
            self.assertIn("-FjordAt=-60" if engine == "unreal" else "--at=-60", cmd)
            if engine == "godot":
                self.assertGreater(cmd.index("--at=-60"), cmd.index("--"))
            for invalid in (float("nan"), float("inf"), -1e10, 1e10):
                with self.assertRaises(ValueError):
                    launch(args, engine, "gaze", folder, at=invalid)
        start = MOMENTS["catchlight"]
        panel = {
            "first_world_s": start + 0.016,
            "last_world_s": start + 299.98,
            "detail": ["Full"],
        }
        log = "prepared pipelines=27\nexit pipelines=27\n"
        self.assertEqual(validate(panel, log, "catchlight", 60, 300, at=-60), 27)
        for invalid in (0, -55, float("nan")):
            with self.assertRaises(ValueError):
                validate(panel, log, "catchlight", 60, 300, at=invalid)

    def test_players_share_cue_cap_pack_and_feedback_directory(self):
        args = SimpleNamespace(binary="native", pack="pack", godot="godot", hz=120)
        root = Path("samples")
        for cue in CUES:
            native = launch(args, "native", cue, root)
            godot = launch(args, "godot", cue, root)
            self.assertEqual(native[native.index("--cue") + 1], cue)
            self.assertEqual(native[native.index("--pack") + 1], args.pack)
            self.assertEqual(native[native.index("--fps") + 1], "120")
            for key, file in (
                ("--timings", "windows.csv"),
                ("--feedback", "feedback.csv"),
            ):
                self.assertEqual(native[native.index(key) + 1], root / file)
            self.assertEqual(godot[godot.index("--max-fps") + 1], "120")
            self.assertEqual(
                godot[godot.index("--") + 1 :],
                ["pack", "--cue=" + cue, "--feedback=samples"],
            )
            self.assertIn("--fullscreen", godot)
            self.assertNotIn("--disable-render-loop", godot)

    def test_window_must_show_the_given_flight_at_full_detail(self):
        for cue in CUES:
            start = MOMENTS[cue] + 3
            record = {
                "first_world_s": start + 0.016,
                "last_world_s": start + 59.98,
                "detail": ["Full"],
            }
            log = "prepared pipelines=27\nexit pipelines=27\n"
            self.assertEqual(validate(record, log, cue, 3, 60), 27)
            for bad in ("", log.rstrip()[:-1], log * 2, log + "ERROR"):
                with self.assertRaises(ValueError):
                    validate(record, bad, cue, 3, 60)
            for change in (
                {"first_world_s": start + 1},
                {"last_world_s": start + 15},
                {"detail": ["Full", "Medium"]},
            ):
                with self.assertRaises(ValueError):
                    validate({**record, **change}, log, cue, 3, 60)
