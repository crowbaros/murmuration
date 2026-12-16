import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from builds import sha
from screening import profiles as p


class Profiles(unittest.TestCase):
    def turning(self, scale, drift=0):
        start = np.arange(p.SURVEY * 2, dtype=float) - p.SURVEY
        eye = np.column_stack((2100 + start * drift, 480 + 40 * np.sin(start / 100)))
        bill = eye + np.array([150, 20]) * scale
        return p.Turn(eye, bill, 170 * scale)

    def test_both_lenses_agree_at_the_eye_and_end_of_the_bill(self):
        one, many = self.turning(1), self.turning(0.75, 0.9)
        for camera in p.VISIT.cameras:
            for i, motion in enumerate((one, many)):
                frame = p.frame_head(motion, one.length, i)
                self.assertEqual(len(frame["xy"]), 480)
                self.assertEqual(frame["eye"][240], [0.38, 0.41])
                self.assertAlmostEqual(frame["tip_x"], 0.38 + 170 / 640, delta=0.002)
                shot, xy = p.take(camera, i, frame)
                self.assertEqual(shot["at"], 267 + (1275 if i == 0 else 7934) / 60)
                self.assertEqual(shot["locked"], camera.fixed)
                self.assertEqual(shot["cue"], "lookout" if camera.fixed else "")
                self.assertEqual(
                    (shot["frames"], shot["fps"], shot["exposures"]), (480, 60, 8)
                )
                self.assertNotIn("sampling", shot)
                self.assertEqual(
                    shot["portrait_area"], [0, 0, shot["width"] // 2, shot["height"]]
                )
                x, y, width, height = shot["panels"][0]
                np.testing.assert_allclose(xy + [x, y], frame["xy"])
                self.assertTrue(np.all(xy >= 12))
                self.assertTrue(np.all(xy + p.SIZE + 12 <= [width, height]))
                self.assertFalse(any(v % 2 for v in (x, y, width, height)))

    def test_refuses_an_inverted_profile_and_motion_off_the_canvas(self):
        turn = self.turning(1)
        with self.assertRaisesRegex(ValueError, "bill"):
            p.frame_head(p.Turn(turn.bill, turn.eye, turn.length), 100, 1)
        with self.assertRaisesRegex(ValueError, "outside|move"):
            p.frame_head(self.turning(1, 24), 100, 1)
        with self.assertRaisesRegex(ValueError, "length"):
            p.frame_head(self.turning(0), 100, 1)

    def test_crops_keep_fractional_offsets_and_drop_alpha(self):
        pixels = np.indices((746, 1299)).transpose(1, 2, 0)
        frame = np.concatenate([pixels, pixels], axis=2).astype(np.uint8)
        crop = p.crop(frame, [7, 14])
        self.assertEqual(crop.shape, (720, 1280, 3))
        np.testing.assert_array_equal(crop, frame[14:734, 7:1287, :3])
        half = p.crop(frame, [7.5, 14.5])
        self.assertFalse(np.array_equal(crop, half))
        with self.assertRaises(ValueError):
            p.crop(frame, [21, 0])

    def test_grid_places_both_times_in_a_single_frame_per_camera(self):
        grid = np.zeros((1440, 2560, 3), dtype=np.uint8)
        for k in range(4):
            part = p.tile(grid, k)
            self.assertEqual(part.shape, (720, 1280, 3))
            part[:] = k + 1
        np.testing.assert_array_equal(grid[::720, ::1280, 0], [[1, 2], [3, 4]])

    def test_checks_camera_and_player_identity_before_rendering(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "films").mkdir()
            (root / "The Long Return.html").touch()
            pack, player = root / "Fjord.pack", root / "fjord"
            pack.write_bytes(b"test data")
            player.write_bytes(b"test executable")
            for camera in p.VISIT.cameras:
                record = {
                    "engine": "native",
                    "pack": sha(pack),
                    "executable": sha(player),
                    "shot": p.VISIT.shot(camera),
                }
                info = root / "films" / (camera.name + ".json")
                info.write_text(json.dumps(record))
            self.assertEqual(p.sources(root, player, pack), (sha(player), sha(pack)))
            record["shot"]["at"] += 5
            info.write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "long-return-shore"):
                p.sources(root, player, pack)
            player.write_bytes(b"other player")
            with self.assertRaisesRegex(ValueError, "long-return"):
                p.sources(root, player, pack)
