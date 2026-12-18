import unittest
from pathlib import Path
from types import SimpleNamespace

from playback import launch
from rejoin import BOOKMARKS, Bookmark, clock_check, timeline


class ReturnToFrame(unittest.TestCase):
    def test_the_crow_and_the_flock_resume_at_their_recorded_sunset_instants(self):
        by_name = {mark.name: mark for mark in BOOKMARKS}
        self.assertEqual(len(by_name), len(BOOKMARKS))
        for name, frame in (("look", 1104), ("look-shore", 1104), ("answer", 7989)):
            mark = by_name[name]
            locked = name == "look-shore"
            self.assertEqual(mark.cue, "lookout" if locked else "answer")
            self.assertEqual(mark.controls, ("locked",) if locked else ())
            self.assertAlmostEqual(mark.moment + mark.at, 1810528 + frame / 60)
            if locked:
                self.assertEqual(mark.moment, 0)
            for engine in ("native", "godot", "unreal"):
                args = mark.options(engine)
                flag = "-FjordLocked" if engine == "unreal" else "--locked"
                self.assertEqual(flag in args, locked)

    def test_gentle_clock_at_launch_and_after_a_cue(self):
        samples = [48000, 691, 691.25, 48004.81]
        result = clock_check(samples, 99999, 100001, 100010)
        self.assertAlmostEqual(result["return_error_s"], 0.01)
        for times in (
            [],
            [100000, *samples[1:]],
            [*samples[:-1], 100010],
            [48000, 48004.8],
            [*samples, float("nan")],
        ):
            with self.assertRaises(ValueError):
                clock_check(times, 99999, 100001, 100010)

    def test_first_picture_and_resume_share_an_instant(self):
        mark = Bookmark("turn", "great", 691, -5.25)
        origin = 685.75
        step = [origin + i / 60 for i in range(1, 19)]
        for count in (1, 60):
            result = timeline([origin] * count + step, mark)
            self.assertEqual(result["held_frames"], count)
            self.assertAlmostEqual(result["first_step_s"], 1 / 60)
        for wrong in (
            [],
            [origin] * 10,
            [origin] + step[:3],
            [origin] + [t + 0.8 for t in step],
            [origin] + step + [origin],
            [origin] + step + [float("nan")],
            step,
        ):
            with self.assertRaises(ValueError):
                timeline(wrong, mark)

    def test_clock_has_no_named_event_and_all_players_open_at_the_offset(self):
        mark = Bookmark("watch", "", 91280, 812, ("locked", "dim"))
        args = SimpleNamespace(
            binary="native", unreal="unreal", godot="godot", pack="pack", hz=60
        )
        path = Path("take/samples")
        for engine in ("native", "godot", "unreal"):
            command = launch(args, engine, mark.cue, path, "hd") + mark.options(engine)
            self.assertNotIn("--cue", command)
            self.assertNotIn("", command)
            if engine == "unreal":
                self.assertFalse(any(str(v).startswith("-FjordCue") for v in command))
                for item in ("Moment=91280", "At=812", "Locked", "Dim", "Paused"):
                    self.assertIn("-Fjord" + item, command)
            else:
                for item in ("moment=91280", "at=812", "locked", "dim", "paused"):
                    self.assertIn("--" + item, command)
        self.assertNotIn("--paused", mark.options("native", paused=False))
