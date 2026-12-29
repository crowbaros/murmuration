import csv
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import clip_times


class ClipTimesTest(unittest.TestCase):
    def test_exact_exposures_are_relative_to_the_cut_in_either_camera(self):
        pictures = clip_times.expected()
        self.assertEqual(len(pictures), 1800)
        for film in clip_times.last_bird():
            later, earlier, other = clip_times.views(film)
            self.assertEqual(
                [row[2] for row in (later, earlier, other)], [181, 179, 180]
            )
            self.assertEqual(later[1], earlier[1])
            self.assertEqual(later[1].fixed, film.name == "Shore")
            self.assertNotEqual(later[1].fixed, other[1].fixed)
            (cut,) = film.cuts
            self.assertEqual(cut.first + later[2], 24491)
            self.assertEqual(later[1].shot_key(1), other[1].shot_key(1))

    def test_checks_each_picture_against_its_camera_in_the_continuous_flight(self):
        film, _ = clip_times.last_bird()
        data = {("Moving", 181): b"a", ("Moving", 179): b"b", ("Shore", 180): b"c"}
        expected = {k: hashlib.sha256(v).hexdigest() for k, v in data.items()}

        def check(pictures):
            with (
                patch("clip_times.probe_file"),
                patch("clip_times.verify_timeline") as verify,
                patch("subprocess.check_output", side_effect=pictures),
            ):
                clip_times.verify(Path("trial"), film, expected)
                self.assertEqual(verify.call_args.args[1:], (12, [], (1920, 1080)))

        check(list(data.values()))
        for bad in ([b"x", b"b", b"c"], [b"a", b"x", b"c"], [b"a", b"b", b"x"]):
            with self.assertRaisesRegex(ValueError, "Picture differs"):
                check(bad)

    def test_alternate_methods_and_check_both_cameras_throughout(self):
        def take(player, pack, target, film, keep):
            return [
                {"step": step, "ready_ms": 100, "waiting_kib": 1, "sha256": "sample"}
                for step in ("clip", "later", "earlier", "other")
            ]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            player, pack = root / "player", root / "pack"
            player.write_bytes(b"program")
            pack.write_bytes(b"content")
            with (
                patch("clip_times.take", take),
                patch("clip_times.verify") as verify,
                patch("builtins.print"),
            ):
                target = root / "result"
                clip_times.compare(player, pack, target, 2)
                self.assertEqual(verify.call_count, 8)
                with (target / "timings.csv").open() as file:
                    rows = list(csv.DictReader(file))
                self.assertEqual(len(rows), 32)
                self.assertEqual(
                    [(r["camera"], r["method"]) for r in rows if r["step"] == "later"],
                    [
                        ("Moving", "fresh"),
                        ("Moving", "held"),
                        ("Shore", "held"),
                        ("Shore", "fresh"),
                        ("Moving", "held"),
                        ("Moving", "fresh"),
                        ("Shore", "fresh"),
                        ("Shore", "held"),
                    ],
                )
                with self.assertRaises(FileExistsError):
                    clip_times.compare(player, pack, target, 1)
                with self.assertRaises(ValueError):
                    clip_times.compare(player, pack, root / "empty", 0)
