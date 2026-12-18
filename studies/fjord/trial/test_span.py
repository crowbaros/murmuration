import json
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from builds import sha
from screening import span, witness


class MixedDisplays(unittest.TestCase):
    def test_two_players_and_two_views_follow_the_same_world_clock(self):
        cameras = Counter()
        for build, scene, view in span.takes():
            cameras[build, scene.key, view.key] += 1
            self.assertEqual(view.name, f"{build}-{scene.key}-{view.key}")
            self.assertEqual(view.fixed, view.key == "shore")
            shot = scene.shot(view)
            self.assertFalse(shot["cue"])
            self.assertEqual(shot["moment"], 0)
            self.assertEqual(shot["fps"], 60)
            self.assertEqual((shot["width"], shot["height"]), (2784, 1536))
            self.assertEqual(shot["portrait_area"], [0, 0, 1920, 1080])
            self.assertNotIn("panels", shot)
            centre = scene.frames // 2
            self.assertEqual(view.marks, ((centre, scene.title),))
            moment = 8174 if scene.key == "great" else 67351
            turn = witness.instant(shot, centre)
            self.assertAlmostEqual(turn["at"], 267 + moment / 60)
            self.assertEqual(turn["shutter"], 126)
            self.assertEqual(turn["exposures"], 128 if scene.key == "still" else 8)
            for edge in [centre, *range(scene.section, scene.frames, scene.section)]:
                self.assertTrue({edge - 1, edge} <= scene.samples)
        for build in ("original", "span"):
            for scene in ("great", "still"):
                for camera in ("flight", "shore"):
                    self.assertEqual(cameras[build, scene, camera], 1)
        self.assertEqual(sum(cameras.values()), 8)

    def test_each_shutter_change_is_bracketed_by_fresh_pictures(self):
        for _, scene, view in span.takes():
            shot = scene.shot(view)
            if scene.key != "still":
                self.assertNotIn("sampling", shot)
                continue
            for n, before, after in (
                (90, 8, 64),
                (150, 64, 128),
                (270, 128, 64),
                (330, 64, 8),
            ):
                self.assertTrue({n - 1, n} <= scene.samples)
                self.assertEqual(witness.instant(shot, n - 1)["exposures"], before)
                self.assertEqual(witness.instant(shot, n)["exposures"], after)

    def test_rejects_reused_or_mixed_players_and_wrong_local_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            films = root / "films"
            films.mkdir()
            player = root / "fjord"
            player.write_bytes(b"full span")
            current = sha(player)
            player.write_bytes(b"windward")
            earlier = sha(player)
            for build, _, view in span.takes():
                path = films / (view.name + ".json")
                path.write_text(json.dumps({"executable": earlier}))
            with self.assertRaisesRegex(ValueError, "distinct"):
                span.players(root)
            path.write_text(json.dumps({"executable": current}))
            with self.assertRaisesRegex(ValueError, "Mixed"):
                span.players(root)
            for path in films.glob("span-*.json"):
                path.write_text(json.dumps({"executable": current}))
            with self.assertRaisesRegex(ValueError, "local player"):
                span.players(root)
            player.write_bytes(b"full span")
            self.assertEqual(span.players(root), {"original": earlier, "span": current})
            (root / "Fjord.pack").write_bytes(b"another pack")
            with self.assertRaisesRegex(ValueError, "different pack"):
                span.gallery(root, "0" * 64)
