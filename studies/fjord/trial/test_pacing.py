import csv
import json
import tempfile
import unittest
from pathlib import Path

from screening.pacing import attach, peaks
from windows import review


class Pacing(unittest.TestCase):
    def test_discard_lengthens_the_gap_and_the_recorded_frame_uses_world_time(self):
        answers = [
            (614.02, 5_000_000),
            (614.04, 21_000_000),
            (614.05, None),
            (614.06, 61_000_000),
            (614.28, 80_000_000),
            (614.77, 110_000_000),
            (615.05, 300_000_000),
        ]
        graph = peaks(answers, 614, 60)
        self.assertEqual(graph["intervals"], 4)
        self.assertEqual(graph["bars"], [[4, 40], [17, 19], None, [46, 30]])
        self.assertEqual(graph["over"], 2)
        self.assertAlmostEqual(graph["p99"], 39.7)

    def test_exclude_a_gap_beginning_outside_the_film(self):
        data = [(689.9, 0), (690, 800_000_000), (690.168, 818_000_000)]
        self.assertEqual(peaks(data, 690, 11)["bars"], [[10, 18]])
        with self.assertRaises(ValueError):
            peaks(data, 940, 120)

    def trial(self, root, at=0, tick=16_800_000):
        data = {"pack": "fjord", "warmup": 1, "seconds": 1, "hz": 60, "runs": []}
        mode = {
            "current_mode": {"width": 3840, "height": 2160, "refresh": 60000},
            "scale": 1,
        }
        for engine in ("native", "godot"):
            take = root / ("encounter-uhd-" + engine)
            folder = take / "samples"
            folder.mkdir(parents=True)
            (take / "runtime.log").write_text("pipelines=27\nexit pipelines=27\n")
            table = folder / "windows.csv"
            stamps = folder / "feedback.csv"
            with table.open("w") as client, stamps.open("w") as compositor:
                a = csv.writer(client)
                b = csv.writer(compositor)
                a.writerow(
                    [
                        "panel",
                        "frame",
                        "submission",
                        "world_s",
                        "elapsed_ms",
                        "interval_ms",
                        "width",
                        "height",
                        "paths",
                        "detail",
                    ]
                )
                b.writerow(
                    [
                        "panel",
                        "frame",
                        "submission",
                        "status",
                        "relative_ns",
                        "refresh_ns",
                        "flags",
                    ]
                )
                for i in range(121):
                    a.writerow(
                        [
                            0,
                            i,
                            i,
                            691 + at + i / 60,
                            i * 1000 / 60,
                            1000 / 60,
                            3840,
                            2160,
                            100,
                            "Full",
                        ]
                    )
                    b.writerow([0, i, i, "presented", i * tick, 0, 0])
            (panel,) = review(table, [mode], 60, 1, 1, stamps)
            data["runs"].append(
                {
                    "engine": engine,
                    "size": "uhd",
                    "cue": "encounter",
                    "pipelines": 27,
                    "panel": panel,
                }
            )
        return data

    def test_warmup_ends_at_the_start_of_the_film(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = self.trial(root, at=-1)
            summary = root / "summary.json"
            film = {
                "id": "encounter",
                "cue": "encounter",
                "moment": 691,
                "at": 0,
                "frames": 60,
                "versions": {"native": {}, "godot": {}},
            }
            summary.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                attach([film], root, "fjord")
            data["at"] = -1
            summary.write_text(json.dumps(data))
            attach([film], root, "fjord")
            self.assertEqual(film["pacing"]["native"]["bars"][0], [1, 16.8])

    def test_repeats_keep_their_own_peaks_and_require_matching_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            roots = [Path(tmp) / name for name in ["one", "two"]]
            film = {
                "id": "encounter",
                "cue": "encounter",
                "moment": 691,
                "at": 0,
                "frames": 120,
                "versions": {"native": {}, "godot": {}},
            }
            for i, root in enumerate(roots):
                data = self.trial(root, tick=16_800_000 + 100_000 * i)
                data.update(
                    native="build", godot="engine", bridge="abc", project="data"
                )
                (root / "summary.json").write_text(json.dumps(data))
            attach([film], roots[0], "fjord", repeats=roots[1:])
            self.assertEqual(film["pacing"]["native"]["p99"], 16.8)
            self.assertEqual(film["repeats"][0]["pacing"]["native"]["p99"], 16.9)
            self.assertEqual(film["measured"], 1)
            self.assertEqual(film["repeats"][0]["seconds"], 1)
            with self.assertRaises(ValueError):
                attach([film], roots[0], "fjord", repeats=roots)
            for key, value in [
                ("native", "b"),
                ("bridge", "c"),
                ("project", "d"),
                ("warmup", 2),
                ("runs", data["runs"][:1]),
            ]:
                with self.subTest(field=key), self.assertRaises(ValueError):
                    (roots[1] / "summary.json").write_text(
                        json.dumps({**data, key: value})
                    )
                    attach([film], roots[0], "fjord", repeats=roots[1:])
            self.assertEqual(film["repeats"][0]["pacing"]["native"]["p99"], 16.9)
            attach([film], roots[0], "fjord")
            self.assertNotIn("repeats", film)

    def test_only_attach_matching_recomputed_4k_presentations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = self.trial(root)
            summary = root / "summary.json"
            summary.write_text(json.dumps(data))
            film = {
                "id": "encounter",
                "cue": "encounter",
                "moment": 691,
                "at": 0,
                "frames": 2304,
                "versions": {"native": {}, "godot": {}},
            }
            other = {**film, "id": "watch"}
            attach([film, other], root, "fjord")
            self.assertNotIn("pacing", other)
            for engine in ("native", "godot"):
                graph = film["pacing"][engine]
                self.assertEqual(graph["intervals"], 59)
                self.assertEqual(graph["bars"][:4], [None] * 4)
                self.assertEqual(graph["bars"][4], [61, 16.8])
            with self.assertRaises(ValueError):
                attach([film], root, "another")
            with self.assertRaises(ValueError):
                attach([{**film, "moment": 700}], root, "fjord")
            data["runs"][0]["panel"]["presentation"]["discarded"] = 1
            summary.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                attach([film], root, "fjord")
