import base64
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from frames import read_frames, sample_flight
from screening.glance import PASSES, SIZE, TURN, focus, pair, track

VIEW = [0, 0.786, 2, 1]


def crow(x=2.5, phase=0.3, scale=0.5, role=1):
    return {
        "uCentre": [x, 10, 6.5, scale],
        "uBody": [0, 0, 0, 1],
        "uPassing": [role, 1, 0, phase],
    }


def frame(*birds):
    return {"common": {"uView": VIEW}, "cast": list(birds)}


class Glance(unittest.TestCase):
    def test_subject_survives_a_change_in_draw_order(self):
        before = crow(1.8, 0.3 - 1 / 60)
        target = crow()
        frames = [
            frame(crow(phase=0.2), crow(scale=0.8, phase=0.3 - 1 / 60), before),
            frame(target, crow(role=0), crow(role=4)),
        ]
        self.assertEqual(track(frames, 1), [focus(before, VIEW), focus(target, VIEW)])

    def test_missing_ambiguous_or_clipped_bird_is_not_a_pass(self):
        for frames in (
            [frame(crow(), crow(scale=0.6))],
            [frame(crow()), frame(crow(phase=0.7))],
            [frame(crow()), frame(crow(phase=0.3 + 1 / 60, scale=0.49))],
            [frame(crow()), frame(crow(x=3.4, phase=0.3 + 1 / 60))],
        ):
            with self.assertRaises(ValueError):
                track(frames, 0)

    def test_crop_follows_the_rotated_body(self):
        bird = crow()
        left, _ = focus(bird, VIEW)
        bird["uBody"] = [0, 0, 1, 0]
        right, _ = focus(bird, VIEW)
        self.assertEqual(left - right, 146)

    def test_sampler_and_recording_use_the_same_clock(self):
        for shot, time in zip(PASSES, (92267 + 7 / 60, 699.85), strict=True):
            with patch(
                "frames.subprocess.check_output", return_value="{}\n" * 96
            ) as run:
                sample_flight(Path("scene"), shot)
            calls = [
                json.loads(line) for line in run.call_args.kwargs["input"].splitlines()
            ]
            self.assertEqual(len(calls), 96)
            self.assertAlmostEqual(calls[TURN]["moment"] + calls[TURN]["time"], time)
            self.assertEqual(calls[0]["view"], shot.cue)
            self.assertEqual(calls[0]["options"]["locked"], shot.locked)
            self.assertNotIn("--uncapped", shot.native())
            self.assertEqual(shot.fps, 60)

    def test_both_profiles_survive_a_lossless_round_trip(self):
        rng = np.random.default_rng(915)
        source = rng.integers(0, 256, (SIZE[1], SIZE[0] * 2, 3), dtype=np.uint8)
        a, b = np.hsplit(source, 2)
        encoded = pair(Image.fromarray(a), Image.fromarray(b))
        decoded = Image.open(io.BytesIO(base64.b64decode(encoded.split(",", 1)[1])))
        np.testing.assert_array_equal(source, np.asarray(decoded))

    def test_stream_must_contain_the_whole_recording_and_nothing_else(self):
        def capture(n):
            args = [
                sys.executable,
                "-c",
                f"import sys; sys.stdout.buffer.write(bytes(range({n})))",
            ]
            return [frame.copy() for frame in read_frames(args, (2, 1), 2)]

        self.assertEqual([frame[0, 0, 0] for frame in capture(16)], [0, 8])
        with self.assertRaisesRegex(ValueError, "Incomplete capture at 1"):
            capture(15)
        with self.assertRaisesRegex(RuntimeError, "Unexpected recording"):
            capture(17)
