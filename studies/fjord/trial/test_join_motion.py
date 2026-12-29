import csv
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import return_crossing as trial
from join_motion import (
    SECOND,
    Hold,
    check_clock,
    comparison,
    encode,
    timeline,
    write_table,
)

try:
    import numpy as np
except ImportError:
    np = None


class JoinMotionTest(unittest.TestCase):
    def setUp(self):
        self.tracks = (
            [(0, 0), (SECOND, 1), (2 * SECOND, 2)],
            [(0, 0), (SECOND + 167425, 1), (2 * SECOND, 2)],
        )
        self.film = timeline(self.tracks, [1, 0])

    def test_a_brief_hold_survives_clipping_and_rounding(self):
        first, middle, last = self.film
        self.assertEqual(first.start, 0)
        self.assertEqual(last.end, SECOND)
        self.assertEqual(middle, Hold(499916288, 500083713, 1, 0))
        self.assertEqual(first.end, middle.start)
        self.assertEqual(last.start, middle.end)
        self.assertEqual(middle.pts, first.duration)
        self.assertEqual(middle.pts + middle.duration, last.pts)
        self.assertEqual(last.pts + last.duration, 16_000_000)
        self.assertAlmostEqual(middle.duration, 2678.8, delta=1)
        self.assertEqual(
            timeline([self.tracks[0]] * 2, [0, 0]), [Hold(0, SECOND, 0, 0)]
        )

    def test_unseen_short_or_incomplete_holds_cannot_make_a_film(self):
        with self.assertRaisesRegex(ValueError, "never"):
            timeline(self.tracks, [0, 1])
        with self.assertRaisesRegex(ValueError, "half a second"):
            timeline([self.tracks[0], self.tracks[1][:-1]], [1, 0])
        short = [(0, 0), (SECOND + 1, 1), (2 * SECOND, 2)]
        with self.assertRaisesRegex(ValueError, "clock"):
            timeline([self.tracks[0], short], [1, 0])

    def test_log_counts_exactly_the_centre_visible_on_each_panel(self):
        with tempfile.TemporaryDirectory() as tmp:
            table = Path(tmp) / "times.csv"
            for pts, result in (([1919, 1920], "neither"), ([1920, 1919], "both")):
                points = {i: (x, 100) for i, x in enumerate(pts)}
                write_table(table, self.film, points, 1920)
                with table.open() as f:
                    records = list(csv.DictReader(f))
                self.assertEqual(
                    [r["centre"] for r in records], ["once", result, "once"]
                )
                self.assertEqual(int(records[1]["duration_ns"]), 167425)
                table.unlink()

    @patch("return_crossing.shutil.which", return_value=None)
    def test_missing_tools_do_not_start_a_redraw(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(motion=Path(tmp) / "motion")
            with patch.object(trial, "analyse") as run:
                with self.assertRaisesRegex(ValueError, "ffprobe"):
                    trial.replay_motion(args, {})
                run.assert_not_called()
            self.assertFalse(args.motion.exists())

    @patch("return_crossing.shutil.which", return_value="available")
    def test_replay_never_replaces_prior_evidence_or_writes_an_invented_flight(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "motion"
            args = SimpleNamespace(motion=folder, binary=Path(tmp) / "player")
            args.binary.write_bytes(b"changed")
            with patch.object(trial, "analyse") as run:
                for result in ({}, {"unreplayable": "Detail changed"}, {"films": {}}):
                    run.return_value = result
                    with self.assertRaises(ValueError):
                        trial.replay_motion(args, {"binary": "original"})
                    self.assertFalse(folder.exists())
                folder.mkdir()
                (folder / "left.mp4").write_bytes(b"original")
                with self.assertRaises(FileExistsError):
                    trial.replay_motion(args, {})
                self.assertEqual((folder / "left.mp4").read_bytes(), b"original")

    @patch("return_crossing.shutil.which", return_value="available")
    def test_publish_the_set_only_if_the_player_and_pack_still_match(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = SimpleNamespace(
                motion=root / "motion", binary=root / "player", pack=root / "pack"
            )
            args.binary.write_bytes(b"player")
            args.pack.write_bytes(b"pack")
            pins = {"binary": trial.sha(args.binary), "pack": trial.sha(args.pack)}

            def draw(args, trial, *, motion_folder):
                self.assertFalse(args.motion.exists())
                (motion_folder / "left.mp4").write_bytes(b"frames")
                return {"films": {"poses": 4}}

            with patch.object(trial, "analyse", draw), patch("builtins.print"):
                args.pack.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "changed"):
                    trial.replay_motion(args, pins)
                self.assertEqual(set(root.iterdir()), {args.pack, args.binary})
                args.pack.write_bytes(b"pack")
                trial.replay_motion(args, pins)
            data = json.loads((args.motion / "crossing.json").read_bytes())
            self.assertEqual(data, {**pins, "films": {"poses": 4}})
            self.assertEqual((args.motion / "left.mp4").read_bytes(), b"frames")

    @unittest.skipIf(np is None, "needs NumPy")
    def test_the_middle_has_the_two_held_halves_and_a_nearest_pixel_detail(self):
        left = np.zeros((216, 384, 3), dtype=np.uint8)
        left[:, :, 1] = np.arange(384) % 256
        right = 255 - left
        image = comparison(left, right)
        a, held, b = np.split(image[:216], 3, axis=1)
        np.testing.assert_array_equal(a, left)
        np.testing.assert_array_equal(b, right)
        np.testing.assert_array_equal(held[:, :192], left[:, :192])
        np.testing.assert_array_equal(held[:, 192:], right[:, 192:])
        for i, source in enumerate((left, held, right)):
            detail = image[216:, i * 384 : (i + 1) * 384]
            for dx, dy in ((0, 0), (5, 5)):
                np.testing.assert_array_equal(
                    detail[dy::6, dx::6], source[90:126, 160:224]
                )

    @unittest.skipUnless(
        np is not None and shutil.which("ffmpeg") and shutil.which("ffprobe"),
        "needs NumPy and FFmpeg",
    )
    def test_mp4_keeps_a_subframe_hold_and_the_duration_of_the_last_frame(self):
        with tempfile.TemporaryDirectory(prefix="Crossing #1 ") as tmp:
            path = Path(tmp) / "test.mp4"
            dark = np.zeros((216, 384, 3), dtype=np.uint8)
            encode(path, self.film, {0: dark, 1: 255 - dark})
            probe = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_packets",
                        "-show_streams",
                        "-of",
                        "json",
                        path,
                    ]
                )
            )
            check_clock(probe, self.film)
            probe["packets"][1]["duration"] += 1
            with self.assertRaisesRegex(ValueError, "retimed"):
                check_clock(probe, self.film)
