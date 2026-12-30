import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from record import Shutter, offsets
from scope import Scope


class Recording(unittest.TestCase):
    def test_single_sample_and_centered_exposure(self):
        self.assertEqual(offsets(1, 180, 60), [0])
        for n in [2, 3, 6, 9, 16]:
            v = offsets(n, 180, 30)
            self.assertAlmostEqual(sum(v), 0)
            self.assertGreater(min(v), -1 / 120)
            self.assertLess(max(v), 1 / 120)
            np.testing.assert_allclose(np.diff(v), 1 / (60 * n))

    def test_captured_light_matches_the_individual_exposures(self):
        scope = Scope(512, 288)
        try:
            shutter = Shutter(scope)
            for view, start, moment in [
                ("alongside", 11.893, 1150),
                ("encounter", 34.25, 691),
                ("roost", 18.87, 691),
            ]:
                views = []
                shutter.begin()
                for time in offsets(5, 181, 30):
                    shot = scope.fetch(start + time, moment, view, 9801)
                    scope.paint(shot)
                    views.append(scope.read())
                    shutter.add()
                shutter.finish(5)
                frame = scope.read()
                srgb = np.array(views, dtype=float) / 255
                linear = np.where(
                    srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4
                )
                light = np.mean(linear, axis=0)
                target = np.where(
                    light <= 0.0031308,
                    light * 12.92,
                    1.055 * light ** (1 / 2.4) - 0.055,
                )
                errors = np.abs(frame.astype(float) - np.round(target * 255))
                self.assertLessEqual(errors.max(), 1)
                self.assertLess(errors.mean(), 0.06)
        finally:
            scope.close()
        self.assertTrue(scope.bridge.stdout.closed)

    def test_identical_exposures_preserve_the_needles_at_the_treeline(self):
        scope = Scope(768, 432)
        try:
            shot = scope.fetch(28.67, 1186, "treeline", 9801)
            self.assertTrue(shot["trees"])
            scope.paint(shot)
            target = scope.read()
            shutter = Shutter(scope)
            for _ in range(2):
                shutter.begin()
                for _ in range(3):
                    scope.paint(shot)
                    shutter.add()
                shutter.finish(3)
                np.testing.assert_allclose(scope.read(), target, atol=1)
        finally:
            scope.close()

    def test_a_take_is_a_silent_stream_of_the_requested_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "example.mp4"
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("record.py")),
                    str(path),
                    "--width",
                    "320",
                    "--height",
                    "180",
                    "--seconds",
                    "0.3",
                    "--fps",
                    "30",
                    "--samples",
                    "2",
                    "--view",
                    "encounter",
                    "--moment",
                    "691",
                    "--locked",
                ],
                check=True,
            )
            data = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_streams",
                        "-of",
                        "json",
                        str(path),
                    ]
                )
            )
            (video,) = data["streams"]
            self.assertEqual(video["codec_name"], "h264")
            self.assertEqual(video.get("color_transfer"), "iec61966-2-1")
            self.assertEqual(video.get("color_primaries"), "bt709")
            self.assertEqual(video.get("color_space"), "bt709")
            self.assertEqual(video.get("sample_aspect_ratio"), "1:1")
            self.assertEqual(video["nb_frames"], "9")
            self.assertEqual(video["avg_frame_rate"], "30/1")
            self.assertEqual(video["width"], 320)
            self.assertEqual(video["height"], 180)
            raw = subprocess.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-xerror",
                    "-i",
                    str(path),
                    "-pix_fmt",
                    "bgr24",
                    "-f",
                    "rawvideo",
                    "-",
                ]
            )
            frames = np.frombuffer(raw, "u1").reshape(9, 180, 320, 3)
            ref = Scope(320, 180)
            try:
                shot = ref.fetch(0, 691, "encounter", 9801, locked=True)
                ref.paint(shot)
                diff = np.abs(frames[0].astype(float) - ref.read())
                self.assertLess(diff.mean(), 5)
            finally:
                ref.close()


if __name__ == "__main__":
    unittest.main()
