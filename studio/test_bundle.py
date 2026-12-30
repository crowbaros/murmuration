"""Check Studio review folders and releases without a GPU, desktop or Rust toolchain."""

import ast
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import bundle
from openings import ARTWORK, GALLERY, PAIRS, SCENES
from render_openings import write_scene
from scene import capture_text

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
    "--clip-mix",
]
INFO = {
    "options": OPTIONS,
    "max_lead_seconds": 1200,
    "watch_from_launch": True,
    "held_advance": True,
    "held_rewind": True,
    "held_snapshot": True,
    "held_clip": True,
    "held_clip_fps": [30, 60],
    "clip_mix": True,
    "pause_after_playback": True,
    "paused_step_fps": 30,
    "mark_subframes": 200,
    "paused_half_steps": True,
    "paused_back_frames": 30,
    "paused_history_keys": True,
}
PLAYER_DOCUMENTS = (
    "LICENSE",
    "Fjord.json",
    "Cargo.lock",
    "THIRD-PARTY.txt",
    "COPYRIGHT-library.html",
    "pair.sha256",
)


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
        (output / "fjord").chmod(0o700)
        (output / "edition.json").write_text('{"target":"x86_64-unknown-linux-gnu"}')
        for name in PLAYER_DOCUMENTS:
            (output / name).write_text(name)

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
            if item in PAIRS:
                self.assertEqual(item.scene.mark, capture_text(item.second, frames=True))
            else:
                self.assertIsNone(item.scene.mark)
            if item.name in expected:
                scene = replace(item.scene, mark=expected[item.name])
                if item.name == "long-evening":
                    scene = replace(scene, spectacles="None")
                self.assertEqual(json.loads((folder / opening.name).read_text()), scene.opening())
        self.assertIn("./Studio moments/after-rain.json", (self.out / "Read me.txt").read_text())

    def test_paired_openings_keep_their_marks_and_each_camera_in_the_review_folder(self):
        self.assemble()
        for item in PAIRS:
            path = self.out / "scenes" / f"{item.name}.json"
            arguments = json.loads(path.read_bytes())
            self.assertEqual(arguments[arguments.index("--mark") + 1], item.scene.mark)
            self.assertEqual("--locked" in arguments, item.scene.fixed)
        text = (self.out / "Read me.txt").read_text()
        for stem in ("crosswind", "divide", "white-ribbon-shore"):
            self.assertIn(f"scenes/{stem}.json", text)

    def test_guide_uses_the_first_turn_in_the_selected_flights(self):
        self.assemble()
        base = self.out / "guide"
        for fixed, camera in ((True, "shore"), (False, "moving")):
            folder = base / camera
            names = {
                "passage",
                "feather",
                "stillness",
                "great-crow",
                "inversion",
                "leviathan",
                "eclipse",
                "awakening",
            }
            if not fixed:
                names.add("last-bird")
            self.assertEqual({path.stem for path in folder.glob("*.json")}, names)
            for path in folder.glob("*.json"):
                args = json.loads(path.read_text())
                self.assertEqual("--locked" in args, fixed)
                self.assertNotIn("--cue", args)
                self.assertIn("--mark", args)
            eclipse = json.loads((folder / "eclipse.json").read_text())
            self.assertEqual(eclipse[eclipse.index("--mark") + 1], "0:13:17")
            self.assertEqual(eclipse[eclipse.index("--moment") + 1], "170264.0")
        last = json.loads((base / "moving/last-bird.json").read_text())
        self.assertEqual(last[last.index("--mark") + 1], "13:36:10")
        self.assertIn("guide/moving/last-bird.json", (self.out / "Read me.txt").read_text())

    def test_missing_spectacle_cannot_leave_a_partial_guide(self):
        with self.assertRaisesRegex(ValueError, "Awakening"):
            self.assemble(missing="awakening")
        self.assertFalse(self.out.exists())

    def assemble(self, info=INFO, *, missing=None, version=None):
        def answer(argv, **_):
            if argv[1] == "--studio-info":
                return json.dumps(info).encode()
            self.assertEqual(argv[-1], "--spectacle-times")
            light = float(argv[argv.index("--moment") + 1])
            times = {
                165900: [
                    ("passage", "0:56:29"),
                    ("plume", "4:03:14"),
                    ("still", "7:36:27"),
                    ("great", "11:22:12"),
                    ("last", "13:36:10"),
                    ("inversion", "19:14:14"),
                ],
                170264: [("eclipse", "0:13:17"), ("eclipse", "3:01:01")],
                11430: [("leviathan", "0:20:25")],
                39020: [("awakening", "0:19:13")],
            }
            moments = [
                {"name": name, "mark": mark}
                for name, mark in times[light]
                if name != missing and not (name == "last" and "--locked" in argv)
            ]
            return json.dumps({"fps": 30, "moments": moments}).encode()

        with (
            patch.object(bundle.subprocess, "run", self.stage),
            patch.object(bundle.subprocess, "check_output", side_effect=answer) as query,
            patch.object(bundle, "write_scene", self.opening),
        ):
            if version is not None:
                return bundle.release(*self.native, self.out, version)
            bundle.build(*self.native, self.out)
            query.assert_any_call(
                [self.out / "player/fjord", "--studio-info"], stderr=subprocess.PIPE, timeout=5
            )
            self.assertEqual(query.call_count, 9)

    def test_never_replace_an_existing_folder(self):
        self.out.mkdir()
        old = self.out / "Studio"
        old.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            self.assemble()
        self.assertEqual(old.read_bytes(), b"original")

    def check_runtime(self, folder):
        # Check the Python 3.10 syntax and local imports without importing GTK.
        for source in (folder / "murmuration-studio", *folder.glob("*.py")):
            tree = ast.parse(source.read_bytes(), feature_version=(3, 10))
            imports = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module)
            for name in imports:
                local = bundle.HERE / f"{name}.py"
                if local.is_file():
                    self.assertEqual((folder / local.name).read_bytes(), local.read_bytes())

    def test_release_is_reproducible_and_runs_after_moving_and_linking(self):
        version = "1.0.0-rc.1"
        name = f"murmuration-studio-{version}-x86_64-unknown-linux-gnu"
        archive = self.assemble(version=version)
        self.assertEqual(archive.name, name + ".tar.xz")
        checksum = self.out / f"{archive.name}.sha256"
        self.assertEqual(set(self.out.iterdir()), {archive, checksum})
        subprocess.run(
            ["sha256sum", "--check", "--strict", "--quiet", checksum.name],
            cwd=self.out,
            check=True,
        )
        self.out = self.root / "second build"
        mask = os.umask(0o077)
        try:
            again = self.assemble(version=version)
        finally:
            os.umask(mask)
        self.assertEqual(bundle.digest(archive), bundle.digest(again))
        executables = {"murmuration-studio", "player/fjord", "check"}
        with tarfile.open(archive) as tar:
            for entry in tar:
                path = Path(entry.name)
                self.assertEqual(path.parts[0], name)
                self.assertNotIn("..", path.parts)
                self.assertTrue(entry.isdir() or entry.isfile())
                self.assertEqual((entry.uid, entry.gid, entry.mtime), (0, 0, 0))
                self.assertEqual((entry.uname, entry.gname), ("", ""))
                execute = entry.isdir() or str(path.relative_to(name)) in executables
                self.assertEqual(entry.mode, 0o755 if execute else 0o644)
            tar.extractall(self.root, filter="data")
        moved = (self.root / name).rename(self.root / "A fjord & its birds")
        self.assertEqual((moved / "VERSION").read_text().strip(), version)
        self.assertEqual(
            (moved / bundle.DESKTOP).read_bytes(), (bundle.HERE / bundle.DESKTOP).read_bytes()
        )
        self.assertIn("Exec=murmuration-studio %f", (moved / bundle.DESKTOP).read_text())
        for name in PLAYER_DOCUMENTS:
            self.assertTrue((moved / "player" / name).is_file())
        notes = (moved / "Read me.txt").read_text()
        self.assertIn("./murmuration-studio scenes/march-moon.json", notes)
        self.assertNotIn("./Studio", notes)
        self.assertNotIn("local review", notes)
        self.assertEqual(len(GALLERY), 36)
        self.assertEqual(
            {p.stem for p in (moved / "scenes").glob("*.json")}, {item.name for item in ARTWORK}
        )
        self.assertEqual(
            {p.name for p in (moved / "studio/scenes").glob("*.jpg")},
            {item.picture.name for item in ARTWORK},
        )
        self.assertFalse(list(moved.rglob("__pycache__")))
        self.assertFalse(list(moved.rglob("test_*.py")))
        self.check_runtime(moved / "studio")
        subprocess.run([moved / "check"], cwd=self.root, check=True)
        link = self.root / "murmuration-studio"
        link.symlink_to(moved / link.name)
        self.check_launcher(moved, link)
        for item in (bundle.DESKTOP, "VERSION", "studio/scenes/last-light.jpg", "player/fjord"):
            path = moved / item
            original = path.read_bytes()
            path.write_bytes(b"changed")
            result = subprocess.run(
                [moved / "check"], cwd=self.root, capture_output=True, check=False
            )
            self.assertNotEqual(result.returncode, 0, item)
            path.write_bytes(original)
        (moved / "player/fjord").chmod(0o644)
        result = subprocess.run([moved / "check"], cwd=self.root, capture_output=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"player/fjord", result.stderr)

    def test_invalid_or_failed_release_leaves_no_download(self):
        for version in ("", "../1", "v1/next", "1\n", "1 2", "v" * 100):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "version"):
                self.assemble(version=version)
            self.assertFalse(self.out.exists())
        with self.assertRaisesRegex(ValueError, "Awakening"):
            self.assemble(version="1.0", missing="awakening")
        self.assertFalse(self.out.exists())
        with (
            patch.object(tarfile, "open", side_effect=OSError("disk full")),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            self.assemble(version="1.0")
        self.assertFalse(self.out.exists())
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            self.assemble(version="1.0")
        self.assertTrue(self.out.is_dir())

    def test_release_cli_checks_the_native_pair_before_running_it(self):
        record, player, pack = self.native
        player.write_text("#!/bin/sh\necho ran > ran-player\nexit 1\n")
        pack.write_bytes(b"wrong pack")
        # Let the real native staging script read this record. The mismatch
        # must stop it before the first player or toolchain command.
        evidence = bundle.HERE.parent / "studies/fjord/native/evidence/pair"
        pins = json.loads((evidence / "2026-12-29-passage.json").read_bytes())
        pins["Cargo.lock"] = bundle.digest(bundle.ENGINE / "Cargo.lock")
        pins["fjord"] = bundle.digest(player)
        record.write_text(json.dumps(pins))
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                bundle.HERE / "bundle.py",
                "--release",
                "1.0.0",
                *self.native,
                self.out,
            ],
            cwd=self.root,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"wrong digest for Fjord.pack", result.stderr)
        self.assertFalse((self.root / "ran-player").exists())
        self.assertFalse(self.out.exists())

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
            ({**INFO, "held_clip": 1}, "clip preview"),
            ({**INFO, "clip_mix": 1}, "clip sound"),
            ({k: v for k, v in INFO.items() if k != "clip_mix"}, "clip sound"),
            ({**INFO, "options": [i for i in OPTIONS if i != "--clip-mix"]}, "clip sound"),
            ({k: v for k, v in INFO.items() if k != "held_clip"}, "clip preview"),
            ({k: v for k, v in INFO.items() if k != "held_snapshot"}, "after F12"),
            ({k: v for k, v in INFO.items() if k != "held_advance"}, "later"),
            ({**INFO, "paused_step_fps": 60}, "steps"),
            ({**INFO, "mark_subframes": 100}, "slow motion"),
            ({k: v for k, v in INFO.items() if k != "mark_subframes"}, "slow motion"),
            ({**INFO, "held_clip_fps": [30]}, "60 fps"),
            ({k: v for k, v in INFO.items() if k != "held_clip_fps"}, "60 fps"),
            ({**INFO, "paused_half_steps": 1}, "half frames"),
            ({k: v for k, v in INFO.items() if k != "paused_half_steps"}, "half frames"),
            ({**INFO, "paused_back_frames": 1}, "step back"),
            ({**INFO, "paused_history_keys": 1}, "Backspace"),
            ({k: v for k, v in INFO.items() if k != "paused_history_keys"}, "Backspace"),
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
        self.assertEqual(
            json.loads((moved / "timebase.json").read_bytes()), {"fps": 30, "subframes": 100}
        )
        self.assertIn("studio/comfort.py", paths)
        self.assertIn("Comfort defaults", (moved / "Read me.txt").read_text())
        self.assertIn("studio/widgets.py", paths)
        self.assertIn("studio/shortcuts.py", paths)
        self.assertIn("F12", (moved / "Read me.txt").read_text())
        self.assertIn("Render the paused frame", (moved / "Read me.txt").read_text())
        for filename in ("weather.py", "forecast.py", "moments.py", "clip_review.py"):
            self.assertEqual(
                (moved / "studio" / filename).read_bytes(), (bundle.HERE / filename).read_bytes()
            )
        self.assertNotIn("studio/check_wayland.py", paths)
        for item in ARTWORK:
            self.assertIn(f"scenes/{item.name}.json", paths)
            self.assertIn(f"studio/scenes/{item.picture.name}", paths)
        self.check_launcher(moved, moved / "Studio")

    def check_launcher(self, moved, launcher):
        # Stand in for the host's Python. Check the launcher's working
        # directory and argument boundaries without opening a window.
        runner = self.root / "python3"
        runner.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\n')
        runner.chmod(0o700)
        scene = "A turn & a crossing.json"

        def launch():
            return subprocess.run(
                [launcher, scene],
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
            "timebase.json",
            "player/Fjord.pack",
            "scenes/march-moon.json",
            "moments/after-rain.json",
            "guide/moving/last-bird.json",
        ):
            path = moved / name
            data = path.read_bytes()
            path.write_bytes(b"changed")
            failure = launch()
            self.assertNotEqual(failure.returncode, 0)
            self.assertNotIn(scene, failure.stdout)
            path.write_bytes(data)
        for name in ("check", "SHA256SUMS"):
            path = moved / name
            data = path.read_bytes()
            with self.subTest(truncated=name):
                try:
                    path.write_bytes(data.splitlines(keepends=True)[0])
                    self.assertNotEqual(launch().returncode, 0)
                finally:
                    path.write_bytes(data)
        sums = moved / "SHA256SUMS"
        data = sums.read_text()
        with self.subTest(commented_checksum=True):
            first, rest = data.splitlines(keepends=True)[0], data.splitlines(keepends=True)[1:]
            try:
                sums.write_text("#" + first[1:] + "".join(rest))
                self.assertNotEqual(launch().returncode, 0)
            finally:
                sums.write_text(data)
        with self.subTest(duplicate_checksum=True):
            lines = data.splitlines(keepends=True)
            try:
                lines[0] = lines[1]
                sums.write_text("".join(lines))
                self.assertNotEqual(launch().returncode, 0)
            finally:
                sums.write_text(data)
        with self.subTest(duplicate_checksum_with_leading_space=True):
            lines = data.splitlines(keepends=True)
            try:
                lines[0] = " " + lines[1]
                sums.write_text("".join(lines))
                self.assertNotEqual(launch().returncode, 0)
            finally:
                sums.write_text(data)
        with self.subTest(duplicate_checksum_with_crlf=True):
            lines = data.splitlines(keepends=True)
            try:
                lines[0] = lines[1].rstrip("\n") + "\r\n"
                sums.write_text("".join(lines))
                self.assertNotEqual(launch().returncode, 0)
            finally:
                sums.write_text(data)
        with self.subTest(duplicate_checksum_with_binary_marker=True):
            lines = data.splitlines(keepends=True)
            try:
                lines[0] = lines[1].replace("  ", " *", 1)
                sums.write_text("".join(lines))
                self.assertNotEqual(launch().returncode, 0)
            finally:
                sums.write_text(data)
        with self.subTest(duplicate_checksum_with_dot_slash=True):
            lines = data.splitlines(keepends=True)
            try:
                lines[0] = lines[1].replace("  ", "  ./", 1)
                sums.write_text("".join(lines))
                self.assertNotEqual(launch().returncode, 0)
            finally:
                sums.write_text(data)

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
