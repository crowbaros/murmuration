import json
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import watch


class Selector(unittest.TestCase):
    def test_every_choice_has_its_own_picture(self):
        names = set()
        for visit in watch.visits():
            names.add(visit.poster())
            for display in watch.DISPLAYS:
                for rate in watch.RATES:
                    options = watch.launch(visit, display, rate, True)
                    self.assertIn("--natural", options)
                    self.assertIn("--adaptive", options)
                    self.assertEqual("--dim" in options, visit.dim)
                    self.assertEqual("--locked" in options, visit.motion == "Fixed")
                    self.assertEqual("--gentle" in options, visit.motion == "Gentle")
                    self.assertEqual("--span" in options, display == "Span displays")
                    self.assertEqual(
                        "--fullscreen" in options, display == "Full screen"
                    )
                    self.assertEqual(
                        options[options.index("--fps") + 1], rate.split()[0]
                    )
                    self.assertEqual(
                        options[options.index("--moment") + 1],
                        str(watch.SKIES[visit.sky]),
                    )
                    self.assertEqual(
                        options[options.index("--cue") + 1], watch.LENSES[visit.lens]
                    )
        self.assertEqual(len(names), 48)

    def test_world_clock_preserves_comfort_but_omits_cue(self):
        folder = Path("a folder with spaces")
        view = watch.Visit("Moonrise", "Close", "Gentle", True)
        options = watch.launch(
            view, "Full screen", "30 fps", False, clock=True, saved=folder
        )
        self.assertNotIn("--cue", options)
        self.assertNotIn("--moment", options)
        self.assertNotIn("--natural", options)
        self.assertIn("--gentle", options)
        self.assertIn("--dim", options)
        self.assertEqual(options[options.index("--bookmarks") + 1], str(folder))
        with patch.dict(os.environ, XDG_STATE_HOME="relative"):
            self.assertTrue(watch.saved_folder().is_absolute())

    def test_the_two_returns_preview_the_same_visits_as_the_films(self):
        combined = list(watch.visits(returns=True))
        self.assertEqual(len({v.poster() for v in combined}), 60)
        clock = set(combined) - set(watch.visits())
        self.assertEqual(len(clock), 12)
        for visit in clock:
            start, offset = {"The return": (267, 25.25), "Moonlight": (25409, 23.65)}[
                visit.sky
            ]
            plan = watch.launch(visit, "Full screen", "60 fps", False)
            preview = visit.preview()
            self.assertEqual(plan.count("--moment"), 1)
            self.assertEqual(preview.count("--at"), 1)
            self.assertEqual(preview.count("--moment"), 1)
            for args in [plan, preview]:
                self.assertEqual("--cue" in args, visit.motion == "Fixed")
                self.assertEqual("--locked" in args, visit.motion == "Fixed")
                self.assertEqual("--gentle" in args, visit.motion == "Gentle")
                self.assertEqual("--dim" in args, visit.dim)
                if visit.motion == "Fixed":
                    self.assertEqual(args[args.index("--cue") + 1], "lookout")
                self.assertNotIn("profile", args)
                moment = float(args[args.index("--moment") + 1])
                at = float(args[args.index("--at") + 1]) if "--at" in args else 0
                self.assertAlmostEqual(
                    moment + at, start + (offset if args == preview else 0)
                )
            for option in ({"clock": True}, {"replay": "bookmark.json"}):
                args = watch.launch(visit, "Window", "30 fps", True, **option)
                for flag in ("--cue", "--moment", "--at"):
                    self.assertNotIn(flag, args)
            self.assertEqual(
                visit.poster(),
                watch.Visit(visit.sky, "Close", visit.motion, visit.dim).poster(),
            )
        self.assertNotEqual(watch.saved_folder(), watch.saved_folder(returns=True))

    def test_formations_reach_the_preview_on_a_continuing_clock(self):
        for name, instant, lead in [
            ("Great Crow", 267 + 8174 / 60, 15),
            ("Stillness", 267 + 67351 / 60, 12),
            ("Awakening", 386543.55, 14),
        ]:
            for motion in watch.MOTION:
                view = watch.Visit(name, motion=motion)
                for ordinary in (False, True):
                    start = watch.launch(view, "Span displays", "60 fps", ordinary)
                    art = view.preview(ordinary)
                    for args, delta in [(start, lead), (art, 0)]:
                        self.assertEqual(args[args.index("--moment") + 1], "0")
                        self.assertAlmostEqual(
                            float(args[args.index("--at") + 1]) + delta,
                            instant,
                        )
                        self.assertEqual("--locked" in args, motion == "Fixed")
                        self.assertEqual("--cue" in args, motion == "Fixed")
                        self.assertEqual("--gentle" in args, motion == "Gentle")
                        if motion != "Gentle":
                            self.assertEqual("--natural" in args, ordinary)
                    self.assertIn("--span", start)
                    self.assertNotIn("--span", art)
                    for opt in ({"clock": True}, {"replay": Path("saved.json")}):
                        args = watch.launch(view, "Window", "30 fps", ordinary, **opt)
                        for flag in ("--at", "--moment", "--cue"):
                            self.assertNotIn(flag, args)
                self.assertEqual(
                    view.poster(True) == view.poster(False), motion == "Gentle"
                )
                self.assertNotEqual(
                    view.poster(), watch.Visit(name, motion=motion, dim=True).poster()
                )

    def test_the_dusk_camera_follows_the_same_evening_to_the_blink(self):
        for lens, cue in [("Both eyes", "gaze"), ("Catchlight", "catchlight")]:
            for dim in (False, True):
                visit = watch.Visit("Awakening", lens, dim=dim)
                start = watch.launch(visit, "Span displays", "60 fps", False)
                for args, delta in [(start, 14), (visit.preview(), 0)]:
                    self.assertEqual(args[args.index("--cue") + 1], cue)
                    self.assertEqual("--dim" in args, dim)
                    moment = float(args[args.index("--moment") + 1])
                    at = float(args[args.index("--at") + 1])
                    self.assertAlmostEqual(moment + at + delta, 386543.55)
                self.assertIn("--span", start)
                self.assertIn(cue, visit.poster())
                self.assertIn((visit, False), watch.pictures(formations=True))
                for overrides in ({"clock": True}, {"replay": Path("last.json")}):
                    args = watch.launch(visit, "Window", "60 fps", False, **overrides)
                    self.assertNotIn("--cue", args)
        for motion in watch.MOTION:
            for ordinary in (False, True):
                if motion == "Follow" and not ordinary:
                    continue
                wide = watch.Visit("Awakening", "Wide", motion)
                for lens in ("Both eyes", "Catchlight"):
                    close = watch.Visit("Awakening", lens, motion)
                    self.assertEqual(close.preview(ordinary), wide.preview(ordinary))
                    self.assertEqual(close.poster(ordinary), wide.poster(ordinary))
                    self.assertEqual(
                        watch.launch(close, "Window", "30 fps", ordinary),
                        watch.launch(wide, "Window", "30 fps", ordinary),
                    )

    def test_one_sunset_has_a_moving_camera_a_fixed_view_and_an_ordinary_sky(self):
        for motion in watch.MOTION:
            for ordinary in (False, True):
                visit = watch.Visit("The Answer", "Close", motion, dim=True)
                shot = visit.preview(ordinary)
                start = watch.launch(visit, "Span displays", "60 fps", ordinary)
                for args, delta in (
                    (start, 0),
                    (shot, 18.4 if ordinary and motion != "Gentle" else 133.15),
                ):
                    self.assertEqual(args[args.index("--moment") + 1], "0")
                    self.assertAlmostEqual(
                        float(args[args.index("--at") + 1]), 1810528 + delta
                    )
                    self.assertEqual("--locked" in args, motion == "Fixed")
                    self.assertEqual("--gentle" in args, motion == "Gentle")
                    self.assertIn("--dim", args)
                    cue = args[args.index("--cue") + 1] if "--cue" in args else None
                    expected = {
                        "Fixed": "lookout",
                        "Follow": None if ordinary else "answer",
                    }
                    self.assertEqual(cue, expected.get(motion))
                self.assertEqual("--natural" in start, ordinary)
                self.assertEqual("--natural" in shot, ordinary and motion != "Gentle")
                self.assertIn("--span", start)
                self.assertEqual(
                    visit.poster(ordinary),
                    watch.Visit("The Answer", "Approach", motion, True).poster(
                        ordinary
                    ),
                )
                for mode in ({"clock": True}, {"replay": Path("last.json")}):
                    resumed = watch.launch(visit, "Window", "60 fps", ordinary, **mode)
                    self.assertFalse({"--cue", "--moment", "--at"} & set(resumed))

    def test_launcher_keeps_zero_for_the_clock_and_uses_a_for_the_answer(self):
        self.assertEqual(list(watch.shortcuts(formations=True)), list("123456789a"))
        self.assertEqual(watch.shortcuts(formations=True)["a"], "The Answer")
        self.assertEqual(list(watch.shortcuts(returns=True)), list("123456"))
        self.assertEqual(list(watch.shortcuts()), list("1234"))

    def test_live_gallery_has_quiet_previews_for_every_formation(self):
        photos = list(watch.pictures(formations=True))
        self.assertEqual(len(photos), 104)
        self.assertEqual(len({v.poster(quiet) for v, quiet in photos}), 104)
        self.assertEqual(len({v for v, quiet in photos if quiet}), 16)
        self.assertEqual(watch.saved_folder(formations=True).name, "live")
        self.assertEqual(
            list(watch.names(formations=True))[:6], list(watch.names(returns=True))
        )
        self.assertEqual(
            list(watch.names(formations=True))[6:],
            ["Great Crow", "Stillness", "Awakening", "The Answer"],
        )
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "fjord").write_bytes(b"test")
            (path / "Fjord.pack").write_bytes(b"scene")

            def paint(cmd, check, timeout):
                cmd[-1].write_text(" ".join(cmd[3:-2]))

            with (
                patch.object(watch.subprocess, "run", side_effect=paint),
                patch("builtins.print"),
            ):
                watch.prepare(path, formations=True)
            watch.verify(path, formations=True)
            watch.verify(path, returns=True)
            (path / "views" / watch.Visit("Stillness").poster(True)).write_bytes(
                b"other"
            )
            watch.verify(path, returns=True)
            with self.assertRaisesRegex(ValueError, "preview"):
                watch.verify(path, formations=True)
            (path / "views" / watch.Visit("Great Crow").poster()).unlink()
            with self.assertRaises(FileNotFoundError):
                watch.verify(path, formations=True)

    def test_the_extended_menu_requires_its_own_previews(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "fjord").write_bytes(b"test")
            (path / "Fjord.pack").write_bytes(b"scene")

            def paint(cmd, check, timeout):
                cmd[-1].write_text(" ".join(cmd[3:-2]))

            with (
                patch.object(watch.subprocess, "run", side_effect=paint),
                patch("builtins.print"),
            ):
                watch.prepare(path, returns=True)
            watch.verify(path, returns=True)
            watch.verify(path)
            poster = path / "views" / watch.Visit("Moonlight").poster()
            poster.write_bytes(b"different")
            watch.verify(path)
            with self.assertRaisesRegex(ValueError, "preview"):
                watch.verify(path, returns=True)

    def test_menu_and_last_moment_share_the_chosen_bookmark_directory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("fjord", "Fjord.pack"):
                (root / name).touch()
            saved = root / "evening"
            saved.mkdir()
            kept = saved / "Fjord-26-2.json"
            kept.write_text("{}")
            argv = ["watch.py", str(root), "--formations", "--bookmarks", str(saved)]
            with (
                patch("sys.argv", argv),
                patch.object(watch, "verify"),
                patch.object(watch, "open_window") as opened,
            ):
                watch.main()
                opened.assert_called_once_with(root, False, True, saved)
            with (
                patch("sys.argv", [*argv, "--latest"]),
                patch.object(watch.os, "execv", side_effect=SystemExit) as execute,
                self.assertRaises(SystemExit),
            ):
                watch.main()
            _, options = execute.call_args.args
            self.assertEqual(options[options.index("--replay") + 1], str(kept))
            self.assertEqual(options[options.index("--bookmarks") + 1], str(saved))
            self.assertIn("--paused", options)

    def test_only_the_latest_saved_file_is_opened_and_paused(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(watch.latest(root))
            prior = root / "Fjord-91280-1.json"
            prior.write_text("{}")
            newest = root / "Fjord-633.125-1.json"
            newest.write_text("{}")
            os.utime(prior, (10, 10))
            os.utime(newest, (11, 11))
            (root / "Fjord-17-2.json").write_bytes(b" " * 8193)
            (root / "Fjord-17-3.json").symlink_to(prior)
            (root / "Fjord-17-4.json").mkdir()
            (root / "Fjord-17-5.json").touch()
            (root / "another.json").write_text("{}")
            self.assertEqual(watch.latest(root), newest)
            choice = watch.Visit("Last gold", "Close", "Gentle", True)
            args = watch.launch(
                choice, "Span displays", "30 fps", True, saved=root, replay=newest
            )
            self.assertEqual(args[args.index("--replay") + 1], str(newest))
            for arg in ("--natural", "--gentle", "--dim", "--paused", "--span"):
                self.assertIn(arg, args)
            for arg in ("--cue", "--moment"):
                self.assertNotIn(arg, args)
            with self.assertRaises(ValueError):
                watch.launch(
                    choice, "Window", "60 fps", False, clock=True, replay=newest
                )

    def test_prepare_uses_the_same_settings_as_playback(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "fjord").write_bytes(b"program")
            (root / "Fjord.pack").write_bytes(b"pack")

            def paint(cmd, check, timeout):
                self.assertTrue(check)
                cmd[-1].write_bytes(cmd[-1].name.encode())

            with (
                patch.object(
                    watch.subprocess,
                    "run",
                    side_effect=subprocess.TimeoutExpired("player", 1),
                ),
                self.assertRaises(subprocess.TimeoutExpired),
            ):
                watch.prepare(root)
            self.assertFalse((root / "views").exists())
            with (
                patch.object(watch.subprocess, "run", side_effect=paint),
                patch("builtins.print"),
            ):
                watch.prepare(root)
                with self.assertRaises(FileExistsError):
                    watch.prepare(root)
            receipt = json.loads((root / "views/pictures.json").read_text())
            self.assertEqual(
                receipt["sources"]["Fjord.pack"], watch.digest(root / "Fjord.pack")
            )
            self.assertEqual(len(receipt["views"]), 48)
            for visit in watch.visits():
                picture = receipt["views"][visit.poster()]
                self.assertEqual(picture["arguments"][5:], visit.options())
                self.assertEqual(
                    picture["sha256"], watch.digest(root / "views" / visit.poster())
                )

            watch.verify(root)
            (root / "views" / watch.Visit().poster()).write_bytes(b"unmatched")
            with self.assertRaisesRegex(ValueError, "preview"):
                watch.verify(root)
            (root / "fjord").write_bytes(b"different player")
            with self.assertRaisesRegex(ValueError, "another player"):
                watch.verify(root)


if __name__ == "__main__":
    unittest.main()
