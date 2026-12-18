import hashlib
import io
import json
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from screening import clock


class Clock(unittest.TestCase):
    def test_record_a_later_visit_without_a_cue_or_a_restart_of_world_time(self):
        player = Mock(stdout=io.BytesIO())
        player.wait.return_value = 0
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(clock, "sheet", return_value=b"frame"),
            patch(
                "screening.clock.subprocess.Popen", return_value=nullcontext(player)
            ) as run,
        ):
            clock.record("player", "pack", Path(tmp), ["--natural"], 609680, 15)
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("--moment") + 1], "609680")
        self.assertNotIn("--cue", command)
        self.assertIn("--natural", command)

    def test_returns_use_the_same_pack_and_keep_their_day_on_the_clock(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.multiple(clock, SIZE=(80, 36), SECONDS=15),
        ):
            root = Path(folder)
            binary, pack = root / "player", root / "pack"
            binary.write_bytes(b"renderer")
            pack.write_bytes(b"flight")

            def sample(binary, pack, path, flags, start, seconds):
                self.assertEqual(seconds, 15)
                stamp = io.BytesIO()
                Image.new("RGB", clock.SIZE, (start % 255, len(flags), 0)).save(
                    stamp, "WEBP"
                )
                key = hashlib.sha256(stamp.getvalue()).hexdigest()
                (path / (key + ".webp")).write_bytes(stamp.getvalue())
                return [key]

            with patch.object(clock, "record", side_effect=sample):
                with self.assertRaises(FileNotFoundError):
                    clock.capture(root, binary, pack, "day")
                clock.capture(root, binary, pack)
                clock.capture(root, binary, pack, "week")
                flight = clock.load(root, clock.sha(pack))
                self.assertEqual(set(flight["returns"]), {"week"})
                clock.capture(root, binary, pack, "day")
                with self.assertRaises(FileExistsError):
                    clock.capture(root, binary, pack, "week")
            flight = clock.load(root, clock.sha(pack))
            self.assertEqual(flight["start"], 4880)
            self.assertEqual(flight["returns"]["day"]["start"], 91280)
            self.assertEqual(flight["returns"]["week"]["start"], 609680)
            late = root / "clock/week/index.json"
            valid = json.loads(late.read_text())
            for change in ({"start": 4880}, {"pack": "wrong"}, {"sheets": {}}):
                late.write_text(json.dumps({**valid, **change}))
                with self.assertRaises(ValueError):
                    clock.load(root, clock.sha(pack))

    def test_rejoining_checks_each_camera_against_its_continuous_flight(self):
        visit = {
            "start": 91280,
            "sheets": {
                mode: [f"{mode}-{index}" for index in range(80)] for mode in clock.MODES
            },
        }
        seen = set()

        def sample(binary, pack, path, flags, start, seconds):
            self.assertEqual(seconds, 15)
            self.assertEqual((start - 91280) % 15, 0)
            mode = next(name for name, value in clock.MODES.items() if value == flags)
            page = (start - 91280) // 15
            seen.add((mode, page))
            return [f"{mode}-{page}"]

        with (
            patch.object(clock, "record", side_effect=sample),
            patch.object(clock, "read_visit", return_value=visit) as read,
            patch.object(clock, "sha", return_value="flight"),
        ):
            result = clock.verify(Path("show"), "player", "pack", "day")
            read.assert_called_once_with(Path("show/clock/day"), "flight", 91280)
            self.assertEqual(
                set(seen), {(m, i) for m in clock.MODES for i in (5, 40, 65, 79)}
            )
            self.assertEqual(len(result), 16)
            self.assertTrue(all(row["same_bytes"] for row in result))
            visit["sheets"]["quiet"][40] = "open-40"
            with (
                patch.object(clock, "preview_error", return_value=(1.2, 25, 0.1)),
                self.assertRaisesRegex(ValueError, "quiet"),
            ):
                clock.verify(Path("show"), "player", "pack", "day")

    def test_a_changed_instant_is_not_averaged_away_by_its_neighbours(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.multiple(clock, WIDTH=16, HEIGHT=12, SIZE=(80, 36)),
        ):
            original = Path(tmp) / "original.webp"
            other = Path(tmp) / "other.webp"
            image = Image.new("RGB", clock.SIZE)
            image.save(original, lossless=True)
            image.paste((2, 2, 2), (64, 24, 80, 36))
            image.save(other, lossless=True)
            self.assertEqual(clock.preview_error(original, other), (2, 2, 0))
            image.putpixel((72, 30), (14, 0, 0))
            image.save(other, lossless=True)
            mean, peak, fraction = clock.preview_error(original, other)
            self.assertGreater(mean, 2)
            self.assertEqual(peak, 14)
            self.assertAlmostEqual(fraction, 1 / 192)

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
