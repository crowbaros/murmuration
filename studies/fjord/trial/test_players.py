import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from builds import sha
from play import command, options
from screening.build import companions


class ReviewPlayers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.root = folder / "show"
        self.apps = folder / "review-players"
        self.stage = self.apps / ".players"
        self.stage.mkdir(parents=True)
        for name in ("godot", "FjordTrial"):
            (self.stage / name).touch()

    def launch(self, engine, *args):
        flags = options(engine, ["encounter", "awakening"], list(args))
        return command(self.stage, engine, flags)

    def test_unreal_launch_skips_global_shader_precaching_in_both_window_modes(self):
        for flags in ((), ("--fullscreen",)):
            cmd = self.launch("Unreal", *flags)
            self.assertIn("-windowed", cmd)
            self.assertNotIn("-fullscreen", cmd)
            self.assertEqual("-FjordFullscreen" in cmd, bool(flags))
            self.assertIn(
                "-ini:Engine:[SystemSettings]:r.PSOPrecache.GlobalShaders=0", cmd
            )

    def test_join_the_open_world_at_moonlight_without_requesting_a_cue(self):
        for engine in ("Native", "Godot", "Unreal"):
            cmd = self.launch(
                engine, "--moment", "91280", "--at", "812", "--locked", "--paused"
            )
            self.assertFalse(any("cue" in str(arg).lower() for arg in cmd))
            self.assertIn(str(self.stage / "Fjord.pack"), " ".join(map(str, cmd)))
            if engine == "Unreal":
                for flag in ("Moment=91280.0", "At=812.0", "Locked", "Paused"):
                    self.assertIn("-Fjord" + flag, cmd)
            else:
                for flag in ("moment=91280.0", "at=812.0", "locked", "paused"):
                    self.assertIn("--" + flag, cmd)

    def test_directed_flights_and_default(self):
        for engine in ("Native", "Godot", "Unreal"):
            self.assertIn("encounter", " ".join(map(str, self.launch(engine))))
            self.assertNotIn(
                "encounter", " ".join(map(str, self.launch(engine, "clock")))
            )
            flags = ["--at", "-1.25", "--gentle", "--dim", "--natural", "--fullscreen"]
            self.assertEqual(
                self.launch(engine, "awakening", *flags),
                self.launch(engine, "--cue", "awakening", *flags),
            )
            actual = " ".join(
                map(str, self.launch(engine, "awakening", *flags))
            ).lower()
            for word in [
                "awakening",
                "-1.25",
                "gentle",
                "dim",
                "natural",
                "fullscreen",
            ]:
                self.assertIn(word, actual)

    def test_options_must_apply_to_the_chosen_player(self):
        self.assertIn("--span", self.launch("Native", "--span"))
        with contextlib.redirect_stderr(io.StringIO()):
            for bad in (
                ["--moment", "NaN"],
                ["--moment", "10000000000"],
                ["--at", "inf"],
                ["awakening", "--cue", "encounter"],
                ["--span"],
                ["--paus"],
            ):
                for engine in ("Godot", "Unreal"):
                    with self.assertRaises(SystemExit) as result:
                        self.launch(engine, *bad)
                    self.assertEqual(result.exception.code, 2)

    def test_review_commands_only_reference_matching_adjacent_launchers(self):
        path = self.stage / "Fjord.pack"
        path.write_bytes(b"the fjord")
        digest = sha(path)
        player = self.apps / "Godot"
        player.touch()

        def choices():
            return companions(self.root, self.apps, digest)

        with self.assertRaises(ValueError):
            choices()
        player.chmod(0o755)
        self.assertEqual(choices(), {"Godot": "../review-players/Godot"})
        (self.apps / "Unreal").symlink_to("Godot")
        self.assertEqual(choices()["Unreal"], "../review-players/Unreal")
        for folder in (
            self.root,
            self.root / "Godot",
            self.apps.with_name("unusual folder"),
        ):
            with self.assertRaises(ValueError):
                companions(self.root, folder, digest)
        path.write_bytes(b"other flight")
        with self.assertRaises(ValueError):
            choices()
