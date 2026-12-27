"""Every illustrated opening must work offline with the regular Studio controls."""

import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openings import SCENES
from render_openings import render
from scene import Scene


class OpeningTest(unittest.TestCase):
    def test_every_picture_has_a_matching_digest(self):
        pictures = Path(__file__).resolve().with_name("scenes")
        actual = "".join(
            f"{hashlib.sha256(o.picture.read_bytes()).hexdigest()}  {o.picture.name}\n"
            for o in SCENES
        )
        self.assertEqual((pictures / "SHA256SUMS").read_text(), actual)
        self.assertEqual(set(pictures.glob("*.jpg")), {o.picture for o in SCENES})
        title = hashlib.sha256((pictures.parent / "fjord.jpg").read_bytes()).hexdigest()
        self.assertIn(title, (pictures / "README.md").read_text())

    def test_rerender_never_overwrites_a_previous_review(self):
        with TemporaryDirectory() as tmp, self.assertRaises(FileExistsError):
            render(None, None, Path(tmp))

    def test_all_openings_support_playback_and_clean_capture(self):
        self.assertEqual(len(SCENES), len({o.picture for o in SCENES}))
        self.assertEqual(len(SCENES), len({o.title for o in SCENES}))
        for opening in SCENES:
            scene = opening.scene
            with self.subTest(scene=opening.title):
                self.assertTrue(opening.picture.is_file())
                self.assertIsInstance(scene, Scene)
                self.assertIsNone(scene.sky_input())
                for args in (
                    scene.watch("state"),
                    scene.opening(),
                    scene.still("still.png", opening.second),
                    scene.clip("clip.mp4", opening.second, 1),
                ):
                    self.assertIn("--moment", args)
                    self.assertNotIn("--audio", args)
                    self.assertNotIn("--state", args)
                    self.assertNotIn("local", args)
                    self.assertEqual("--locked" in args, scene.fixed)
                    self.assertEqual("--natural" in args, scene.spectacles == "None")
                    self.assertEqual("--framing" in args, scene.framing is not None)
