import csv
import hashlib
import io
import json
import sys
import unittest
from contextlib import contextmanager
from unittest.mock import patch

import held_picture as held


class HeldPictureTests(unittest.TestCase):
    def test_every_increasing_offset_rounds_to_the_original_time(self):
        for n in (2, 4096, 8192):
            marks = list(map(float, held.offsets(n).split(",")))
            self.assertEqual(len(marks), n)
            self.assertEqual(marks[0], 0)
            self.assertEqual(marks, sorted(set(marks)))
            self.assertEqual({165900.0 + t for t in marks}, {165900.0})
        for n in (0, 1, 8193):
            with self.assertRaises(ValueError):
                held.offsets(n)
        with (
            patch.object(held, "MOMENT", 1),
            self.assertRaisesRegex(ValueError, "clock"),
        ):
            held.offsets(128)

    def test_survey_requires_the_same_time_and_bird_samples_on_every_draw(self):
        first = {"frame": 0, "time": 165900, "paths": 9, "bands": [1]}
        second = {**first, "frame": 1}

        def survey(*rows):
            return io.BytesIO(
                b"".join(json.dumps(row).encode() + b"\n" for row in rows)
            )

        held.verify(survey(first, second), 2)
        for rows in (
            [first],
            [first, second, second],
            [first, first],
            [first, {**second, "time": 165900.00000000003}],
            [first, {**second, "bands": [2]}],
            [{**first, "paths": 0}, {**second, "paths": 0}],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                held.verify(survey(*rows), 2)

    def test_counts_return_to_the_initial_picture_and_include_the_tail(self):
        a = bytes(8)
        b = bytes((1, 1, 0, 0, 0, 0, 0, 0))
        c = bytes((0, 0, 0, 1, 2, 0, 0, 1))
        pictures = [a, a, b, a, c, c, c]
        rows = list(held.runs(io.BytesIO(b"".join(pictures)), 7, 8))
        self.assertEqual(
            [r[:-1] for r in rows],
            [(0, 2, 0, 0, 0), (2, 1, 1, 1, 0), (3, 1, 0, 0, 0), (4, 3, 2, 2, 2)],
        )
        self.assertEqual(
            [row[-1] for row in rows],
            [hashlib.sha256(x).hexdigest() for x in (a, b, a, c)],
        )

    def test_incomplete_and_extra_rgba_are_errors(self):
        for length in (0, 3, 4, 7, 9):
            with self.subTest(length=length), self.assertRaises(ValueError):
                list(held.runs(io.BytesIO(bytes(length)), 2, 4))

    def test_check_tracking_before_rendering_and_fail_on_a_single_difference(self):
        original = bytes(4)
        changed = bytes((0, 0, 1, 0))
        commands = []

        @contextmanager
        def recording(args):
            commands.append(args)
            if "track" in args:
                yield io.BytesIO(
                    b'{"frame":0,"time":165900,"paths":3,"bands":[1]}\n'
                    b'{"frame":1,"time":165900,"paths":3,"bands":[1]}\n'
                )
            else:
                yield io.BytesIO(original + changed)

        with (
            patch.object(held, "SIZE", (1, 1)),
            patch.object(held, "recording", recording),
            patch.object(sys, "stdout", io.StringIO()) as out,
            self.assertRaisesRegex(SystemExit, "differ"),
        ):
            held.main(
                [
                    "pack",
                    "player",
                    "--camera",
                    "moving",
                    "--draws",
                    "2",
                    "--single-sample",
                ]
            )
        self.assertNotIn("--replay", commands[0])
        self.assertIn("--natural", commands[0])
        self.assertNotIn("--locked", commands[0])
        self.assertEqual(commands[0][commands[0].index("--moment") + 1], "165900")
        self.assertEqual(len(commands), 2)
        self.assertIn("track", commands[0])
        self.assertIn("record", commands[1])
        self.assertEqual(commands[0][4:], commands[1][4:])
        self.assertIn("--single-sample", commands[1])
        rows = list(csv.DictReader(out.getvalue().splitlines()))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["camera"], "moving")
        self.assertEqual(rows[1]["samples"], "1")
        self.assertEqual(rows[1]["changed_pixels"], "1")


if __name__ == "__main__":
    unittest.main()
