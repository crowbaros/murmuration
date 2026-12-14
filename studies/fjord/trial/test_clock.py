import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from screening import clock


class Clock(unittest.TestCase):
    def test_seconds_run_across_each_row_then_down(self):
        with patch.multiple(clock, WIDTH=16, HEIGHT=12, SIZE=(80, 36)):
            frames = [bytes([10 + t * 15] * 3 + [255]) * (32 * 24) for t in range(15)]
            stream = b"".join(frames)
            data = clock.sheet(io.BytesIO(stream))
            with Image.open(io.BytesIO(data)) as tiles:
                self.assertEqual(tiles.size, clock.SIZE)
                for t in range(15):
                    value = tiles.getpixel((8 + t % 5 * 16, 6 + t // 5 * 12))
                    self.assertLessEqual(abs(value[0] - (10 + t * 15)), 3)
            with self.assertRaises(ValueError):
                clock.sheet(io.BytesIO(stream[:-1]))

    def test_matching_clock_requires_the_pack_and_every_instant_and_camera(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(clock, "SIZE", (80, 36)),
        ):
            root = Path(folder)
            path = root / "clock"
            path.mkdir()
            encoded = io.BytesIO()
            Image.new("RGB", clock.SIZE).save(encoded, "WEBP")
            key = hashlib.sha256(encoded.getvalue()).hexdigest()
            sheet = path / (key + ".webp")
            sheet.write_bytes(encoded.getvalue())
            series = [key] * (clock.SECONDS // clock.LENGTH)
            lists = dict.fromkeys(clock.MODES, series)

            def write(**changes):
                index = {
                    "pack": "flight",
                    "start": clock.START,
                    "seconds": clock.SECONDS,
                    "sheets": lists,
                }
                (path / "index.json").write_text(json.dumps({**index, **changes}))

            write()
            data = clock.load(root, "flight")
            self.assertEqual(data["seconds"], 1200)
            self.assertEqual(data["sheets"]["shore"], series)
            for change in (
                {"pack": "unrelated"},
                {"start": 10},
                {"sheets": {"open": series}},
                {"sheets": {**lists, "still": series[:-1]}},
                {"sheets": {**lists, "quiet": ["../wrong", *series[1:]]}},
            ):
                write(**change)
                with self.assertRaises(ValueError):
                    clock.load(root, "flight")
            write()
            sheet.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                clock.load(root, "flight")


if __name__ == "__main__":
    unittest.main()
