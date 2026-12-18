import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

import finish
import native_take


class Flight(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.binary = self.folder / "player"
        self.pack = self.folder / "river"
        self.binary.write_bytes(b"program")
        self.pack.write_bytes(b"data")

    def test_matching_camera(self):
        for name in native_take.CAMERAS:
            cmd, save = native_take.commands(self.binary, self.pack, name, self.folder)
            self.assertEqual("--locked" in cmd, name == "fixed")
            for key, value in {
                "--cue": "profile" if name == "detail" else "lookout",
                "--size": "3840x1600",
                "--fps": "60",
                "--frames": "720",
                "--moment": "387108",
                "--seed": "9801",
            }.items():
                self.assertEqual(cmd[cmd.index(key) + 1], value)
            self.assertEqual(save[save.index("-framerate") + 1], "60")
        with self.assertRaises(ValueError):
            native_take.shot("unknown")

    def test_frames_require_matching_inputs(self):
        def fake(render, save):
            path = save[-1].parent
            for n in range(4):
                Image.new("RGB", (48, 20), (n, 125, 35)).save(path / f"{n:06}.png")

        def take():
            native_take.record(self.folder, self.binary, self.pack, "moving")

        with (
            patch.object(native_take, "capture", side_effect=fake) as writer,
            patch.object(native_take, "SIZE", (48, 20)),
            patch.object(native_take, "STEPS", 4),
            patch.object(finish, "STEPS", 4),
        ):
            take()
            take()
            self.assertEqual(writer.call_count, 1)
            directory = self.folder / "moving"
            meta = json.loads((directory / "native.json").read_text())
            hashes = finish.source(directory, "native", "moving")
            self.assertEqual(meta["sequence"], native_take.fingerprint(hashes))
            self.assertEqual(
                native_take.settings(meta, "moving")["binary"],
                native_take.sha(self.binary),
            )
            for field, value in [
                ("seed", 10),
                ("locked", True),
                ("rate", 24),
                ("cue", "profile"),
                ("pack", "123"),
            ]:
                with self.subTest(field=field), self.assertRaises(ValueError):
                    native_take.settings({**meta, field: value}, "moving")
            with self.assertRaises(ValueError):
                finish.source(directory, "native", "fixed")
            self.pack.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                take()
            self.pack.write_bytes(b"data")
            Image.new("RGB", (48, 20), (11, 11, 11)).save(directory / "000000.png")
            with self.assertRaisesRegex(ValueError, "Unmatched native pictures"):
                finish.source(directory, "native", "moving")
            with self.assertRaises(ValueError):
                take()
            shutil.copyfile(directory / "000003.png", directory / "000000.png")
            with self.assertRaisesRegex(ValueError, "repeated"):
                take()
            (directory / "000000.png").unlink()
            with self.assertRaisesRegex(ValueError, "number"):
                take()

    def test_reject_mixed_binaries_and_packs(self):
        engine = self.folder / "stage"
        cycles = self.folder / "cycles"
        native = self.folder / "native"
        for track in native_take.CAMERAS:
            for root in [engine, cycles, native]:
                (root / track).mkdir(parents=True)
            (engine / track / "pictures.json").write_text(
                json.dumps({"warmup": 180, "steps": 2})
            )
            (cycles / track / "render.json").write_text(
                json.dumps(
                    {
                        "source": "4" * 64,
                        "device": "GPU",
                        "blender": "5.3.0",
                        "gpu_denoising": True,
                        "samples": 96,
                    }
                )
            )
            (native / track / "native.json").write_text(
                json.dumps(
                    {
                        **native_take.shot(track),
                        "binary": "a" * 64,
                        "pack": "b" * 64,
                        "sequence": "1" * 64,
                    }
                )
            )
        with patch.object(finish, "treatment", return_value={}):
            self.assertEqual(
                finish.conditions(engine, cycles, native)["native"]["moment"], 387108
            )
            meta = native / "fixed" / "native.json"
            good = json.loads(meta.read_text())
            for field in ["binary", "pack"]:
                meta.write_text(json.dumps({**good, field: "c" * 64}))
                with self.assertRaisesRegex(ValueError, "different settings"):
                    finish.conditions(engine, cycles, native)

    def test_incomplete_recording_never_finishes(self):
        with patch.object(native_take, "capture"), self.assertRaises(ValueError):
            native_take.record(self.folder, self.binary, self.pack, "fixed")
        self.assertFalse((self.folder / "fixed").exists())

    def test_both_processes_must_finish(self):
        for left, right in [(0, 3), (2, 0)]:
            with (
                self.subTest(left=left, right=right),
                self.assertRaises(subprocess.CalledProcessError),
            ):
                native_take.capture(
                    [sys.executable, "-c", f"exit({left})"],
                    [sys.executable, "-c", f"exit({right})"],
                )

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
    def test_top_first_unmodified_pixels(self):
        with (
            patch.object(native_take, "SIZE", (48, 20)),
            patch.object(native_take, "STEPS", 4),
        ):
            _, save = native_take.commands(
                self.binary, self.pack, "detail", self.folder
            )
            cmd = [
                sys.executable,
                "-c",
                "import sys; sys.stdout.buffer.write(b''.join(bytes((11,73,y,i))*48 for i in range(4) for y in range(20)))",
            ]
            with self.assertRaisesRegex(ValueError, "repeated"):
                native_take.capture(cmd, save)
                native_take.pictures(self.folder)
            with Image.open(self.folder / "000000.png") as im:
                self.assertEqual(im.getpixel((0, 0)), (11, 73, 0))
                self.assertEqual(im.getpixel((47, 19)), (11, 73, 19))


if __name__ == "__main__":
    unittest.main()
