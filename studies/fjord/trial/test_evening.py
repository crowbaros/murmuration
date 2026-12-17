import json
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from builds import sha
from screening import evening, witness


class Evening(unittest.TestCase):
    def test_only_the_matching_part_of_each_film_opens_in_the_other_player(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for programme in ("answer", "answer-desk", "leviathan", "evening"):
                self.assertEqual(witness.paired_takes(root, programme), [])
            (root / "One Evening.html").touch()
            for programme in ("answer", "answer-desk", "leviathan"):
                title, (scene,) = witness.PROGRAMMES[programme]
                (root / (title + ".html")).touch()
                pairs = witness.paired_takes(root, programme)
                self.assertEqual(len(pairs), 1 if scene.key == "leviathan" else 2)
                for pair in pairs:
                    visit = next(v for v in evening.VISITS if v.name == pair["visit"])
                    self.assertEqual(pair["page"], "One Evening.html")
                    self.assertEqual(pair["film"], scene.key)
                    self.assertEqual(pair["desk"], bool(scene.panels))
                    self.assertGreaterEqual(pair["first"], 0)
                    self.assertLessEqual(pair["stop"], scene.frames)
                    for fixed in (False, True):
                        shot = visit.shot(fixed)
                        self.assertEqual(pair["stop"] - pair["first"], shot["frames"])
                        self.assertAlmostEqual(
                            scene.start + pair["first"] / scene.rate, shot["at"]
                        )
            back = witness.paired_takes(root, "evening")
            self.assertEqual(len(back), 5)
            self.assertEqual(
                {r["visit"] for r in back}, {"arrival", "answer", "breach"}
            )
            self.assertEqual(sum(r["desk"] for r in back), 2)
            for r in back:
                self.assertTrue((root / r["page"]).is_file())
            self.assertEqual(witness.paired_takes(root, "stillness"), [])

    def test_each_camera_keeps_the_instant_in_all_three_players(self):
        programme = witness.answer()
        stems = set()
        for visit in evening.VISITS:
            for view in programme.cameras:
                shot = visit.shot(view.fixed)
                self.assertEqual(shot["frames"], 1440)
                self.assertEqual(shot["fps"], 60)
                self.assertEqual(shot["cue"], view.cue)
                self.assertEqual(shot["locked"], view.fixed)
                self.assertEqual((shot["width"], shot["height"]), programme.size)
                self.assertAlmostEqual(
                    shot["at"] + 12, programme.start + visit.frame / programme.rate
                )
                self.assertNotIn("exposures", shot)
                self.assertNotIn("shutter", shot)
                self.assertNotIn("sampling", shot)
                for player in evening.PLAYERS:
                    stems.add(visit.stem(player, view.fixed))
        self.assertEqual(len(stems), 24)
        self.assertEqual([v.frame for v in evening.VISITS], [1104, 7989, 32408, 43362])

    def test_images_mark_the_gaze_and_breach_at_the_same_frame(self):
        for visit in evening.VISITS:
            frames = [n for n, _ in visit.marks]
            self.assertEqual(len(set(frames)), 5)
            self.assertEqual(frames, sorted(frames))
            self.assertEqual((frames[0], frames[2]), (0, 720))
            self.assertLess(frames[-1], visit.shot(False)["frames"])
        arrival, answer, still, breach = evening.VISITS
        self.assertEqual(dict(arrival.marks)[226], "Touchdown")
        self.assertEqual(dict(answer.marks)[801], "Blink")
        self.assertEqual(dict(still.marks)[720], "Alone")
        self.assertEqual(breach.marks, witness.leviathan().cameras[0].marks)

    def test_frame_checks_reject_a_repeat_a_long_gap_or_a_different_take(self):
        reports = [
            {"identical": 0, "max_gop_frames": 60, "peak_pair": value}
            for value in ("", 0.15, 0.12)
        ]
        evening.check(reports)
        for bad in (
            dict(reports[-1], identical=1),
            dict(reports[-1], max_gop_frames=61),
            dict(reports[-1], peak_pair=3),
        ):
            with self.assertRaises(ValueError):
                evening.check([*reports[:-1], bad])

    def test_builds_for_each_player_keep_the_expected_bridge_and_project(self):
        builds = {
            "native": "n",
            "godot": "g",
            "bridge": "gb",
            "project": "gp",
            "unreal": {"executable": "u", "bridge": "ub", "project": "up"},
        }
        self.assertEqual(evening.identity(builds, "unreal"), builds["unreal"])
        self.assertEqual(
            evening.identity(builds, "godot"),
            {"executable": "g", "bridge": "gb", "project": "gp"},
        )
        self.assertEqual(evening.identity(builds, "native"), {"executable": "n"})

    @unittest.skipUnless(shutil.which("ffmpeg"), "Needs FFmpeg")
    def test_marked_pictures_come_from_the_selected_decoded_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("thumbs", "stills"):
                (root / folder).mkdir()
            movie = root / "bank.y4m"
            size = 72, 30
            pixels = size[0] * size[1]
            codes = (16, 45, 80, 105, 150, 170, 235)
            movie.write_bytes(
                b"YUV4MPEG2 W72 H30 F60:1 Ip A1:1 C420jpeg XCOLORRANGE=LIMITED\n"
                + b"".join(
                    b"FRAME\n" + bytes([code]) * pixels + bytes([128]) * (pixels // 2)
                    for code in codes
                )
            )
            marks = ((0, "First"), (3, "Turn"), (6, "Last"))
            with patch.object(evening, "EVENING", replace(evening.EVENING, size=size)):
                images = evening.stills(root, movie, marks)
                for image, (n, label) in zip(images, marks, strict=True):
                    self.assertEqual((image["n"], image["name"]), (n, label))
                    path = root / image["full"]
                    self.assertEqual(sha(path), image["sha256"])
                    with Image.open(path) as f:
                        expected = round((codes[n] - 16) * 255 / 219)
                        self.assertLessEqual(abs(f.getpixel((2, 2))[0] - expected), 2)
                (root / images[0]["full"]).write_bytes(b"damaged")
                with self.assertRaisesRegex(ValueError, "Different picture"):
                    evening.stills(root, movie, marks)

    def test_the_comparison_refuses_a_recording_with_another_camera(self):
        visit = evening.VISITS[0]
        expected = {"pack": "sky", "native": "player"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "films").mkdir()
            movie = root / "films" / (visit.stem("native", False) + ".mp4")
            movie.touch()
            movie.with_suffix(".json").write_text(
                json.dumps(
                    {
                        "engine": "native",
                        "pack": "sky",
                        "executable": "player",
                        "codec": "libx264",
                        "shot": visit.shot(True),
                        "bytes": 0,
                        "sha256": sha(movie),
                    }
                )
            )
            with self.assertRaisesRegex(ValueError, "differs from its recording"):
                evening.angle(
                    root, visit, evening.EVENING.cameras[0], expected, "libx264"
                )
