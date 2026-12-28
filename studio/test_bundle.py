"""Check the Studio review folder without a GPU, desktop or Rust toolchain."""

import json
import os
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import bundle
from openings import ARTWORK, SCENES
from render_openings import write_scene

OPTIONS = [
    "--idle",
    "--ready",
    "--snapshot",
    "--snapshot-mark",
    "--stop-after",
    "--ignore-pointer-motion",
    "--follow-power",
    "--from-launch",
    "--hold-shot",
    "--soft-light",
    "--weather-minute",
    "--forecast",
    "--mark",
    "--at-mark",
    "--spectacle-times",
]
INFO = {
    "options": OPTIONS,
    "max_lead_seconds": 1200,
    "watch_from_launch": True,
    "held_advance": True,
    "held_rewind": True,
    "held_snapshot": True,
    "pause_after_playback": True,
    "paused_step_fps": 30,
    "paused_back_frames": 30,
}


class ReviewFolder(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.root = Path(space.name)
        self.out = self.root / "private test"
        self.native = [self.root / f for f in ("record.json", "fjord", "Fjord.pack")]

    def stage(self, args, *, check):
        self.assertTrue(check)
        self.assertEqual(args[-4:-1], self.native)
        output = args[-1]
        output.mkdir()
        (output / "Fjord.pack").write_bytes(b"example pack")
        (output / "fjord").write_bytes(b"checked player")

    @staticmethod
    def opening(native, item, folder):
        path = folder / f"{item.name}.json"
        path.write_text(json.dumps(item.scene.opening()))

    def test_moments_keep_the_original_openings(self):
        self.assemble()
        expected = {
            "after-rain": "0:09:01",
            "last-light": "0:19:15",
            "still": "0:08:03",
            "long-evening": "17:40:09",
        }
        folder = self.out / "moments"
        self.assertEqual({path.stem for path in folder.glob("*.json")}, set(expected))
        for item in ARTWORK:
            opening = self.out / "scenes" / f"{item.name}.json"
            self.assertEqual(json.loads(opening.read_text()), item.scene.opening())
            self.assertIsNone(item.scene.mark)
            if item.name in expected:
                scene = replace(item.scene, mark=expected[item.name])
                if item.name == "long-evening":
                    scene = replace(scene, spectacles="None")
                self.assertEqual(json.loads((folder / opening.name).read_text()), scene.opening())
        self.assertIn("./Studio moments/after-rain.json", (self.out / "Read me.txt").read_text())

    def assemble(self, info=INFO):
        with (
            patch.object(bundle.subprocess, "run", self.stage),
            patch.object(
                bundle.subprocess, "check_output", return_value=json.dumps(info).encode()
            ) as query,
            patch.object(bundle, "write_scene", self.opening),
        ):
            bundle.build(*self.native, self.out)
            query.assert_called_once_with(
                [self.out / "player/fjord", "--studio-info"], stderr=subprocess.PIPE, timeout=5
            )

    def test_never_replace_an_existing_folder(self):
        self.out.mkdir()
        old = self.out / "Studio"
        old.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            self.assemble()
        self.assertEqual(old.read_bytes(), b"original")

    def test_failed_checks_leave_no_review_copy(self):
        with (
            patch.object(bundle.subprocess, "run", self.stage),
            patch.object(bundle.subprocess, "check_output", return_value=json.dumps(INFO).encode()),
            patch.object(bundle, "write_scene", side_effect=ValueError("incompatible flight")),
            self.assertRaisesRegex(ValueError, "incompatible"),
        ):
            bundle.build(*self.native, self.out)
        self.assertFalse(self.out.exists())

    def test_an_older_player_can_replay_every_scene_but_cannot_preview_idle(self):
        with self.assertRaisesRegex(ValueError, "idle preview"):
            self.assemble({**INFO, "options": ["--idle", "--ready"]})
        self.assertFalse(self.out.exists())

    def test_rejects_limited_or_missing_player_capabilities(self):
        for info, reason in (
            ({**INFO, "options": [i for i in OPTIONS if i != "--stop-after"]}, "idle preview"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--snapshot"]}, "F12"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--snapshot-mark"]}, "paused picture"),
            ({**INFO, "max_lead_seconds": 120}, "twenty"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--from-launch"]}, "twenty"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--follow-power"]}, "power"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--hold-shot"]}, "held shot"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--soft-light"]}, "spectacle light"),
            (
                {**INFO, "options": [i for i in OPTIONS if i != "--spectacle-times"]},
                "spectacle times",
            ),
            ({**INFO, "options": " ".join(OPTIONS)}, "invalid"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--weather-minute"]}, "weather"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--forecast"]}, "weather"),
            ({"options": OPTIONS, "max_lead_seconds": 1200}, "paused"),
            ({**INFO, "watch_from_launch": 1}, "paused"),
            ({**INFO, "held_advance": 1}, "later"),
            ({**INFO, "held_rewind": 1}, "earlier"),
            ({k: v for k, v in INFO.items() if k != "held_rewind"}, "earlier"),
            ({**INFO, "pause_after_playback": 1}, "after playback"),
            ({k: v for k, v in INFO.items() if k != "pause_after_playback"}, "after playback"),
            ({**INFO, "held_snapshot": 1}, "after F12"),
            ({k: v for k, v in INFO.items() if k != "held_snapshot"}, "after F12"),
            ({k: v for k, v in INFO.items() if k != "held_advance"}, "later"),
            ({**INFO, "paused_step_fps": 60}, "steps"),
            ({**INFO, "paused_back_frames": 1}, "step back"),
            ({k: v for k, v in INFO.items() if k != "paused_back_frames"}, "step back"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--mark"]}, "time mark"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--at-mark"]}, "time mark"),
            ({k: v for k, v in INFO.items() if k != "paused_step_fps"}, "steps"),
            ({**INFO, "max_lead_seconds": "1200"}, "invalid"),
            (None, "invalid"),
        ):
            with self.subTest(info=info), self.assertRaisesRegex(ValueError, reason):
                self.assemble(info)
            self.assertFalse(self.out.exists())

    def test_an_old_player_cannot_answer_the_studio_query(self):
        with (
            patch.object(bundle.subprocess, "run", self.stage),
            patch.object(
                bundle.subprocess,
                "check_output",
                side_effect=subprocess.CalledProcessError(2, ["fjord"]),
            ),
            self.assertRaisesRegex(ValueError, "matching"),
        ):
            bundle.build(*self.native, self.out)
        self.assertFalse(self.out.exists())

    def test_move_and_launch_from_another_folder_then_detect_damage(self):
        self.assemble()
        moved = self.out.rename(self.root / "The Fjord")
        paths = {p.relative_to(moved).as_posix() for p in moved.rglob("*") if p.is_file()}
        pins = (moved / "SHA256SUMS").read_text()
        self.assertEqual({row[66:] for row in pins.splitlines()}, paths - {"SHA256SUMS"})
        self.assertNotIn(str(self.root), pins)
        self.assertEqual(moved.stat().st_mode & 0o777, 0o700)
        self.assertIn("studio/scenes/README.md", paths)
        self.assertTrue({"studio/display_layout.py", "studio/displays.py"} <= paths)
        self.assertIn("Panorama or Mirror", (moved / "Read me.txt").read_text())
        self.assertIn("studio/snapshot.py", paths)
        self.assertIn("studio/comfort.py", paths)
        self.assertIn("Comfort defaults", (moved / "Read me.txt").read_text())
        self.assertIn("studio/widgets.py", paths)
        self.assertIn("studio/shortcuts.py", paths)
        self.assertIn("F12", (moved / "Read me.txt").read_text())
        for filename in ("weather.py", "forecast.py", "moments.py"):
            self.assertEqual(
                (moved / "studio" / filename).read_bytes(), (bundle.HERE / filename).read_bytes()
            )
        self.assertNotIn("studio/check_wayland.py", paths)
        for item in ARTWORK:
            self.assertIn(f"scenes/{item.name}.json", paths)
            self.assertIn(f"studio/scenes/{item.picture.name}", paths)

        # Stand in for the host's Python. Check the launcher's working
        # directory and argument boundaries without opening a window.
        runner = self.root / "python3"
        runner.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\n')
        runner.chmod(0o700)
        scene = "A turn & a crossing.json"

        def launch():
            return subprocess.run(
                [moved / "Studio", scene],
                check=False,
                cwd=self.root,
                env={**os.environ, "PATH": f"{self.root}:{os.environ['PATH']}"},
                capture_output=True,
                text=True,
            )

        ok = launch()
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(
            ok.stdout.splitlines(),
            [
                str(self.root),
                "-B",
                str(moved / "studio/murmuration-studio"),
                "--player",
                str(moved / "player/fjord"),
                "--pack",
                str(moved / "player/Fjord.pack"),
                scene,
            ],
        )
        for name in (
            "studio/gallery.py",
            "player/Fjord.pack",
            "scenes/march-moon.json",
            "moments/after-rain.json",
        ):
            path = moved / name
            data = path.read_bytes()
            path.write_bytes(b"changed")
            failure = launch()
            self.assertNotEqual(failure.returncode, 0)
            self.assertNotIn(scene, failure.stdout)
            path.write_bytes(data)

    def test_scene_must_replay_byte_for_byte_and_match_the_illustration(self):
        item = SCENES[0]
        settings = {
            "version": 2,
            "world": "murmuration.fjord",
            "moment_s": "383600",
            "flock": 2048,
            "seed": 9801,
            "cue": None,
            "locked": False,
            "natural": True,
            "gentle": False,
            "dim": False,
            "weather": "clearing",
        }
        ok = json.dumps(settings).encode()
        changed = json.dumps({**settings, "seed": 52}).encode()
        for i, pair in enumerate(((ok, ok), (ok, changed), (changed, changed))):
            target = self.root / str(i)
            target.mkdir()
            with patch.object(bundle.subprocess, "check_output", side_effect=pair):
                if i:
                    with self.assertRaisesRegex(ValueError, "Last light"):
                        write_scene(["fjord"], item, target)
                else:
                    self.assertEqual(write_scene(["fjord"], item, target).read_bytes(), ok)
