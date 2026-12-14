import unittest
from pathlib import Path
from types import SimpleNamespace

from playback import CUES, MOMENTS, launch, validate


class Playback(unittest.TestCase):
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
