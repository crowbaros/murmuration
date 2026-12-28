"""Exercise both reference recordings without a GPU or a saved flight."""

import io
import unittest
from contextlib import nullcontext
from unittest.mock import patch

import check_guide as guide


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
