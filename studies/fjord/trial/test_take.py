import csv
import hashlib
import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import take

# Stands in for the player. Each picture is one flat colour. The scene file sets the first.
PLAYER = """#!/usr/bin/env python3
import sys
from pathlib import Path
args = sys.argv[1:]
get = lambda name: args[args.index(name) + 1]
size = get("--panel-size" if "--panel-size" in args else "--size")
width, height = map(int, size.split("x"))
swap = Path(__file__).with_name("swap")
if swap.exists():
    swap.replace(__file__)
first = int(Path(get("--replay")).read_text()) if "--replay" in args else 0
extra = Path(__file__).with_name("extra")
if "--stats" in args:
    print("adapter=Test card", file=sys.stderr)
count = int(get("--frames")) + (int(extra.read_text()) if extra.exists() else 0)
for i in range(count):
    sys.stdout.buffer.write(bytes([first + i, 0, 0, 255]) * width * height)
"""
OPTIONS = ["--size", "16x16", "--fps", "30", "--frames", "4"]


def picture(value):
    return bytes([value, 0, 0, 255]) * 256


class TakeTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.player, self.pack = self.root / "player", self.root / "pack"
        self.player.write_text(PLAYER)
        self.player.chmod(0o700)
        self.pack.write_bytes(b"pack")
        self.folder = self.root / "take"

    def record(self, *options):
        return take.record(self.player, self.pack, self.folder, [*OPTIONS, *options])

    def replay(self):
        return list(take.replay(self.player, self.pack, self.folder))

    def test_a_take_keeps_a_film_and_checksums_but_no_raw_pictures(self):
        recipe = self.record()
        self.assertEqual(
            {path.name for path in self.folder.iterdir()},
            {"film.mp4", "frames.csv", "player.log", "take.json"},
        )
        expected = [picture(i) for i in range(4)]
        with (self.folder / "frames.csv").open() as table:
            self.assertEqual(
                [row["sha256"] for row in csv.DictReader(table)],
                [hashlib.sha256(p).hexdigest() for p in expected],
            )
        self.assertEqual(
            recipe["sha256"], hashlib.sha256(b"".join(expected)).hexdigest()
        )
        frames = subprocess.check_output(
            ["ffprobe", "-v", "error", "-count_frames", "-show_entries"]
            + ["stream=nb_read_frames", "-of", "csv=p=0", self.folder / "film.mp4"]
        )
        self.assertEqual(frames.strip(), b"4")
        self.assertIn("Test card", (self.folder / "player.log").read_text())
        self.assertEqual(self.replay(), expected)

    def test_the_scene_travels_with_the_take(self):
        scene = self.root / "opening.json"
        scene.write_text("7")
        self.record(f"--replay={scene}")
        scene.unlink()
        moved = self.folder.rename(self.root / "moved")
        self.assertNotIn(str(self.root), (moved / "take.json").read_text())
        frames = list(take.replay(self.player, self.pack, moved))
        self.assertEqual(frames, [picture(i) for i in range(7, 11)])

    def test_a_changed_picture_stops_the_replay_before_it_is_used(self):
        self.record()
        table = self.folder / "frames.csv"
        digest = hashlib.sha256(picture(2)).hexdigest()
        table.write_text(table.read_text().replace(digest, "0" * 64))
        seen = []
        with self.assertRaisesRegex(ValueError, "Frame 2 differs"):
            seen.extend(take.replay(self.player, self.pack, self.folder))
        self.assertEqual(seen, [picture(0), picture(1)])

    def test_another_player_or_pack_or_missing_checksums_are_refused(self):
        self.record()
        self.pack.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "different pack"):
            self.replay()
        self.pack.write_bytes(b"pack")
        self.player.write_text(PLAYER + "\n")
        with self.assertRaisesRegex(ValueError, "different player"):
            self.replay()
        self.player.write_text(PLAYER)
        table = self.folder / "frames.csv"
        table.write_text("".join(table.read_text().splitlines(True)[:-1]))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.replay()

    def test_a_short_or_long_recording_leaves_nothing_behind(self):
        for extra, message in (("-1", "ended at frame 3"), ("1", "longer")):
            (self.root / "extra").write_text(extra)
            with (
                redirect_stderr(io.StringIO()),
                self.assertRaisesRegex(ValueError, message),
            ):
                self.record()
            self.assertFalse(self.folder.exists())

    def test_the_reason_a_player_gives_survives_the_cleanup(self):
        self.player.write_text(
            "#!/usr/bin/env python3\nimport sys\nsys.exit('unknown flight')\n"
        )
        with (
            redirect_stderr(io.StringIO()) as errors,
            self.assertRaisesRegex(ValueError, "ended at frame 0"),
        ):
            self.record()
        self.assertIn("unknown flight", errors.getvalue())
        self.assertFalse(self.folder.exists())

    def test_a_closed_error_stream_does_not_keep_a_partial_take(self):
        (self.root / "extra").write_text("-1")
        with (
            patch.object(sys, "stderr") as errors,
            self.assertRaises(BrokenPipeError),
        ):
            errors.write.side_effect = BrokenPipeError
            self.record()
        self.assertFalse(self.folder.exists())

    def test_a_rebuilt_player_does_not_take_credit_for_the_pictures(self):
        original = take.sha(self.player)
        swap = self.root / "swap"
        swap.write_text(PLAYER + "\n")
        swap.chmod(0o700)
        self.assertEqual(self.record()["player"], original)
        self.assertNotEqual(take.sha(self.player), original)

    def test_a_single_panel_sets_the_shape_of_the_film(self):
        recipe = self.record("--panels", "8x16+0+0", "--panel-size", "8x32")
        self.assertEqual((recipe["width"], recipe["height"]), (8, 32))
        self.assertEqual(len(self.replay()), 4)

    def test_options_that_cannot_be_repeated_are_refused(self):
        for options in (
            ["--state", "visits"],
            ["--mp4=film.mp4"],
            ["--pack", "other"],
            ["--output", "still.png"],
            ["--sky", "local", "--moment", "0"],
            ["--sky", "fjord"],
            ["--frames", "8"],
        ):
            with self.subTest(options), self.assertRaises(ValueError):
                self.record(*options)
            self.assertFalse(self.folder.exists())

    def test_an_existing_folder_is_left_alone(self):
        self.folder.mkdir()
        (self.folder / "note").write_text("keep")
        with self.assertRaises(FileExistsError):
            self.record()
        self.assertEqual((self.folder / "note").read_text(), "keep")

    def test_the_command_line_takes_player_options_after_a_separator(self):
        files = list(map(str, (self.player, self.pack, self.folder)))
        with redirect_stdout(io.StringIO()) as out:
            take.main(["record", *files, "--", *OPTIONS])
        saved = json.loads((self.folder / "take.json").read_text())
        self.assertIn(saved["sha256"], out.getvalue())
        result = subprocess.run(
            [sys.executable, "-B", take.__file__, "replay", *files],
            capture_output=True,
            check=True,
        )
        self.assertEqual(hashlib.sha256(result.stdout).hexdigest(), saved["sha256"])
        self.assertIn(b"All 4 frames match", result.stderr)


if __name__ == "__main__":
    unittest.main()
