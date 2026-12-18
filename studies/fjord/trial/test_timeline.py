import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from screening import timeline as t


class Visit(unittest.TestCase):
    def test_matching_films_share_the_visit_clock(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(t.films(root), [])
            for key in (
                "long-return",
                "long-return-4k",
                "stillness",
                "stillness-portrait",
            ):
                title, _ = t.witness.PROGRAMMES[key]
                (root / (title + ".html")).touch()
            films = t.films(root)
            self.assertEqual([f["start"] for f in films], [0, 0, 66631, 66631])
            self.assertEqual([f["frames"] for f in films], [10800, 10800, 1440, 1440])
            for film in films:
                self.assertTrue((root / film["file"]).is_file())
                self.assertEqual(film["chapters"][1], "open")
                first = "still" if film["start"] else "return"
                self.assertEqual(film["chapters"][0], first)
            (root / "The Stillness.html").unlink()
            self.assertEqual(t.films(root), films[:2] + films[3:])

    def test_each_midpoint_and_mark_has_a_description_on_both_flights(self):
        text = t.descriptions()
        self.assertEqual(len(text), 127)
        for n in t.MARKS + t.STEPS:
            self.assertTrue(all(text[n][i][j] for i in (0, 1) for j in (0, 1)))
        self.assertEqual(text[t.STEPS[0]][0], text[t.STEPS[0]][1])
        self.assertEqual(text[t.MARKS[1]][0][0], "The Great Crow")
        self.assertEqual(text[t.MARKS[1]][1][0], "Over the ridge")
        self.assertEqual(text[t.MARKS[-1]][0][0], "The Stillness")

    def test_cards_rejoin_the_atlas_and_honour_natural_and_shore(self):
        for scene in t.SCENES:
            for n in t.STEPS:
                shot = t.panorama(scene, n)
                self.assertEqual(shot["frames"], 1)
                self.assertEqual(
                    shot["panels"], [[0, 0, 3840, 2160], [3840, 0, 3840, 2160]]
                )
                self.assertEqual(shot["portrait_area"], shot["panels"][0])
                self.assertNotIn("sampling", shot)
                self.assertNotIn("exposures", shot)
                self.assertEqual(shot["at"], 267 + n / 60)
                self.assertEqual(bool(shot.get("natural")), scene.natural)
            for n in t.MARKS + t.STEPS:
                moving, shore = t.links(scene, n)
                time = 267 + n / 60 - (12 if n in t.MARKS else 0)
                for route in (moving, shore):
                    query = route.split("#")[1].split("&")
                    self.assertEqual("natural" in query, scene.natural)
                    self.assertAlmostEqual(
                        float(next(k[5:] for k in query if k.startswith("from="))), time
                    )
                    self.assertIn(
                        "portrait=0,0,1920,1080"
                        if n in t.MARKS
                        else "portrait=0,0,3840,2160",
                        query,
                    )
                self.assertNotIn("locked", moving)
                self.assertIn("lookout&seed=9801&moment=0", shore)
                self.assertIn("&locked", shore)

    def trial(self):
        def screen(x):
            return {
                "mode": {
                    "current_mode": {"width": 3840, "height": 2160, "refresh": 60000},
                    "scale": 1.0,
                    "transform": "normal",
                    "rect": {"x": x, "y": 0, "width": 3840, "height": 2160},
                },
                "first_world_s": 267.1,
                "last_world_s": 1467.1,
                "presentation": {"average_fps": 60.0, "presented": 72000},
            }

        panel = {
            "panels": [screen(0), screen(3840)],
            "cap": 60,
            "extra": ["--adaptive"],
            "sensors": {
                "samples": 1200,
                "watts": {"mean": 100},
                "estimated_delta_wh": 20,
            },
            "ambient": {"samples": 60, "watts": {"mean": 40}},
        }
        return {
            "seconds": 1200,
            "warmup": 60,
            "layouts": {"pair": panel},
            "flight": ["--moment", "207.0"],
            "executable": "test-player",
            "pack": "test-pack",
        }

    def values(self):
        return [
            {
                "begin_s": i * 10,
                "end_s": i * 10 + 10,
                "mean_w": 100,
                "samples": 10,
                "different_pct": 25 if i == 119 else 0,
                "same_ns": 7_125_000_000 if i == 119 else 10_000_000_000,
                "common_ns": 9_500_000_000 if i == 119 else 10_000_000_000,
                "peak_ms": 18,
                "left_intervals": 599 if i == 0 else 600,
                "right_intervals": 599 if i == 119 else 600,
            }
            for i in range(120)
        ]

    def test_agreement_is_time_weighted_and_bound_to_the_trial(self):
        with (
            TemporaryDirectory() as directory,
            patch("screening.timeline.trace", return_value=self.values()) as raw,
        ):
            folder = Path(directory)
            log = folder / "summary.json"
            source = self.trial()
            log.write_text(json.dumps(source))

            def report():
                return t.readings(folder, t.SCENES[0], 60, "test-player", "test-pack")

            report_data, steps = report()
            self.assertEqual(len(steps), 120)
            self.assertEqual(report_data["trace"][-1], [100, 25, 18])
            self.assertAlmostEqual(report_data["same"], 100 * (1190 + 7.125) / 1199.5)
            for field, value in [
                ("warmup", 12),
                ("seconds", 300),
                ("flight", ["--moment", "207.0", "--natural"]),
                ("pack", "different"),
            ]:
                log.write_text(json.dumps({**source, field: value}))
                with self.assertRaises(ValueError):
                    report()
            log.write_text(json.dumps(source))
            raw.return_value[-1]["left_intervals"] -= 1
            with self.assertRaisesRegex(ValueError, "count"):
                report()

    def test_mismatched_display_and_missing_reading_are_rejected(self):
        with (
            TemporaryDirectory() as directory,
            patch("screening.timeline.trace", return_value=self.values()) as raw,
        ):
            folder = Path(directory)
            data = self.trial()

            def report():
                (folder / "summary.json").write_text(json.dumps(data))
                return t.readings(folder, t.SCENES[0], 60, "test-player", "test-pack")

            panel = data["layouts"]["pair"]
            with self.assertRaises(ValueError):
                panel["cap"] = 30
                report()
            panel["cap"] = 60
            with self.assertRaises(ValueError):
                panel["panels"][0]["mode"]["current_mode"]["width"] = 2560
                report()
            data = self.trial()
            raw.return_value.pop()
            with self.assertRaises(ValueError):
                report()

    def test_adjacent_panels_and_plausible_readings_required(self):
        with (
            TemporaryDirectory() as directory,
            patch("screening.timeline.trace", return_value=self.values()),
        ):
            folder = Path(directory)
            for fields, value in (
                (("panels", 1, "mode", "rect", "x"), 4200),
                (("panels", 0, "mode", "scale"), 1.25),
                (("panels", 1, "presentation", "average_fps"), float("nan")),
                (("panels", 1, "last_world_s"), float("nan")),
                (("sensors", "estimated_delta_wh"), 80),
                (("ambient", "watts", "mean"), -50),
            ):
                with self.subTest(fields=fields):
                    data = self.trial()
                    target = data["layouts"]["pair"]
                    for key in fields[:-1]:
                        target = target[key]
                    target[fields[-1]] = value
                    (folder / "summary.json").write_text(json.dumps(data))
                    with self.assertRaises(ValueError):
                        t.readings(folder, t.SCENES[0], 60, "test-player", "test-pack")

    def test_cache_requires_matching_picture_plan_and_renderer(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "stills/visit"
            folder.mkdir(parents=True)
            args = SimpleNamespace(output=root)
            build = {"binary": "player", "pack": "pack"}
            frame = t.STEPS[0]
            shot = t.panorama(t.VISIT, frame)
            png = folder / "inlet-0005.png"
            png.write_bytes(b"first")
            proof = {**build, "shot": shot, "sha256": t.sha(png)}
            with self.assertRaisesRegex(ValueError, "Unrecognised"):
                t.render(args, t.VISIT, frame, build)
            receipt = png.with_suffix(".json")
            for key, value in (
                ("binary", "other"),
                ("pack", "other"),
                ("shot", dict(shot, at=99)),
            ):
                receipt.write_text(json.dumps({**proof, key: value}))
                with self.assertRaisesRegex(ValueError, "Unrecognised"):
                    t.render(args, t.VISIT, frame, build)
            receipt.write_text(json.dumps(proof))
            self.assertEqual(t.render(args, t.VISIT, frame, build), png)
            png.write_bytes(b"second")
            with self.assertRaisesRegex(ValueError, "Unrecognised"):
                t.render(args, t.VISIT, frame, build)

    def test_source_recording_must_exist_and_match_its_own_proof(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("films", "checks", "stills"):
                (root / name).mkdir()
            scene = t.VISIT
            camera = scene.cameras[0]
            build = {"binary": "player", "pack": "pack"}
            movie = root / "films" / (camera.name + ".mp4")
            movie.write_bytes(b"good")
            record = {
                "engine": "native",
                "executable": "player",
                "pack": "pack",
                "shot": scene.shot(camera),
                "bytes": 4,
                "sha256": t.sha(movie),
            }
            movie.with_suffix(".json").write_text(json.dumps(record))
            proof = {"sha256": t.sha(movie), "parts": {}, "later": {}}
            for n in t.MARKS:
                png = root / "stills" / f"{camera.name}-{n}.png"
                png.write_bytes(str(n).encode())
                if n < scene.frames:
                    proof["parts"][str(n)] = [0, 0, t.sha(png)]
                else:
                    proof["later"][str(n)] = t.sha(png)
            (root / "checks" / (camera.name + ".json")).write_text(json.dumps(proof))
            self.assertEqual(tuple(t.originals(root, scene, build)), t.MARKS)
            movie.write_bytes(b"oops")
            with self.assertRaisesRegex(ValueError, "recording"):
                t.originals(root, scene, build)
            movie.unlink()
            with self.assertRaisesRegex(ValueError, "recording"):
                t.originals(root, scene, build)

    def test_a_failed_visit_stops_before_rendering_either_sky(self):
        with (
            TemporaryDirectory() as directory,
            patch("screening.timeline.originals", return_value={}),
            patch(
                "screening.timeline.readings",
                side_effect=[({}, [])] * 3 + [ValueError("fourth visit")],
            ),
            patch(
                "screening.timeline.render", side_effect=AssertionError("early render")
            ),
        ):
            root = Path(directory)
            file = root / "The Long Return.html"
            file.touch()
            args = SimpleNamespace(output=root, binary=file, pack=file, runs=root)
            with self.assertRaisesRegex(ValueError, "fourth visit"):
                t.assemble(args)

    def test_missing_gallery_and_wrong_sized_still(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / "visit.png"
            Image.new("RGB", (32, 9)).save(file)
            with self.assertRaisesRegex(ValueError, "panorama first"):
                t.assemble(SimpleNamespace(output=root, binary=file, pack=file))
            for frame in (t.STEPS[0], t.MARKS[0]):
                with self.assertRaisesRegex(ValueError, "size"):
                    t.picture(root, t.VISIT, frame, t.descriptions(), file)
