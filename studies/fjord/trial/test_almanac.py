import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from screening import almanac
from shots import SUNSET


class Almanac(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.score = almanac.calendar()

    def test_finds_the_sunset_and_the_other_natural_pairs(self):
        score = self.score
        self.assertEqual(score["anchors"], 151826)
        self.assertEqual(score["visits"], 672)
        self.assertEqual(score["motifs"]["awakening"], 1631)
        self.assertEqual(len(score["pairs"]), 10)
        self.assertEqual(score["windows"], score["anchors"] - 5)
        self.assertEqual(score["distinct"], score["windows"])
        self.assertLess(score["patterns"], score["windows"])
        first = score["pairs"][0]
        self.assertEqual(first["start"], SUNSET)
        self.assertEqual(first["index"], 8716)
        self.assertEqual(first["answer"], SUNSET * 60 + 7989)
        self.assertLessEqual(first["first"], SUNSET * 60 + 1104)
        self.assertGreaterEqual(first["last"], SUNSET * 60 + 1104)
        self.assertEqual(sum(score["motifs"].values()), score["anchors"])

    def test_shore_and_flight_share_all_three_world_times(self):
        seen = set()
        previous = 0
        for pair in self.score["pairs"]:
            self.assertGreater(pair["start"], previous)
            self.assertLess(pair["start"] * 60, pair["first"])
            self.assertLess(pair["last"], pair["middle"])
            self.assertLess(pair["middle"], pair["answer"])
            self.assertEqual(pair["look"], (pair["last"] + pair["first"] + 1) // 2)
            previous = pair["answer"] / 60
            for mark in almanac.MARKS:
                for fixed in (False, True):
                    name, request = almanac.still(pair, mark, fixed)
                    self.assertNotIn(name, seen)
                    seen.add(name)
                    self.assertEqual(request["moment"], 0)
                    self.assertEqual(request["at"], pair[mark] / 60)
                    self.assertEqual(request["locked"], fixed)
                    self.assertEqual(request["cue"], "lookout" if fixed else "answer")
        self.assertEqual(len(seen), 60)

    def test_assembly_rejects_a_changed_clock_picture_or_build(self):
        record = dict(self.score, pairs=self.score["pairs"][:1])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary, pack = root / "binary", root / "pack"
            binary.write_bytes(b"executable")
            pack.write_bytes(b"landscape")
            with (
                patch.object(almanac, "SIZE", (96, 40)),
                patch.object(almanac, "draw", side_effect=self.paint) as render,
            ):
                almanac.make(root, record, binary, pack)
                self.assertEqual(render.call_count, 6)
                html = (root / "The Almanac.html").read_text()
                self.assertNotIn("__VIEWS__", html)
                self.assertIn("1810528", html)
                almanac.make(root, record, binary, pack, assemble=True)
                self.assertEqual(render.call_count, 6)
                with self.assertRaises(ValueError):
                    almanac.make(
                        root, dict(record, visits=671), binary, pack, assemble=True
                    )
                binary.write_bytes(b"another player")
                with self.assertRaises(ValueError):
                    almanac.make(root, record, binary, pack, assemble=True)
                binary.write_bytes(b"executable")
                location = root / "almanac"
                index = json.loads((location / "index.json").read_text())
                self.assertEqual(len(index["pictures"]), 6)
                path = next(location.glob("*.png"))
                path.write_bytes(b"wrong")
                with self.assertRaises(ValueError):
                    almanac.make(root, record, binary, pack, assemble=True)

    @staticmethod
    def paint(binary, pack, request, target):
        Image.new("RGB", almanac.SIZE, (9, 18, 25)).save(target)
