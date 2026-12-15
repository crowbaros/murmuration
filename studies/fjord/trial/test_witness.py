import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image

from builds import sha
from screening import capture, witness


class Witness(unittest.TestCase):
    def test_all_lenses_share_the_clock_and_have_independent_marks(self):
        names = set()
        positions = set()
        frames = 0
        samples = 0
        for scene in witness.SCENES:
            for view in scene.cameras:
                plan = scene.shot(view)
                self.assertEqual(plan["locked"], view.fixed)
                self.assertEqual(view.cue, plan["cue"])
                self.assertEqual(
                    view.name, witness.Take(scene, view).stem("native", view.fixed)
                )
                self.assertEqual(len(view.marks), 5)
                self.assertIn(0, dict(view.marks))
                self.assertTrue(set(dict(view.marks)) <= scene.samples)
                self.assertTrue(all(0 <= n < plan["frames"] for n in scene.samples))
                names.add(view.name)
                frames += plan["frames"]
                samples += len(scene.samples)
                for n, _ in view.marks:
                    positions.add((view.name, n))
                self.assertAlmostEqual(
                    plan["frames"] / plan["fps"],
                    {"sky": 144, "gold": 48, "stroke": 2.5}[scene.key],
                )
        self.assertEqual(
            (len(names), len(positions), frames, samples), (7, 35, 25740, 245)
        )

    def test_returns_move_on_the_clock_while_shore_keeps_its_ledge(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        checks = 0
        for scene, start in zip(witness.RETURNS, (267, 25409), strict=True):
            moving, shore = scene.cameras
            self.assertEqual(moving.marks, shore.marks)
            self.assertEqual(len(moving.marks), 5)
            self.assertEqual((moving.key, shore.key), ("flight", "shore"))
            for view in (moving, shore):
                plan = scene.shot(view)
                self.assertEqual((plan["at"], plan["moment"]), (start, 0))
                self.assertEqual((plan["frames"], plan["fps"]), (3000, 60))
                self.assertEqual((plan["exposures"], plan["shutter"]), (8, 126))
                self.assertTrue(set(dict(view.marks)) <= scene.samples)
                shot = witness.instant(plan, 2999)
                cmd = capture.native_command(args, shot, picture=Path("wave.png"))
                self.assertEqual("--cue" in cmd, view is shore)
                self.assertEqual("--locked" in cmd, view is shore)
                if view is shore:
                    self.assertEqual(cmd[cmd.index("--cue") + 1], "lookout")
                self.assertAlmostEqual(
                    float(cmd[cmd.index("--at") + 1]), start + 2999 / 60
                )
                checks += len(scene.samples)
        self.assertEqual(checks, 312)

    def test_the_return_page_keeps_the_original_gallery(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(temp)
            witness.gallery(root, "pack")
            prior = (root / "The Witness.html").read_bytes()
            witness.gallery(root, "pack", returns=True)
            self.assertEqual((root / "The Witness.html").read_bytes(), prior)
            page = (root / "The Return.html").read_text()
            self.assertIn("Under the Moon", page)
            self.assertNotIn("Last Gold", page)
            self.assertNotIn("__VIEWS__", page)

    def test_a_still_uses_world_time_including_the_last_exposure(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        for scene in witness.SCENES:
            for camera in scene.cameras:
                plan = scene.shot(camera)
                for n in [0, plan["frames"] - 1]:
                    shot = witness.instant(plan, n)
                    cmd = capture.native_command(args, shot, picture=Path("draw.png"))
                    self.assertEqual(cmd[1], "still")
                    self.assertNotIn("--frames", cmd)
                    self.assertAlmostEqual(
                        float(cmd[cmd.index("--at") + 1]), plan["at"] + n / plan["fps"]
                    )
                    self.assertEqual(cmd[cmd.index("--output") + 1], Path("draw.png"))
                    self.assertEqual("--locked" in cmd, camera.fixed)
                    if scene.rate == 360:
                        self.assertEqual(cmd[cmd.index("--fps") + 1], "360")
                        self.assertEqual(cmd[cmd.index("--shutter") + 1], "126")
                        self.assertEqual(
                            cmd[cmd.index("--exposures") + 1], str(camera.exposures)
                        )
                        self.assertAlmostEqual(shot["at"], 33.75 + n / 360)
                for n in (-1, plan["frames"]):
                    with self.assertRaises(ValueError):
                        witness.instant(plan, n)

    def test_validate_gaps_and_each_split(self):
        for scene in witness.SCENES:
            for n in range(scene.section, scene.frames, scene.section):
                self.assertTrue({n - 1, n} <= scene.samples)
        baseline = np.zeros((8, 12, 3), np.uint8)
        data = [baseline, baseline + 3, baseline + 21, baseline + 22]
        self.assertEqual(witness.motion(iter(data)), [3, 18, 1])
        with self.assertRaisesRegex(ValueError, "Repeated frame 1"):
            witness.motion(iter([baseline, baseline]))

    def test_recheck_a_frame_against_its_movie(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "original.png"
            size = (768, 320)
            Image.new("RGB", (3840, 1600), (23, 48, 80)).save(path)
            decoded = np.broadcast_to(
                np.array([23, 48, 81], dtype=np.uint8), (*reversed(size), 3)
            )
            mae, peak, digest = witness.compare(path, decoded)
            self.assertAlmostEqual(mae, 1 / 3, places=4)
            self.assertEqual((peak, digest), (1, sha(path)))
            with self.assertRaisesRegex(ValueError, "Frame differs"):
                witness.compare(path, decoded + 20)
            Image.new("RGB", size).save(path)
            with self.assertRaisesRegex(ValueError, "size"):
                witness.compare(path, decoded)

    def test_gallery_requires_a_matching_film_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "films").mkdir()
            (root / "checks").mkdir()
            (root / "stills").mkdir()
            (root / "thumbs").mkdir()
            scene = witness.SCENES[0]
            view = scene.cameras[0]
            base = root / "films" / view.name
            movie = base.with_suffix(".mp4")
            movie.write_bytes(b"fjord")
            result = {
                "file": movie.name,
                "sha256": sha(movie),
                "bytes": 5,
                "frames": scene.frames,
                "repeated": [],
                "max_gop_frames": 60,
                "parts": {str(n): [0.1, 4, "unused"] for n in scene.samples},
            }
            receipt = root / "checks" / (view.name + ".json")
            receipt.write_text(json.dumps(result))
            info = {
                "engine": "native",
                "pack": "shore",
                "shot": scene.shot(view),
                "sha256": sha(movie),
                "bytes": 5,
            }
            base.with_suffix(".json").write_text(json.dumps(info))
            with patch("screening.witness.picture", return_value={}) as image:
                data = witness.camera(root, scene, view, "shore")
                self.assertEqual(image.call_count, 5)
                self.assertEqual(data["movie"], "films/sky.mp4")
                with self.assertRaises(ValueError):
                    witness.camera(root, scene, view, "wrong")
                for bad in [
                    dict(result, repeated=[100]),
                    dict(result, sha256="other"),
                    dict(result, parts={}),
                    dict(result, max_gop_frames=150),
                ]:
                    receipt.write_text(json.dumps(bad))
                    with self.assertRaises(ValueError):
                        witness.camera(root, scene, view, "shore")
                receipt.write_text(json.dumps(result))
                movie.write_bytes(b"FIORD")
                with self.assertRaises(ValueError):
                    witness.camera(root, scene, view, "shore")
