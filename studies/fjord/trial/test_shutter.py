import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image


def average(frames):
    x = frames[:, :, :, :3] / 255.0
    light = np.where(x > 0.04045, ((x + 0.055) / 1.055) ** 2.4, x / 12.92).mean(axis=0)
    srgb = np.where(
        light > 0.0031308, 1.055 * light ** (1 / 2.4) - 0.055, 12.92 * light
    )
    return np.rint(255 * srgb)


@unittest.skipUnless(
    os.getenv("FJORD_NATIVE") and os.getenv("FJORD_PACK"),
    "Needs the native player and a matching scene pack",
)
class NativeShutter(unittest.TestCase):
    def check_take(self, at, fps, samples, step, args, scale=1, size=(640, 270)):
        width, height = size
        launch = [
            Path(os.environ["FJORD_NATIVE"]).resolve(),
            "--pack",
            Path(os.environ["FJORD_PACK"]).resolve(),
            "--size",
            "640x270",
            *args,
        ]

        def record(start, rate, count, extra=()):
            raw = subprocess.check_output(
                [
                    *launch,
                    "record",
                    "--at",
                    str(start),
                    "--fps",
                    str(rate),
                    "--frames",
                    str(count),
                    *extra,
                ],
                timeout=120,
            )
            return np.frombuffer(raw, dtype=np.uint8).reshape(count, height, width, 4)

        count = 4
        fast = fps * step
        shift = scale * (samples - 1) / (2 * fast)
        reference = record(at - shift, fast, (count - 1) * step + samples)
        exposure = ["--exposures", str(samples), "--shutter", str(360 * samples / step)]
        film = record(at, fps, count, exposure)
        for index, image in enumerate(film):
            group = reference[index * step : index * step + samples]
            expected = average(group)
            self.assertLessEqual(np.max(np.abs(expected - image[:, :, :3])), 1)
        self.assertGreater(
            np.max(np.abs(average(reference[:samples]) - reference[0, :, :, :3])), 2
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "film.png"
            subprocess.run(
                [
                    *launch,
                    "still",
                    "--at",
                    str(at),
                    "--fps",
                    str(fps),
                    *exposure,
                    "--output",
                    path,
                ],
                check=True,
                timeout=120,
            )
            with Image.open(path) as image:
                np.testing.assert_array_equal(film[0], np.asarray(image))

        return film

    def test_fast_primary_and_multiple_exposures(self):
        closed = ["--cue", "profile", "--moment", "45694", "--locked"]
        self.check_take(34.80, 60, 5, 6, closed)
        self.check_take(
            34.78,
            5,
            64,
            64,
            [*closed, "--panels", "640x270+0+0", "--panel-size", "320x135"],
            size=(320, 135),
        )

    def test_unequal_panels_on_one_clock(self):
        args = [
            "--cue",
            "lookout",
            "--portrait-area",
            "400x270+0+0",
            "--panels",
            "400x270+0+0,229x231+411+0",
        ]
        film = self.check_take(34.71, 60, 4, 6, args)
        self.assertFalse(film[:, :, 400:411, :3].any())
        self.assertTrue(np.all(film[:, :, 400:411, 3] == 255))

    def test_gentle_time_and_a_single_resampled_view(self):
        self.check_take(
            3.1,
            24,
            7,
            15,
            [
                "--cue",
                "lookout",
                "--gentle",
                "--panels",
                "480x270+80+0",
                "--panel-size",
                "320x180",
            ],
            scale=0.48,
            size=(320, 180),
        )
