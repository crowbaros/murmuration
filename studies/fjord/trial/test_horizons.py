import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

from builds import sha
from screening import horizons, theatre
from screening.visits import RATE, VISITS


class Horizons(unittest.TestCase):
    def test_every_view_is_a_mark_in_the_same_uncued_visit(self):
        shots = list(horizons.shots())
        self.assertEqual(len(shots), 100)
        self.assertEqual(len({key for key, _, _ in shots}), 100)
        self.assertEqual(sum(bool(boxes) for _, _, boxes in shots), 50)
        for key, shot, boxes in shots:
            moment, layout, *fixed = key.split("-")
            mark = horizons.moments()[moment]
            (visit,) = (v for v in VISITS if v.name == mark["movie"])
            request = visit.shot(bool(fixed))
            self.assertEqual(shot["cue"], "")
            for field in ["locked", "seed", "moment"]:
                self.assertEqual(shot[field], request[field])
            self.assertEqual(mark["at"], shot["moment"] + shot["at"])
            self.assertIn((mark["title"], round(shot["at"] * RATE)), visit.marks)
            self.assertEqual(len(boxes), len(horizons.layouts()[layout]["names"]))
            self.assertTrue(
                all(
                    x + w <= shot["width"] and y + h <= shot["height"]
                    for x, y, w, h in boxes
                )
            )

    def test_cyan_selection_uses_signed_differences(self):
        image = np.array(
            [[[0, 17, 80], [43, 26, 0], [42, 41, 0], [100, 58, 0]]], np.uint8
        )
        self.assertEqual(horizons.cyan(image), {"blue": 1, "centre": [1.0, 0.0]})
        with self.assertRaises(ValueError):
            horizons.cyan(image[:, 2:])

    def test_panels_match_an_independent_render_before_reuse(self):
        shot = {
            "moment": 387108,
            "at": 40.25,
            "seed": 9801,
            "width": 40,
            "height": 12,
            "locked": True,
        }
        boxes = [[0, 0, 20, 12], [20, 0, 20, 12]]
        calls = []

        def render(command, **kwargs):
            calls.append(command)
            image = np.zeros((12, 40, 3), np.uint8)
            image[3, 18:23] = (130, 110, 10)
            self.assertTrue(cv.imwrite(str(command[-1]), image))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            player, pack = root / "player", root / "pack"
            player.write_bytes(b"test")
            pack.write_bytes(b"sample")
            jobs = [("feather-dual-shore", shot, boxes)]
            with (
                patch.object(horizons, "shots", return_value=jobs),
                patch("screening.horizons.subprocess.run", side_effect=render),
            ):
                builds = horizons.pictures(root, player, pack)
                self.assertEqual(horizons.pictures(root, player, pack), builds)
                self.assertEqual(len(calls), 2)
                self.assertNotIn("--panels", calls[0])
                self.assertIn("20x12+0+0,20x12+20+0", calls[1])
                for cmd in calls:
                    self.assertIn("--locked", cmd)
                    self.assertNotIn("--cue", cmd)
                    self.assertEqual(cmd[cmd.index("--moment") + 1], "387108")
                    self.assertEqual(cmd[cmd.index("--at") + 1], "40.25")
                folder = root / "displays/world"
                data = json.loads((folder / "frames.json").read_text())
                saved = data["frames"][jobs[0][0]]
                self.assertEqual(saved["seams"]["edge_px"], 12 * 16)
                self.assertEqual(saved["centre"], [20.0, 3.0])
                self.assertEqual(saved["whole"], saved["sha256"])
                self.assertFalse((folder / "continuous.png").exists())
                pack.write_bytes(b"other")
                with self.assertRaises(ValueError):
                    horizons.pictures(root, player, pack)
                pack.write_bytes(b"sample")
                (folder / "feather-dual-shore.png").write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    horizons.pictures(root, player, pack)

    def test_mismatched_film_pack_clock_and_shutter_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "stills"
            folder.mkdir()
            (folder / "frames.json").write_text(json.dumps({"pack": "wrong"}))
            with self.assertRaisesRegex(ValueError, "same scene pack"):
                theatre.programme(root, "wanted", horizons.moments())
            visit = VISITS[0]
            key, _, frame = next(visit.pictures(False))
            path = folder / (key + ".png")
            path.write_bytes(b"sample")
            for changed in [dict(frame, shutter=180), dict(frame, at=0.05), frame]:
                sha256 = sha(path) if changed != frame else "changed"
                record = {"shots": {key: changed}, "sha256": {key: sha256}}
                with self.assertRaisesRegex(ValueError, "Still or exposure"):
                    theatre.stills(folder, record, visit, False)

    def test_capture_commands_need_a_matching_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launcher = root / "Capture"
            launcher.touch(mode=0o755)
            pack = root / "Fjord.pack"
            pack.write_bytes(b"right")
            folder = root / "displays/world"
            folder.mkdir(parents=True)
            (folder / "frames.json").write_text(json.dumps({"pack": sha(pack)}))
            horizons.gallery(root, False)
            self.assertIn('"capture": true', (root / "Horizons.html").read_text())
            pack.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "scene pack"):
                horizons.gallery(root, False)

    def test_measured_panels_use_the_matching_local_player_or_an_explicit_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            horizons.gallery(root, False)
            path = root / "Sightlines.html"
            self.assertIn(
                'href="Sightlines.html"', (root / "Horizons.html").read_text()
            )
            text = path.read_text()
            self.assertIn('"fly": false', text)
            for token in ("__VIEWS__", "__OPTIONS__", "__LINKS__"):
                self.assertNotIn(token, text)
            (root / "Fly").touch(mode=0o755)
            pack = root / "Fjord.pack"
            pack.write_bytes(b"right")
            folder = root / "displays/world"
            folder.mkdir(parents=True)
            (folder / "frames.json").write_text(json.dumps({"pack": sha(pack)}))
            horizons.gallery(root, False)
            self.assertIn('"fly": true', path.read_text())
            pack.write_bytes(b"another fjord")
            with self.assertRaisesRegex(ValueError, "scene pack"):
                horizons.gallery(root, False)

    def test_standalone_gallery_does_not_require_any_films_or_players(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            horizons.gallery(root, False)
            html = (root / "Horizons.html").read_text()
            self.assertNotIn("__VIEWS__", html)
            self.assertNotIn("__OPTIONS__", html)
            self.assertNotIn("__LINKS__", html)
            self.assertNotIn('href="CREDITS.txt"', html)
            self.assertIn('"live": false', html)
            self.assertIn('"films": false', html)
            (root / "The Fjord.html").touch()
            (root / "CREDITS.txt").touch()
            horizons.gallery(root, True)
            html = (root / "Horizons.html").read_text()
            self.assertIn('"live": true', html)
            self.assertIn('"films": true', html)
            self.assertIn('href="CREDITS.txt"', html)
