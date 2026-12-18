import argparse
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image, ImageDraw

import check_startup
import engine
import finish
import shoot


class Capture(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_flight_is_optional_and_stays_with_its_screening(self):
        output = self.folder / "review"
        finish.prepare(output)
        player = output / "The Fjord.html"
        with patch.object(finish.gaze, "windows", return_value={}):
            finish.gallery(output)
            self.assertIn("const flight = null", (output / "Lookout.html").read_text())
            source = self.folder / "world.html"
            source.write_text("first world")
            finish.copy_checked(source, player)
            finish.copy_checked(source, player)
            finish.gallery(output)
            page = (output / "Lookout.html").read_text()
            line = next(s for s in page.splitlines() if s.startswith("const flight = "))
            plan = json.loads(line.removeprefix("const flight = "))
            self.assertEqual(set(plan), {"moving", "fixed", "detail"})
            for track, camera in plan.items():
                self.assertEqual(camera, finish.native_take.shot(track))
            source.write_text("second world")
            with self.assertRaises(FileExistsError):
                finish.copy_checked(source, player)
            self.assertEqual(player.read_text(), "first world")

    def test_game_module_can_preload_cascade_before_the_render_thread(self):
        project = json.loads((engine.HERE / engine.PROJECT).read_bytes())
        modules = {v["Name"]: v["LoadingPhase"] for v in project["Modules"]}
        self.assertEqual(modules["Lookout"], "PreLoadingScreen")
        (cascade,) = [p for p in project["Plugins"] if p["Name"] == "Cascade"]
        self.assertTrue(cascade["Enabled"])
        self.assertIn("Editor", cascade["TargetAllowList"])

    def test_graphics_need_the_binary_before_the_normal_plugin_startup(self):
        load = "LogModuleManager: InternalLoadLibrary: "
        startup = [
            load + "'Lookout'",
            load + "'CascadeRuntime'",
            "LogInit: XR: Instanced Stereo Rendering is Disabled",
            load + "'CascadeRuntime'",
            "LogEngine: Initializing Engine...",
            "LogLoad: (Engine Initialization) Total time: 9.50 seconds",
        ]
        check_startup.verify("\n".join(startup))
        for missing in (1, 3, 5):
            with self.assertRaises(ValueError):
                check_startup.verify(
                    "\n".join(startup[:missing] + startup[missing + 1 :])
                )
        startup[1], startup[2] = startup[2], startup[1]
        with self.assertRaises(ValueError):
            check_startup.verify("\n".join(startup))

    def test_profile_stays_out_of_the_desktop(self):
        with patch.dict(
            os.environ,
            DISPLAY="host",
            WAYLAND_DISPLAY="wayland-host",
            DBUS_SESSION_BUS_ADDRESS="local",
        ):
            profile = engine.settings(self.folder)
            self.assertNotIn("DISPLAY", profile)
            self.assertNotIn("WAYLAND_DISPLAY", profile)
            self.assertNotIn("DBUS_SESSION_BUS_ADDRESS", profile)
            for folder in [
                "HOME",
                "TMPDIR",
                "XDG_CACHE_HOME",
                "XDG_DATA_HOME",
                "XDG_CONFIG_HOME",
            ]:
                self.assertTrue(Path(profile[folder]).is_relative_to(self.folder))
            self.assertEqual(os.environ["DISPLAY"], "host")
        self.assertIn("-norenderthread", engine.flags(self.folder, 4))
        with self.assertRaises(ValueError):
            engine.flags(self.folder, 0)

    def test_camera_sizes(self):
        self.assertEqual(shoot.dimensions("3840x1600"), (3840, 1600))
        for invalid in ("3840x2160", "-24x-10", "24", "0x0", "1080x450/"):
            with self.assertRaises(argparse.ArgumentTypeError):
                shoot.dimensions(invalid)

    def test_failed_material_cannot_pass_as_art(self):
        path = self.folder / "game.log"
        for message in [
            "Fatal: failed",
            "ShaderCompiler: Warning: Failed to compile Material M_Bill",
            "Default Material will be used",
            "error: missing shader",
        ]:
            path.write_text(message)
            with self.assertRaises(RuntimeError):
                engine.check_log(path)

    def test_matching_log_and_files(self):
        file = self.folder / "000000.png"
        Image.new("RGB", (24, 10)).save(file)
        lines = [
            "r.ScreenPercentage 100",
            "r.ReflectionMethod 1",
            "r.DynamicGlobalIlluminationMethod 1",
            "complete 1",
        ]
        report = "".join("LogTemp: Display: Lookout " + line + "\n" for line in lines)
        log = self.folder / "game.log"
        log.write_text(report)
        self.assertEqual(shoot.verify(self.folder, (24, 10), 1), lines)
        with self.assertRaises(ValueError):
            shoot.verify(self.folder, (48, 20), 1)
        with self.assertRaises(RuntimeError):
            shoot.verify(self.folder, (24, 10), 2)
        log.write_text(report * 2)
        with self.assertRaises(RuntimeError):
            shoot.verify(self.folder, (24, 10), 1)
        log.write_text(report.replace("r.ScreenPercentage", "other"))
        with self.assertRaises(RuntimeError):
            shoot.verify(self.folder, (24, 10), 1)

    def test_reject_unmatched_lighting_and_incomplete_takes(self):
        lines = [
            "r.DynamicGlobalIlluminationMethod 1",
            "r.Lumen.DiffuseIndirect.Allow 1",
            "r.ReflectionMethod 1",
            "r.Lumen.Reflections.Allow 1",
            "r.Lumen.HardwareRayTracing 0",
            "r.Shadow.Virtual.Enable 1",
            "r.AntiAliasingMethod 2",
            "r.ScreenPercentage 100",
            "r.RayTracing 0",
        ]
        take = {"steps": 2, "warmup": 180, "review": lines}
        self.assertEqual(finish.treatment(take)["r.ScreenPercentage"], 100)
        for replacement in [
            lines[:-1],
            lines + lines[:1],
            ["r.DynamicGlobalIlluminationMethod 0", *lines[1:]],
            [*lines[:7], "r.ScreenPercentage 67", lines[-1]],
        ]:
            with self.assertRaises(ValueError):
                finish.treatment({**take, "review": replacement})

    def test_all_cameras_share_the_same_scene(self):
        unreal = self.folder / "stage"
        cycles = self.folder / "cycles"
        scene = {
            "source": "4" * 64,
            "device": "GPU",
            "gpu_denoising": True,
            "blender": "5.3.0",
            "samples": 96,
        }
        for track in finish.CAMERAS:
            for root in (unreal, cycles):
                (root / track).mkdir(parents=True)
            (cycles / track / "render.json").write_text(
                json.dumps({**scene, "camera": track})
            )
            (unreal / track / "pictures.json").write_text(
                json.dumps({"track": track, "steps": 2, "warmup": 180})
            )
        with patch.object(finish, "treatment", return_value={"render_scale": 100}):
            record = finish.conditions(unreal, cycles)
            self.assertEqual(record["cycles"], scene)
            for option in [{"source": "5" * 64}, {"samples": 12}]:
                (cycles / "fixed" / "render.json").write_text(
                    json.dumps({**scene, **option, "camera": "fixed"})
                )
                with self.assertRaisesRegex(ValueError, "different settings"):
                    finish.conditions(unreal, cycles)

    def test_new_output_only(self):
        (self.folder / "other").touch()
        with self.assertRaises(FileExistsError):
            finish.prepare(self.folder)
        root = self.folder / "cinema"
        finish.prepare(root)
        finish.prepare(root)
        self.assertTrue((root / "films").is_dir())

    def test_cycles_missing_or_stale_frame(self):
        camera = "moving"
        (self.folder / "render.json").write_text(
            json.dumps({"camera": camera, "rate": 60, "width": 3840, "height": 1600})
        )
        with self.assertRaises(ValueError):
            finish.source(self.folder, "cycles", "detail")
        for i in range(2):
            file = self.folder / f"{i:06}.png"
            file.write_bytes(b"reuse")
            file.with_suffix(".sha256").write_text(finish.sha(file))
        with self.assertRaisesRegex(ValueError, "Repeated source"):
            finish.source(self.folder, "cycles", camera)
        file.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "Check frame 1"):
            finish.source(self.folder, "cycles", camera)

    def test_colour_only_still(self):
        image = Image.new("RGBA", (48, 20), (153, 100, 31, 255))
        source = self.folder / "camera.png"
        image.save(source, dpi=(72, 72))
        target = self.folder / "held.png"
        with patch.object(finish, "SIZE", image.size):
            finish.still(source, target)
        with Image.open(target) as result:
            self.assertEqual(result.info, {})
            self.assertEqual(result.mode, "RGB")
            self.assertEqual(result.getpixel((0, 0)), (153, 100, 31))

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required"
    )
    def test_silent_synchronized_movies(self):
        folders = [self.folder / name for name in finish.VIEWS]
        count = 10
        size = (768, 320)
        for side, folder in enumerate(folders):
            folder.mkdir()
            for frame in range(count):
                base = Image.new(
                    "RGB", size, (71 + side * 84, 60 + frame * 9, 129 - frame * 6)
                )
                x = frame * 32 + side * 120
                ImageDraw.Draw(base).rectangle((x, 20, x + 60, 310), fill="#d7d5cb")
                base.save(folder / f"{frame:06}.png")
        files = []
        with patch.object(finish, "DUET", (384, 160)):
            for i, options in enumerate([[folders[0]], [folders[1]], folders]):
                file = self.folder / f"{i}.mp4"
                subprocess.run(
                    finish.command(options, file, "libx264", count),
                    check=True,
                    timeout=45,
                )
                report = finish.describe(file, size if i != 2 else (384, 320), count)
                self.assertEqual(report["frames"], count)
                files.append(file)
        changes = finish.compare(files, count)
        self.assertLess(max(changes["max_mean_error"]), 4)
        with self.assertRaisesRegex(ValueError, "diverge"):
            finish.compare([files[1], files[0], files[2]], count)


if __name__ == "__main__":
    unittest.main()
