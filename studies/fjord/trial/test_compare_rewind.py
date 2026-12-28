import csv
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import compare_rewind as app
import late_picture


def rgba(index):
    return bytes([index, 2, 3, 255, 4, 5, 6, 255])


def screen(index):
    return bytes([index, 2, 3, 4, 5, 6])


class RewindComparisons(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pack = self.root / "pack"
        self.pack.write_bytes(b"pack")
        self.live = "b" * 64
        self.ref = "c" * 64
        for module in (app, late_picture):
            self.enterContext(patch.object(module, "STRIDE", 8))

    def take(self, first):
        folder = self.root / str(first)
        folder.mkdir()
        (folder / "preview.rgba").write_bytes(
            b"".join(rgba(i) for i in range(first, first + app.FPS))
        )
        (folder / "paused.rgb").write_bytes(screen(first + app.FPS))
        (folder / "earlier.rgb").write_bytes(screen(first))
        mark = f"0:{first // 30:02d}:{first % 30:02d}"
        (folder / "scene.json").write_text(json.dumps({"mark": mark}))
        (folder / "flight.json").write_text(
            json.dumps(
                {"player": self.live, "pack": app.sha(self.pack), "view": "moving"}
            )
        )
        return app.Retake(folder, "moving", mark, first, self.live)

    def test_overlap_compares_the_end_of_one_clip_and_start_of_the_next(self):
        visits = self.take(5), self.take(35)
        frames = ((i, rgba(i)) for i in range(5, 66))
        rows = list(app.compare(visits, frames, self.ref))
        self.assertEqual(len(rows), 62)
        self.assertTrue(all(r["changed_pixels"] == 0 for r in rows))
        pause, clip = rows[30:32]
        self.assertEqual(
            (pause["visit"], pause["source"], pause["frame"]), (1, "pause", 35)
        )
        self.assertEqual(
            (clip["visit"], clip["source"], clip["frame"]), (2, "clip", 35)
        )
        self.assertEqual(
            pause["reference_sha256"], hashlib.sha256(screen(35)).hexdigest()
        )
        self.assertEqual(clip["reference_sha256"], hashlib.sha256(rgba(35)).hexdigest())
        self.assertEqual(clip["reference_player"], self.ref)
        self.assertEqual(clip["live_player"], self.live)

    def test_a_dropped_frame_a_colour_error_and_an_alpha_change_stay_visible(self):
        visit = self.take(3)
        wrong = {
            7: rgba(8),
            15: rgba(15)[:-1] + b"\0",
            33: rgba(4),
        }
        frames = ((n, wrong.get(n, rgba(n))) for n in range(3, 34))
        rows = list(app.compare([visit], frames, self.ref))
        self.assertEqual(
            [
                (r["frame"], r["changed_pixels"], r["peak_rgb"], r["changed_alpha"])
                for r in rows
                if r["changed_pixels"]
            ],
            [(7, 1, 1, 0), (15, 1, 0, 1), (33, 1, 29, 0)],
        )

    def test_one_flight_from_launch_requires_the_actual_mark(self):
        take = self.take(4)
        scene = take.folder / "scene.json"

        def record(cmd, wanted, stride, *, continuous, progress):
            self.assertTrue(continuous)
            self.assertEqual(wanted, set(range(4, 35)))
            self.assertNotIn("--at-mark", cmd)
            self.assertNotIn("--at", cmd)
            self.assertNotIn("--sample-at", cmd)
            yield from ((i, rgba(i)) for i in sorted(wanted))

        out = io.StringIO()
        with (
            patch.object(app, "pixels", return_value=rgba(4)),
            patch.object(app, "run", return_value=scene.read_bytes()),
            patch.object(app, "flight_frames", side_effect=record) as source,
            patch.object(app.sys, "stderr", io.StringIO()),
        ):
            self.assertEqual(app.trial(self.pack, self.pack, [take.folder], out), 0)
            source.assert_called_once()
        self.assertEqual(len(list(csv.DictReader(io.StringIO(out.getvalue())))), 31)
        scene.unlink()
        with self.assertRaisesRegex(ValueError, "no replayable scene"):
            app.trial(self.pack, self.pack, [take.folder], io.StringIO())

    def test_reject_wrong_opening_and_incomplete_input_before_drawing(self):
        take = self.take(11)
        scene = take.folder / "scene.json"
        with (
            patch.object(app, "run", return_value=b"other"),
            self.assertRaisesRegex(ValueError, "differs from this opening"),
        ):
            app.trial(self.pack, self.pack, [take.folder], io.StringIO())
        (take.folder / "preview.rgba").write_bytes(rgba(11))
        with (
            patch.object(app, "run", return_value=scene.read_bytes()),
            self.assertRaisesRegex(ValueError, "one second"),
        ):
            app.trial(self.pack, self.pack, [take.folder], io.StringIO())
        scene.write_text(json.dumps({"mark": "1.001"}))
        with self.assertRaisesRegex(ValueError, "between pictures"):
            app.trial(self.pack, self.pack, [take.folder], io.StringIO())
