import csv
import hashlib
import io
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import replay_pixels as replay


class ReplayPictureTests(unittest.TestCase):
    def test_changed_pixel_offsets_and_rgba_cross_a_block_boundary(self):
        before = bytes(4100)
        after = bytes(4092) + bytes((0, 3, 0, 0, 6, 0, 1, 255))
        self.assertEqual(
            list(replay.changed_pixels(before, after)),
            [
                (1023, (0, 0, 0, 0), (0, 3, 0, 0)),
                (1024, (0, 0, 0, 0), (6, 0, 1, 255)),
            ],
        )
        for invalid in (before[:-4], before[:-1], before + bytes(4)):
            with self.assertRaises(ValueError):
                replay.differences(before, invalid)
        with self.assertRaises(ValueError):
            replay.differences(b"abc", b"abc")

    def test_sparse_comparison_keeps_both_sides_of_a_block_boundary(self):
        raw = bytes(4100)
        diff = raw[:4092] + bytes((0, 1, 2, 0, 0, 0, 17, 8))
        self.assertEqual(replay.differences(raw, diff), (2, 17, 1))

    def test_repeat_only_a_missing_camera_and_fail_on_any_difference(self):
        target = ("open-shore", 2, 1, 1, 2, 0, 1, 1, 1, 1, 0, "one", "two")
        with (
            patch.object(replay, "compare", return_value=[target]) as compare,
            patch.object(sys, "stdout", io.StringIO()) as out,
            self.assertRaisesRegex(SystemExit, "pictures differ"),
        ):
            replay.main(["pack", "one", "two", "--take", "open", "--camera", "shore"])
        self.assertEqual(compare.call_count, 1)
        self.assertEqual(compare.call_args.args[1:], ("open", True))
        self.assertEqual(
            list(csv.reader(out.getvalue().splitlines())),
            [list(replay.COLUMNS), list(map(str, target))],
        )

    def test_each_changed_pixel_counts_once_and_alpha_is_independent(self):
        base = bytes((0, 255, 1, 255, 3, 5, 0, 255))
        target = bytes((255, 0, 0, 255, 3, 5, 0, 0))
        for left, right in ((base, target), (target, base)):
            self.assertEqual(replay.differences(left, right), (2, 255, 1))
        self.assertEqual(replay.differences(bytes(4), bytes((0, 0, 0, 255))), (1, 0, 1))

    def test_counts_and_hashes_reset_and_include_the_tail(self):
        original = bytes(range(12))
        changed = bytes((0, 5, 0, 3, 4, 5, 6, 0)) + original[8:]
        other = original[:8] + bytes((8, 8, 10, 11))
        streams = list(map(io.BytesIO, [original, changed, other]))
        rows = list(replay.blocks(streams, "sky", (1, 1, 3, 1, 2)))
        self.assertEqual([r[1] for r in rows], [2, 3, 2, 3])
        self.assertEqual(
            [r[5:11] for r in rows],
            [
                (0, 2, 2, 2, 4, 1),
                (0, 2, 0, 0, 0, 0),
                (2, 1, 0, 0, 0, 0),
                (2, 1, 1, 1, 1, 0),
            ],
        )
        for row in rows:
            self.assertEqual(len(row), len(replay.COLUMNS))
            for data, digest in zip((original, [changed, other][row[1] - 2]), row[-2:]):
                start, count = row[5:7]
                block = data[start * 4 : (start + count) * 4]
                self.assertEqual(digest, hashlib.sha256(block).hexdigest())

    def test_truncation_or_trailing_data_in_any_player_is_an_error(self):
        for index in (0, 1):
            for count in (0, 7, 9):
                streams = [io.BytesIO(bytes(8)) for _ in range(2)]
                streams[index] = io.BytesIO(bytes(count))
                with (
                    self.subTest(index=index, count=count),
                    self.assertRaisesRegex(ValueError, f"player {index + 1}"),
                ):
                    list(replay.blocks(streams, "sky", (1, 1, 1, 2, 2)))

    def test_recording_must_also_exit_successfully(self):
        with (
            self.assertRaisesRegex(ValueError, "Recording failed"),
            replay.recording([sys.executable, "-c", "raise SystemExit(1)"]) as src,
        ):
            self.assertEqual(src.read(), b"")

    @patch.object(subprocess, "check_output")
    def test_every_executable_must_replay_the_same_opening(self, call):
        call.side_effect = [b"shore", b"shore", b"other"]
        with (
            TemporaryDirectory() as tmp,
            self.assertRaisesRegex(ValueError, "disagree"),
        ):
            replay.launch([["one"], ["two"]], "open", True, Path(tmp))
        self.assertIn("--locked", call.call_args_list[0].args[0])
        self.assertIn("--natural", call.call_args_list[0].args[0])
        self.assertEqual(
            call.call_args_list[-1].args[0][:3], ["two", "scene", "--replay"]
        )

    def test_both_cameras_keep_the_complete_flights(self):
        count = 0
        for name in (*replay.IDLE, *replay.EVENINGS):
            _, _, fps, seconds, _ = replay.size(name)
            count += fps * seconds * 2
            if name in replay.IDLE:
                for locked in (True, False):
                    options = replay.launch([], name, locked, None)
                    self.assertIn("--idle", options)
                    self.assertIn("--natural", options)
                    self.assertEqual("--locked" in options, locked)
        self.assertEqual(count, 11760)


if __name__ == "__main__":
    unittest.main()
