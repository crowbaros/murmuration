import csv
import itertools
import json
import os
import re
import socket
import subprocess
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from PIL import Image

import unreal_player as unreal
from builds import sha, unreal_build
from measure import players, wayland
from opening import SIZE, grab, snapshot
from screening.shots import FILMS
from windows import configure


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
                "-windowed",
                "-NoSplash",
                "-NoAnalytics",
                "-NoTraceServer",
            ):
                self.assertIn(flag, cmd)
        for flag in (
            "-ResX=5120",
            "-ResY=1440",
            "-ini:Engine:[SystemSettings]:r.PSOPrecache.GlobalShaders=0",
            "-FjordFPS=144",
            "-FjordCue=great",
            "-FjordFeedback=data",
            "-FjordFullscreen",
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
            hint = "SDL_VIDEO_WAYLAND_SCALE_TO_DISPLAY"
            self.assertNotIn(hint, unreal.environment(env))
            self.assertEqual(unreal.environment(env, fullscreen=True)[hint], "1")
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
    @contextmanager
    def held_flight(self, size, scale, *others):
        game, pack = (
            Path(os.environ[key]).resolve() for key in ("FJORD_GAME", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            log = folder / "runtime.log"
            cmd = unreal.live(
                game, pack, folder / "profile", (1280, 720), "catchlight", 60
            )
            with wayland.desktop(folder, folder) as env, log.open("wb") as out:
                configure(env, [(*size, 60, scale), *others])
                if others:
                    subprocess.run(
                        ["swaymsg", "focus output HEADLESS-1"],
                        env=env,
                        check=True,
                        timeout=5,
                        stdout=subprocess.DEVNULL,
                    )
                with snapshot(env, folder, scale=scale) as empty:
                    self.assertIsNone(empty.getbbox())
                settings = unreal.environment(env, fullscreen=True)
                settings["XDG_CACHE_HOME"] = str(folder / "cache")
                (folder / "driver").mkdir()
                settings["__GL_SHADER_DISK_CACHE_PATH"] = str(folder / "driver")

                def press(key):
                    subprocess.run(
                        ["wtype", "-s", "200", "-k", key, "-s", "150"],
                        check=True,
                        env=env,
                        timeout=5,
                    )

                with subprocess.Popen(
                    [*cmd, "-FjordAt=16.1", "-FjordLocked", "-FjordPaused"],
                    env=settings,
                    stdout=out,
                    stderr=out,
                ) as player:
                    try:
                        wayland.wait(
                            lambda: "Fjord window " in log.read_text(),
                            "Missing fullscreen picture",
                            timeout=60,
                        )
                        yield env, log, press
                        self.assertEqual(player.wait(timeout=5), 0)
                    finally:
                        wayland.stop(player)
            text = log.read_text()
            unreal.verify(text, sha(pack))
            hidden = text.find("Fjord window hidden")
            self.assertGreaterEqual(hidden, 0, "Window stayed up until exit")
            self.assertLess(hidden, text.index("Engine exit requested"))

    def test_fullscreen_keeps_output_pixels_at_fractional_scale(self):
        size = (2560, 1440)
        with self.held_flight(size, 1.25) as (_, log, press):
            wayland.wait(
                lambda: f"Fjord window {size[0]}x{size[1]}" in log.read_text(),
                "Missing full-resolution render target",
            )
            press("Escape")
            sizes = re.findall(r"Fjord window (\d+)x(\d+)", log.read_text())
            self.assertEqual(tuple(map(int, sizes[-1])), size)

    def test_fullscreen_stays_on_the_focused_output(self):
        with self.held_flight(SIZE, 1, (2560, 1440, 60, 1.25)) as (env, log, press):

            def has_focus(node):
                if node.get("focused") and node.get("fullscreen_mode") == 1:
                    return node.get("visible")
                return any(
                    has_focus(child) for child in node["nodes"] + node["floating_nodes"]
                )

            def fullscreen():
                tree = json.loads(
                    subprocess.check_output(
                        ["swaymsg", "-r", "-t", "get_tree"], env=env, timeout=5
                    )
                )
                return any(
                    output["name"] == "HEADLESS-1" and has_focus(output)
                    for output in tree["nodes"]
                )

            wayland.wait(
                fullscreen, "Fullscreen client missing from the focused output"
            )
            self.assertTrue(grab(env, log.parent).any())
            press("Escape")
            sizes = re.findall(r"Fjord window (\d+)x(\d+)", log.read_text())
            self.assertEqual(tuple(map(int, sizes[-1])), SIZE)

    def test_escape_clears_the_private_output_before_shutdown(self):
        with self.held_flight(SIZE, 1) as (env, log, press):
            folder = log.parent

            def resumed():
                frame = grab(env, folder)
                return frame.any() and np.abs(frame - held).mean() > 0.15

            wayland.wait(
                lambda: (
                    "Fjord window 1920x1080" in log.read_text()
                    and grab(env, folder).mean() > 4
                ),
                "Missing held picture",
            )
            held = grab(env, folder)
            press("space")
            wayland.wait(resumed, "Flight did not resume")
            press("Escape")
            wayland.wait(
                lambda: not grab(env, folder).any(),
                "Fjord still visible after Escape",
                timeout=0.5,
            )

    @unittest.skipUnless(
        os.getenv("FJORD_VULKAN_VALIDATION"),
        "requires the Vulkan validation layer",
    )
    def test_vulkan_validation_from_first_image_through_shutdown(self):
        game, pack = (
            Path(os.environ[key]).resolve() for key in ("FJORD_GAME", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            job = folder / "flight.json"
            log = folder / "runtime.log"
            job.write_text('[{"width":640,"height":360,"frames":30}]')
            with wayland.desktop(folder, folder) as env, log.open("wb") as out:
                subprocess.run(
                    [
                        *unreal.capture(game, pack, job),
                        "-vulkandebug",
                        "-vulkandebugsync",
                    ],
                    env=unreal.environment(env),
                    timeout=90,
                    stdout=out,
                    stderr=out,
                    check=True,
                )
            text = log.read_text()
            self.assertTrue("Khronos Validation Layer" in text)
            self.assertFalse(
                "VUID-vkDestroyDevice-device-05137" in text,
                "Vulkan device closed with live objects",
            )
            unreal.verify(text, sha(pack), [30])
            self.assertFalse("SYNC-HAZARD" in text, "Vulkan synchronization hazard")
            self.assertFalse(
                "StorageImage-FormatMismatch" in text, "Vulkan storage format mismatch"
            )

    def test_exposure_combines_linear_light_across_engine_frame_boundaries(self):
        game, pack = (
            Path(os.environ[key]).resolve() for key in ("FJORD_GAME", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            job = folder / "flight.json"
            log = folder / "runtime.log"
            raw = folder / "wing.rgba"
            final = folder / "wing.png"
            shot = {
                "cue": "encounter",
                "moment": 691,
                "at": 34.15,
                "fps": 60,
                "width": 640,
                "height": 360,
            }
            take = dict(
                shot, frames=10, exposures=5, shutter=168, raw=str(raw), png=str(final)
            )
            requests = [take]
            markers = {}
            for frame in (0, 4, 5, 9):
                paths = []
                for i in range(5):
                    at = shot["at"] + frame / 60 + (i - 2) * 168 / (360 * 5 * 60)
                    path = folder / f"{frame}-{i}.png"
                    requests.append(dict(shot, at=at, png=str(path)))
                    paths.append(path)
                markers[frame] = paths
            job.write_text(json.dumps(requests))
            with wayland.desktop(folder, folder) as env, log.open("wb") as out:
                subprocess.run(
                    unreal.capture(game, pack, job),
                    env=unreal.environment(env),
                    timeout=60,
                    stdout=out,
                    stderr=out,
                    check=True,
                )
            unreal.verify(log.read_text(), sha(pack), [10] + [1] * 20)
            frames = np.fromfile(raw, dtype="u1").reshape(10, 360, 640, 4)
            with Image.open(final) as still:
                np.testing.assert_array_equal(
                    frames[-1, :, :, :3], still.convert("RGB")
                )
            for index, paths in markers.items():
                pictures = []
                for path in paths:
                    with Image.open(path) as still:
                        pictures.append(np.asarray(still.convert("RGB")))
                x = np.stack(pictures) / 255.0
                light = np.where(
                    x > 0.04045, ((x + 0.055) / 1.055) ** 2.4, x / 12.92
                ).mean(axis=0)
                image = 255 * np.where(
                    light > 0.0031308, 1.055 * light ** (1 / 2.4) - 0.055, 12.92 * light
                )
                actual = frames[index, :, :, :3]
                self.assertGreater(np.max(np.abs(image - pictures[2])), 2)
                self.assertLessEqual(np.max(np.abs(actual - np.rint(image))), 1)

    def test_recording_yields_engine_frames_without_losing_world_time(self):
        game, pack = (
            Path(os.environ[key]).resolve() for key in ("FJORD_GAME", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            job = folder / "flight.json"
            log = folder / "runtime.log"
            table = folder / "flight.csv"
            final = folder / "last.png"
            still = folder / "direct.png"
            base = {
                "width": 640,
                "height": 360,
                "moment": 691,
                "cue": "encounter",
                "fps": 60,
            }
            job.write_text(
                json.dumps(
                    [
                        dict(base, at=649, png=str(still)),
                        dict(
                            base,
                            at=647,
                            warmup=7,
                            frames=121,
                            csv=str(table),
                            png=str(final),
                        ),
                    ]
                )
            )
            with wayland.desktop(folder, folder) as env, log.open("wb") as out:
                subprocess.run(
                    unreal.capture(game, pack, job),
                    env=unreal.environment(env),
                    timeout=60,
                    stdout=out,
                    stderr=out,
                    check=True,
                )
            text = log.read_text()
            unreal.verify(text, sha(pack), [1, 121])
            with table.open() as output:
                rows = list(csv.DictReader(output))
            self.assertEqual(len(rows), 121)
            for index, row in enumerate(rows):
                self.assertEqual(int(row["frame"]), index)
                self.assertAlmostEqual(float(row["world_s"]), 1338 + index / 60)
            self.assertEqual(sha(final), sha(still))
            frames = re.findall(r"\[\s*(\d+)\]LogTemp: Display: Fjord complete ", text)
            self.assertEqual(len(frames), 2)
            self.assertGreaterEqual(int(frames[1]) - int(frames[0]), 6)

    def test_a_held_sky_is_identical_in_separate_recordings(self):
        game, pack = (
            Path(os.environ[key]).resolve() for key in ("FJORD_GAME", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            job = folder / "flight.json"
            log = folder / "runtime.log"
            shot = next(f for f in FILMS if f.cue == "landing").shot(False)
            shot.update(at=21.7 + 23 / 60, frames=1, width=960, height=540)
            pictures = [folder / f"{i}.png" for i in range(16)]
            job.write_text(json.dumps([dict(shot, png=str(p)) for p in pictures]))
            with wayland.desktop(folder, folder) as env, log.open("wb") as out:
                subprocess.run(
                    unreal.capture(game, pack, job),
                    env=unreal.environment(env),
                    timeout=60,
                    stdout=out,
                    stderr=out,
                    check=True,
                )
            unreal.verify(log.read_text(), sha(pack), [1] * len(pictures))
            self.assertEqual(len({sha(p) for p in pictures}), 1)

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
                at=21.7, frames=51, width=960, height=540, raw=str(raw), png=str(png)
            )
            checks = {}
            for i in (23, 24, 47, 48):
                marker = dict(shot, at=shot["at"] + i / 60, frames=1)
                del marker["raw"]
                marker["png"] = str(folder / f"frame-{i}.png")
                checks[i] = marker
            job.write_text(json.dumps([shot, *checks.values()]))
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
            unreal.verify(log.read_text(), sha(pack), [51, 1, 1, 1, 1])
            images = np.fromfile(folder / "copy", np.uint8).reshape((51, 540, 960, 4))
            self.assertTrue(all(np.any(a != b) for a, b in itertools.pairwise(images)))
            for frame, request in {**checks, -1: shot}.items():
                with Image.open(request["png"]) as target:
                    np.testing.assert_array_equal(
                        images[frame, :, :, :3], np.asarray(target.convert("RGB"))
                    )
