"""Exercise both reference recordings without a GPU or a saved flight."""

import csv
import hashlib
import io
import tempfile
import unittest
from contextlib import nullcontext, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import check_guide as guide
import render_approach as approach


class GuidePictures(unittest.TestCase):
    def read(self, frames, data, *, continuous):
        with patch.object(
            guide, "recording", return_value=nullcontext(io.BytesIO(data))
        ) as record:
            pictures = guide.reference(["fjord", "record"], frames, 4, continuous)
        record.assert_called_once()
        return pictures, record.call_args.args[0][2:]

    def test_a_turn_can_land_on_the_first_or_last_frame(self):
        frames = [0, 2, 30, 31]
        data = [i.to_bytes(4, "little") for i in range(32)]
        expected = {i: data[i] for i in frames}
        complete, args = self.read(frames, b"".join(data), continuous=True)
        self.assertEqual(args, ["--fps", "30", "--frames", "32"])
        self.assertEqual(complete, expected)
        sampled, args = self.read(frames, b"".join(expected.values()), continuous=False)
        self.assertEqual(args, ["--sample-at", f"0,{2 / 30},1.0,{31 / 30}"])
        self.assertEqual(sampled, complete)

    def test_sparse_reference_always_starts_at_launch(self):
        pictures, args = self.read([15], b"0000turn", continuous=False)
        self.assertEqual(args, ["--sample-at", "0,0.5"])
        self.assertEqual(pictures, {15: b"turn"})

    def test_a_truncated_or_extra_picture_cannot_pass(self):
        for continuous, n in [(True, 12), (False, 8)]:
            for length in [n - 4, n - 1, n + 1]:
                with self.assertRaises(ValueError):
                    self.read([2], bytes(length), continuous=continuous)


class MarkedExcerpt(unittest.TestCase):
    def compare(self, saved, continuous):
        # Compare frames 3 to 5. One guide stop inside, two outside the clip.
        marks = {i: (str(i), f"0:00:0{i}") for i in (1, 4, 7)}
        data = b"".join(
            bytes([i]) * 4 for i in range(8) if continuous or i not in (2, 6)
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name)
        with (
            patch.object(
                guide, "recording", return_value=nullcontext(io.BytesIO(data))
            ),
            patch.multiple(approach, COUNT=3, STRIDE=4),
            redirect_stderr(io.StringIO()),
        ):
            mismatches = approach.compare(
                path,
                "Moving",
                io.BytesIO(saved),
                ["flight"],
                marks,
                3,
                continuous=continuous,
            )
        return path, mismatches

    def test_guide_stops_and_clip_frames_share_the_same_clock(self):
        saved = bytes([3] * 4 + [4] * 4 + [5] * 4)
        for continuous in (False, True):
            path, mismatches = self.compare(saved, continuous)
            self.assertEqual(mismatches, 0)
            self.assertFalse(list(path.glob("*.rgba")))
            with (path / "frames.csv").open() as handle:
                rows = list(csv.DictReader(handle))
            with (path / "guide.csv").open() as handle:
                stops = list(csv.DictReader(handle))
            self.assertEqual([r["flight_frame"] for r in rows], ["3", "4", "5"])
            self.assertEqual([r["frame"] for r in stops], ["1", "4", "7"])
            self.assertEqual(stops[1]["reference_sha256"], rows[1]["marked_sha256"])
            for stop in stops:
                raw = (path / "stops" / (stop["frame"] + ".rgba")).read_bytes()
                self.assertEqual(raw, bytes([int(stop["frame"])]) * 4)
                self.assertEqual(
                    hashlib.sha256(raw).hexdigest(), stop["reference_sha256"]
                )
            for i, row in enumerate(rows):
                self.assertEqual(row["frame"], str(i))
                digest = hashlib.sha256(saved[4 * i : 4 * i + 4]).hexdigest()
                self.assertEqual(row["flight_sha256"], digest)

    def test_one_blue_level_is_a_difference_and_the_first_pair_survives(self):
        saved = bytes([3] * 4 + [4, 4, 3, 4] + [5, 5, 5, 0])
        path, mismatches = self.compare(saved, True)
        self.assertEqual(mismatches, 2)
        self.assertEqual((path / "flight-1.rgba").read_bytes(), bytes([4] * 4))
        self.assertEqual((path / "marked-1.rgba").read_bytes(), saved[4:8])
        self.assertEqual(len(list(path.glob("*.rgba"))), 2)
        with (path / "frames.csv").open() as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([r["changed_pixels"] for r in rows], ["0", "1", "1"])
        self.assertEqual([r["peak_rgb"] for r in rows], ["0", "1", "0"])
        self.assertEqual([r["changed_alpha"] for r in rows], ["0", "0", "1"])

    def test_save_coordinates_in_every_differing_frame(self):
        saved = bytes([3, 4, 3, 8] + [4] * 4 + [5, 5, 0, 5])
        path, mismatches = self.compare(saved, False)
        self.assertEqual(mismatches, 2)
        with (path / "pixels.csv").open() as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(
            rows[1:],
            [
                ["Moving", "0", "3", "0", "0", "G", "3", "4"],
                ["Moving", "0", "3", "0", "0", "A", "3", "8"],
                ["Moving", "2", "5", "0", "0", "B", "5", "0"],
            ],
        )

    def test_sample_limit_counts_pixels_without_splitting_channels(self):
        old = bytes(203 * 4)
        new = bytes(137 * 4) + bytes([1, 0, 0, 2]) * 66
        with patch.object(approach, "SIZE", (10, 21)):
            rows = list(approach.samples(old, new))
        self.assertEqual(len(rows), 2 * 64)
        self.assertEqual(rows[0], (7, 13, "R", 0, 1))
        self.assertEqual(rows[-1], (0, 20, "A", 0, 2))
        self.assertEqual(approach.differences(old, new), (66, 1, 66))

    def test_a_short_or_long_clip_does_not_pass(self):
        for length in [8, 11, 13, 16]:
            with self.assertRaises(ValueError):
                self.compare(bytes(length), False)
