"""Every illustrated opening must work offline with the regular Studio controls."""

import hashlib
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from openings import ARTWORK, FIGURES, GALLERY, LIGHT_SAMPLES, SEASONAL, SOFTER, WEATHER
from render_openings import render
from scene import ILLUSTRATIONS, SEASONS, SPECTACLES, Scene


class OpeningTest(unittest.TestCase):
    def test_every_season_has_a_distinct_opening_at_the_fictional_inlet(self):
        self.assertEqual(len(GALLERY), len({item.scene for item in GALLERY}))
        self.assertEqual({item.scene.season for item in SEASONAL}, set(SEASONS) - {"Original"})
        for item in SEASONAL:
            scene = item.scene
            self.assertEqual(scene.light, "Calendar")
            self.assertIsNone(scene.location)
            self.assertEqual(scene.spectacles, "None")
            args = scene.opening()
            self.assertEqual(args[args.index("--season") + 1], SEASONS[scene.season])

    def test_three_returns_hold_the_same_light_and_never_serialize_a_visit(self):
        first = WEATHER[0].scene
        self.assertEqual(first.light, "Last light")
        for minute, opening in zip((0, 150, 240), WEATHER[:3], strict=True):
            self.assertEqual(opening.scene, replace(first, weather_minute=minute))
        for item in WEATHER:
            self.assertEqual(item.scene.weather, "Cycle")
            self.assertEqual(item.scene.spectacles, "None")
            self.assertNotIn("--state", item.scene.watch("private"))

    def test_slow_clips_keep_the_illustrated_moment_in_the_picture(self):
        for speed in range(25, 101):
            for item in ARTWORK:
                scene = replace(item.scene, speed=speed)
                start, seconds = scene.clip_timing(item.second)
                self.assertEqual(seconds, 12)
                self.assertGreaterEqual(start, 0)
                self.assertAlmostEqual(start, max(0, item.second - 6 * scene.rate), delta=0.051)
                if item in FIGURES:
                    start, seconds = scene.clip_timing()
                    self.assertIn(seconds, (24, 30))
                    reveal = (item.second - start) / scene.rate
                    self.assertGreaterEqual(reveal, 6)
                    self.assertLessEqual(reveal, seconds - 6)

    def test_every_directed_spectacle_has_the_matching_picture_and_capture_time(self):
        self.assertEqual([item.name for item in FIGURES], list(ILLUSTRATIONS))
        self.assertEqual([item.title for item in FIGURES], list(SPECTACLES)[2:])
        for item in FIGURES:
            self.assertEqual(item.name, SPECTACLES[item.scene.spectacles])
            self.assertEqual(item.second, item.scene.still_time())

    def test_the_two_lighting_examples_keep_all_other_control_settings_and_time(self):
        self.assertEqual([item.name for item in LIGHT_SAMPLES], ["low-sun", "eclipse", "passage"])
        self.assertEqual(set(SOFTER), {"eclipse", "passage"})
        for original in LIGHT_SAMPLES[1:]:
            soft = SOFTER[original.name]
            self.assertEqual(soft.scene, replace(original.scene, soft_light=True))
            self.assertEqual(original.second, soft.second)
            self.assertNotEqual(original.picture.read_bytes(), soft.picture.read_bytes())
            self.assertIn(soft, ARTWORK)
            self.assertNotIn(soft, FIGURES)

    def test_every_picture_has_a_matching_digest(self):
        pictures = Path(__file__).resolve().with_name("scenes")
        actual = "".join(
            f"{hashlib.sha256(o.picture.read_bytes()).hexdigest()}  {o.picture.name}\n"
            for o in ARTWORK
        )
        self.assertEqual((pictures / "SHA256SUMS").read_text(), actual)
        self.assertEqual(set(pictures.glob("*.jpg")), {o.picture for o in ARTWORK})
        title = hashlib.sha256((pictures.parent / "fjord.jpg").read_bytes()).hexdigest()
        self.assertIn(title, (pictures / "README.md").read_text())

    def test_rerender_never_overwrites_a_previous_review(self):
        with TemporaryDirectory() as tmp, self.assertRaises(FileExistsError):
            render(None, None, Path(tmp))

    def test_all_openings_support_playback_and_clean_capture(self):
        self.assertEqual(len(ARTWORK), len({o.picture for o in ARTWORK}))
        self.assertEqual(len(ARTWORK), len({o.title for o in ARTWORK}))
        for opening in ARTWORK:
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
                    self.assertEqual("--soft-light" in args, scene.soft_light)
                    self.assertEqual("--natural" in args, scene.spectacles == "None")
                    self.assertEqual("--framing" in args, scene.framing is not None)
