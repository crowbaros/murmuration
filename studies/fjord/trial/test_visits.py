import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from builds import sha
from screening.visits import VISITS, pictures


class Visits(unittest.TestCase):
    def test_two_undirected_visits_share_a_clock_across_cameras_and_frames(self):
        expected = {"current": (387108, 72, 2415), "pines": (358914, 204, 1331)}
        recordings = set()
        keys = set()
        for flight in VISITS:
            moment, length, turn = expected[flight.name]
            self.assertIn(turn, [frame for _, frame in flight.marks])
            for fixed in (False, True):
                shot = flight.shot(fixed)
                self.assertEqual(shot["moment"], moment)
                self.assertEqual(shot["cue"], "")
                self.assertEqual(shot["at"], 0)
                self.assertEqual((shot["width"], shot["height"]), (3840, 1600))
                self.assertEqual((shot["frames"], shot["fps"]), (60 * length, 60))
                self.assertGreater(shot["exposures"], 1)
                self.assertLessEqual(shot["exposures"], 32)
                self.assertTrue(0 < shot["shutter"] <= 360)
                self.assertEqual(shot["locked"], fixed)
                self.assertEqual(shot, dict(flight.shot(not fixed), locked=fixed))
                name = flight.stem("unreal", fixed)
                recordings.add(name)
                for key, _, photo in flight.pictures(fixed):
                    keys.add(key)
                    index = int(key.removeprefix(name + "-"))
                    self.assertTrue(0 <= index < shot["frames"])
                    self.assertEqual(photo, dict(shot, frames=1, at=index / 60))
        self.assertEqual(len(recordings), 4)
        self.assertEqual(len(keys), 20)

    @patch("screening.visits.unreal_build", return_value={"executable": "matched"})
    def test_resuming_requires_the_same_shots_build_and_unchanged_pictures(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "Fjord.pack"
            pack.write_bytes(b"test flight")
            options = SimpleNamespace(output=root, pack=pack, unreal="engine")
            key, _, shot = next(VISITS[0].pictures(False))
            jobs = {key: shot}
            folder = root / "stills"
            folder.mkdir()
            path = folder / f"{key}.png"
            path.write_bytes(b"plate")
            stamp = {
                "executable": "matched",
                "pack": sha(pack),
                "shots": jobs,
                "sha256": {key: sha(path)},
            }
            (folder / "frames.json").write_text(json.dumps(stamp))
            pictures(options, {}, jobs)
            with self.assertRaises(ValueError):
                pictures(options, {}, {key: dict(shot, exposures=1)})
            with (
                patch(
                    "screening.visits.unreal_build",
                    return_value={"executable": "different"},
                ),
                self.assertRaises(ValueError),
            ):
                pictures(options, {}, jobs)
            path.write_bytes(b"different")
            with self.assertRaises(ValueError):
                pictures(options, {}, jobs)
