import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from builds import sha
from screening import iris, iris_gallery


class IrisGallery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in ("checks", "stills", "films"):
            (self.root / name).mkdir()
        self.video = {"width": 120, "height": 50}
        self.enterContext(patch.object(iris.capture, "verify", return_value=self.video))
        self.enterContext(
            patch.object(
                iris.audit,
                "describe",
                side_effect=lambda movie, n: {"sha256": sha(movie), "frames": n},
            )
        )
        eyes = np.tile([[0.401, 0.368], [0.525, 0.372]], (len(iris.SURVEY), 1, 1))
        for angle in iris.ANGLES:
            movie = self.root / "films" / (angle + ".mp4")
            movie.write_bytes(angle.encode())
            checks = {str(n): {"mean": 1.2, "nearest": 1.6} for n in iris.SAMPLES}
            for n in iris.MARKS:
                image = self.root / "stills" / f"{angle}-{n}.png"
                Image.new("RGB", (120, 50), (n % 256, 0, 0)).save(image)
                checks[str(n)]["sha256"] = sha(image)
            self.report(angle).write_text(
                json.dumps(
                    {
                        "angle": angle,
                        "format": self.video,
                        "speed": 1 / 3,
                        "start": 386539.55,
                        "samples": 16,
                        "codec": "libx264",
                        "shutter": 144,
                        "frames": 1800,
                        "sha256": sha(movie),
                        "smallest": 0.005,
                        "largest": 2.0,
                        "max_gop_frames": 60,
                        "checks": checks,
                        "source": sha(Path(iris.__file__)),
                        "assets": {"scouts.bin": "shared"},
                        "inputs": {"birds.vert": "shared"},
                        "eyes": eyes.tolist(),
                        "survey": iris.SURVEY.tolist(),
                    }
                )
            )

    def report(self, angle):
        return self.root / "checks" / (angle + ".json")

    def test_three_angles_share_the_same_seconds_and_marks(self):
        (self.root / "The Fjord.html").touch()
        iris_gallery.gallery(self.root)
        page = (self.root / "Inside the gaze.html").read_text()
        shot = json.JSONDecoder().raw_decode(page.split("const content = ")[1])[0][
            "turn"
        ]
        options = json.JSONDecoder().raw_decode(page.split("const options = ")[1])[0]
        self.assertEqual(shot["start"] + 720 / shot["rate"], 386543.55)
        self.assertEqual(options["renderer"], "OpenGL · EGL")
        self.assertTrue(options["live"])
        self.assertEqual(
            [camera["key"] for camera in shot["cameras"]], list(iris.ANGLES)
        )
        self.assertEqual(
            [camera["locked"] for camera in shot["cameras"]], [False, False, True]
        )
        for camera in shot["cameras"]:
            self.assertEqual([s["n"] for s in camera["stills"]], list(iris.MARKS))
            for still in camera["stills"]:
                self.assertTrue((self.root / still["thumb"]).is_file())

    def test_three_matching_recordings_must_also_match_the_selected_scene(self):
        scene = self.root / "scene"
        shader = scene / "source/river/birds.vert"
        mesh = scene / "drafts/river/scouts.bin"
        for path in (shader, mesh):
            path.parent.mkdir(parents=True)
            path.write_bytes(b"original")
        for key in iris.ANGLES:
            report = self.report(key)
            note = json.loads(report.read_text())
            note["inputs"] = {shader.name: sha(shader)}
            note["assets"] = {mesh.name: sha(mesh)}
            report.write_text(json.dumps(note))
        iris_gallery.gallery(self.root, scene)
        for path in (shader, mesh):
            with self.subTest(name=path.name):
                path.write_bytes(b"different")
                with self.assertRaisesRegex(ValueError, path.name):
                    iris_gallery.gallery(self.root, scene)
                path.write_bytes(b"original")
        shader.unlink()
        with self.assertRaisesRegex(ValueError, shader.name):
            iris_gallery.gallery(self.root, scene)

    def test_a_different_movie_or_still_cannot_borrow_another_receipt(self):
        movie = self.root / "films/shore.mp4"
        video = movie.read_bytes()
        movie.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "recording"):
            iris_gallery.gallery(self.root)
        movie.write_bytes(video)
        (self.root / "stills/glint-720.png").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "Still differs"):
            iris_gallery.gallery(self.root)

    def test_assembly_needs_all_checks_and_the_same_flight(self):
        path = self.report("glint")
        text = path.read_text()
        for key, bad in (
            ("assets", {}),
            ("inputs", {}),
            ("frames", 1799),
            ("start", 386543.55),
            ("checks", {}),
            ("samples", 8),
            ("speed", 1),
            ("smallest", 0),
        ):
            with self.subTest(key=key):
                path.write_text(json.dumps({**json.loads(text), key: bad}))
                with self.assertRaises(ValueError):
                    iris_gallery.gallery(self.root)
        for field in ("nearest", "mean"):
            data = json.loads(text)
            data["checks"]["966"][field] = 1 if field == "nearest" else 3
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                iris_gallery.gallery(self.root)
        data = json.loads(text)
        data["eyes"][84][0][1] += 0.01
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "eyes"):
            iris_gallery.gallery(self.root)
