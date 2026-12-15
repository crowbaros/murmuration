import itertools
import json
import os
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

import unreal_player as unreal
from builds import sha, unreal_build
from measure import players, wayland
from screening.shots import FILMS


class UnrealTrial(unittest.TestCase):
    def test_optional_player_gets_a_window_or_a_fixed_step_job(self):
        self.assertEqual(players(None), ["native", "godot"])
        self.assertEqual(players("game"), ["native", "godot", "unreal"])
        live = unreal.live("game", "pack", "user", (5120, 1440), "great", 144, "data")
        batch = unreal.capture("game", "pack", Path("take/request.json"))
        for cmd in (live, batch):
            for flag in (
                "-FjordPack=pack",
                "-sdlvideodriver=wayland",
                "-NoSplash",
                "-NoAnalytics",
                "-NoTraceServer",
            ):
                self.assertIn(flag, cmd)
        for flag in (
            "-ResX=5120",
            "-ResY=1440",
            "-FjordFPS=144",
            "-FjordCue=great",
            "-FjordFeedback=data",
            "-fullscreen",
            "-vulkanpresentmode=2",
        ):
            self.assertIn(flag, live)
            self.assertNotIn(flag, batch)
        self.assertIn("-FjordJob=take/request.json", batch)
        self.assertIn("-NoThreadTimeout", batch)
        self.assertNotIn("-NoThreadTimeout", live)

    def test_environment_requires_a_private_wayland_socket(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            socket.socket(socket.AF_UNIX) as display,
        ):
            env = {
                "XDG_RUNTIME_DIR": tmp,
                "WAYLAND_DISPLAY": "test",
                "WLR_BACKENDS": "headless",
            }
            with self.assertRaises(ValueError):
                unreal.environment(env)
            display.bind(str(Path(tmp) / "test"))
            self.assertEqual(unreal.environment(env)["SDL_VIDEO_DRIVER"], "wayland")
            for field in (
                {"WLR_BACKENDS": "wayland"},
                {"WAYLAND_DISPLAY": str(Path(tmp) / "test")},
            ):
                with self.assertRaises(ValueError):
                    unreal.environment({**env, **field})

    def test_check_each_job_and_the_scene_identity(self):
        log = "Fjord ready pack=abcd models=25\nFjord complete frames=12 paths=30\nFjord complete frames=6 paths=20"
        unreal.verify(log, "abcd", [12, 6])
        for frames in ([6, 12], [12], [18]):
            with self.assertRaises(RuntimeError):
                unreal.verify(log, "abcd", frames)
        with self.assertRaises(RuntimeError):
            unreal.verify(log, "abc")
        for failure in (
            "Error: invalid",
            "Control listening",
            "Fjord presentation failed",
        ):
            with self.assertRaises(RuntimeError):
                unreal.verify(log + "\n" + failure, "abcd")

    def test_build_tracks_player_bridge_shaders_map_and_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "FjordTrial"
            binary = root / "Binaries/Linux/FjordTrial"
            files = {
                binary: "executable",
                binary.with_name("libfjord_unreal.so"): "bridge",
                root / "Content/Fjord/layout.json": "project",
                root / "Content/Fjord/rest.vert.spv": "project",
                root / "Content/Paks/FjordTrial.pak": "project",
            }
            for file in files:
                file.parent.mkdir(exist_ok=True, parents=True)
                file.write_text("a")
            last = unreal_build(binary)
            for file, field in files.items():
                file.write_text("b")
                changed = unreal_build(binary)
                self.assertEqual({k for k in changed if changed[k] != last[k]}, {field})
                last = changed
            file.unlink()
            with self.assertRaises(ValueError):
                unreal_build(binary)


@unittest.skipUnless(
    os.getenv("FJORD_GAME") and os.getenv("FJORD_PACK"),
    "requires staged Unreal game and pack",
)
class StagedFlight(unittest.TestCase):
    def test_streamed_frames_match_the_last_png_and_preserve_orientation(self):
        game, pack = (
            Path(os.environ[key]).resolve() for key in ("FJORD_GAME", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            raw = folder / "flight.rgba"
            os.mkfifo(raw, mode=0o600)
            png = folder / "last.png"
            job = folder / "flight.json"
            shot = next(f for f in FILMS if f.cue == "landing").shot(False)
            shot.update(
                at=21.7, frames=5, width=960, height=540, raw=str(raw), png=str(png)
            )
            job.write_text(json.dumps([shot]))
            log = folder / "runtime.log"
            with (
                wayland.desktop(folder, folder) as env,
                log.open("wb") as out,
                (folder / "copy").open("wb") as copy,
                subprocess.Popen(["cat", raw], stdout=copy) as stream,
            ):
                try:
                    subprocess.run(
                        unreal.capture(game, pack, job),
                        env=unreal.environment(env),
                        timeout=60,
                        stdout=out,
                        stderr=out,
                        check=True,
                    )
                    self.assertEqual(stream.wait(timeout=10), 0)
                finally:
                    wayland.stop(stream)
            unreal.verify(log.read_text(), sha(pack), [5])
            images = np.fromfile(folder / "copy", np.uint8).reshape((5, 540, 960, 4))
            self.assertTrue(all(np.any(a != b) for a, b in itertools.pairwise(images)))
            with Image.open(png) as target:
                np.testing.assert_array_equal(
                    images[-1, :, :, :3], np.asarray(target.convert("RGB"))
                )
