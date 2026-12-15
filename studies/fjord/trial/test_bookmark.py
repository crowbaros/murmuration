import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from screening.build import poster
from screening.handoff import BOOKMARKS, difference, still_command
from screening.shots import LIBRARY, RATE
from walls import CASES


class Bookmarks(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "Needs FFmpeg")
    def test_poster_selects_one_frame_and_keeps_neutral_grey(self):
        with tempfile.TemporaryDirectory() as tmp:
            film = Path(tmp) / "test.y4m"
            with film.open("wb") as out:
                out.write(
                    b"YUV4MPEG2 W96 H54 F60:1 Ip A1:1 C420jpeg XCOLORRANGE=LIMITED\n"
                )
                for index in range(121):
                    out.write(b"FRAME\n")
                    out.write(bytes([16 + index]) * (96 * 54))
                    out.write(bytes([128]) * (96 * 27))
            with patch("screening.build.photo", lambda image: image.convert("RGB")):
                for index in (1, 25, 60, 73, 119):
                    with self.subTest(frame=index):
                        image = poster(film, index / RATE)
                        level = round(index * 255 / 219)
                        self.assertEqual(image.getpixel((20, 20)), (level,) * 3)

    def test_handoffs_preserve_the_world_clock_and_canvas(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        films = {film.name: film for film in LIBRARY}
        self.assertEqual(len(set(BOOKMARKS)), len(BOOKMARKS))
        for name, fixed, index in BOOKMARKS:
            film = films[name]
            command = still_command(args, film, fixed, index, "test.png")
            self.assertEqual("--locked" in command, fixed)
            if film.cue:
                self.assertEqual(command[command.index("--cue") + 1], film.cue)
            else:
                self.assertNotIn("--cue", command)
            self.assertEqual(float(command[command.index("--moment") + 1]), film.moment)
            self.assertAlmostEqual(
                float(command[command.index("--at") + 1]), film.start + index / RATE
            )
            self.assertEqual("--panels" in command, bool(film.layout))
            if film.layout:
                (width, height), panels, _, _ = CASES[film.layout]
                self.assertEqual(
                    command[command.index("--size") + 1], f"{width}x{height}"
                )
                self.assertEqual(
                    command[command.index("--panels") + 1].split(","),
                    [f"{w}x{h}+{x}+{y}" for x, y, w, h in panels],
                )
            for bad in (-1, film.frames):
                with self.assertRaises(ValueError):
                    still_command(args, film, fixed, bad, "test.png")

    def test_frame_check_distinguishes_neighbours_and_local_errors(self):
        frame = Image.new("RGB", (80, 40), "white")
        left = Image.new("RGB", (40, 40), "black")
        frame.paste(left)
        crop = [0, 0, 40, 40]
        self.assertEqual(difference(frame, left, crop)["mean"], 0)
        for wrong in ([40, 0, 40, 40], [48, 0, 40, 40], [0, 0, 39, 40], None):
            with self.assertRaises(ValueError):
                difference(frame, left, wrong)
        for noisy in (Image.new("RGB", left.size, (3, 3, 3)), left.copy()):
            noisy.paste((15, 0, 0), (0, 0, 4, 8))
            with self.assertRaises(ValueError):
                difference(frame, noisy, crop)
