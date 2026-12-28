import hashlib
import io
import math
import shutil
import unittest
from contextlib import ExitStack, nullcontext
from pathlib import Path
from unittest.mock import patch

import compare_clip as app
import numpy as np


class ClipPlanes(unittest.TestCase):
    def test_missing_neighbour_at_either_edge_and_tied_frames(self):
        def planes(*values):
            return (np.array([v], dtype=np.uint8) for v in values)

        rows = list(app.compare(planes(0, 255, 128, 128), planes(0, 127, 128, 128), 0))
        a, b, c, d = rows
        self.assertIsNone(a["mse_earlier"])
        self.assertEqual(a["mse_later"], 255**2)
        self.assertEqual(a["psnr_db"], math.inf)
        self.assertEqual(b["mse"], 128**2)
        self.assertEqual(b["mse_later"], 1)
        self.assertAlmostEqual(b["psnr_db"], 20 * math.log10(255 / 128))
        self.assertEqual(c["mse"], 0)
        self.assertIsNone(d["mse_later"])
        self.assertEqual(
            [r["match"] for r in rows], ["nearer", "farther", "tie", "tie"]
        )
        self.assertEqual([r["reference_frame"] for r in rows], list(range(4)))

    def test_first_and_last_clip_frames_have_neighbours_inside_a_longer_take(self):
        source = iter(np.arange(12, 17, dtype=np.uint8).reshape(5, 1))
        clip = iter(np.arange(13, 16, dtype=np.uint8).reshape(3, 1))
        rows = list(app.compare(source, clip, 99))
        self.assertEqual([r["reference_frame"] for r in rows], [99, 100, 101])
        for row in rows:
            self.assertEqual(
                (row["mse_earlier"], row["mse"], row["mse_later"]), (1, 0, 1)
            )

    def test_wrong_length_or_short_read_is_an_error(self):
        for duration, start in [(0, 1), (930, 0), (30, -1), (60, 1)]:
            with (
                patch.object(app, "length", side_effect=(60, duration)),
                self.assertRaises(ValueError),
            ):
                app.check(None, None, start)
        for data in (b"ab", b"abcd"):
            with (
                ExitStack() as stack,
                patch.object(app, "SIZE", (1, 1)),
                patch.object(
                    app, "recording", return_value=nullcontext(io.BytesIO(data))
                ),
                self.assertRaisesRegex(ValueError, "luma"),
            ):
                list(app.decode(stack, Path("flight"), 1, 2))

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg"
    )
    def test_seeking_to_a_non_whole_second_does_not_repeat_the_first_picture(self):
        film = (
            Path(__file__).resolve().parents[1]
            / "native/evidence/flight/2026-12-28-guide/Moving.mp4"
        )

        def digests(start, count):
            with ExitStack() as stack:
                return [
                    hashlib.sha256(p).digest()
                    for p in app.decode(stack, film, start, count)
                ]

        with patch.object(app, "SIZE", (960, 540)):
            self.assertEqual(app.length(film), 900)
            left = digests(0, 126)[94:]
            self.assertEqual(len(set(left)), 32)
            self.assertEqual(digests(94, 32), left)
