import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image

from builds import sha
from screening import capture, witness


class Witness(unittest.TestCase):
    def test_all_lenses_share_the_clock_and_have_independent_marks(self):
        names = set()
        positions = set()
        frames = 0
        samples = 0
        for scene in witness.SCENES:
            for view in scene.cameras:
                plan = scene.shot(view)
                self.assertEqual(plan["locked"], view.fixed)
                self.assertEqual(view.cue, plan["cue"])
                self.assertEqual(
                    view.name, witness.Take(scene, view).stem("native", view.fixed)
                )
                self.assertEqual(len(view.marks), 5)
                self.assertIn(0, dict(view.marks))
                self.assertTrue(set(dict(view.marks)) <= scene.samples)
                self.assertTrue(all(0 <= n < plan["frames"] for n in scene.samples))
                names.add(view.name)
                frames += plan["frames"]
                samples += len(scene.samples)
                for n, _ in view.marks:
                    positions.add((view.name, n))
                self.assertAlmostEqual(
                    plan["frames"] / plan["fps"],
                    {"sky": 144, "gold": 48, "stroke": 2.5}[scene.key],
                )
        self.assertEqual(
            (len(names), len(positions), frames, samples), (7, 35, 25740, 245)
        )

    def test_returns_move_on_the_clock_while_shore_keeps_its_ledge(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        checks = 0
        for scene, start in zip(witness.RETURNS, (267, 25409), strict=True):
            moving, shore = scene.cameras
            self.assertEqual(moving.marks, shore.marks)
            self.assertEqual(len(moving.marks), 5)
            self.assertEqual((moving.key, shore.key), ("flight", "shore"))
            for view in (moving, shore):
                plan = scene.shot(view)
                self.assertEqual((plan["at"], plan["moment"]), (start, 0))
                self.assertEqual((plan["frames"], plan["fps"]), (3000, 60))
                self.assertEqual((plan["exposures"], plan["shutter"]), (8, 126))
                self.assertTrue(set(dict(view.marks)) <= scene.samples)
                shot = witness.instant(plan, 2999)
                cmd = capture.native_command(args, shot, picture=Path("wave.png"))
                self.assertEqual("--cue" in cmd, view is shore)
                self.assertEqual("--locked" in cmd, view is shore)
                if view is shore:
                    self.assertEqual(cmd[cmd.index("--cue") + 1], "lookout")
                self.assertAlmostEqual(
                    float(cmd[cmd.index("--at") + 1]), start + 2999 / 60
                )
                checks += len(scene.samples)
        self.assertEqual(checks, 312)

    def test_the_pair_keeps_one_clock_and_one_portrait_across_the_join(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        names = {
            view.name for s in witness.RETURNS + witness.SCENES for view in s.cameras
        }
        seen = set()
        for wide, single in zip(witness.PAIRS, witness.RETURNS, strict=True):
            self.assertEqual(wide.samples, single.samples)
            self.assertEqual(wide.size, (3840, 1080))
            self.assertEqual(single.size, (3840, 1600))
            for view, source in zip(wide.cameras, single.cameras, strict=True):
                self.assertNotIn(view.name, names | seen)
                seen.add(view.name)
                self.assertEqual(view.marks, source.marks)
                plan = wide.shot(view)
                self.assertEqual(plan, json.loads(json.dumps(plan)))
                self.assertEqual(
                    plan,
                    dict(
                        single.shot(source),
                        height=1080,
                        portrait_area=[0, 0, 1920, 1080],
                        panels=[[0, 0, 1920, 1080], [1920, 0, 1920, 1080]],
                    ),
                )
                for cmd in (
                    capture.native_command(args, plan),
                    capture.native_command(
                        args, witness.instant(plan, 1026), picture=Path("pair.png")
                    ),
                ):
                    self.assertEqual(cmd[cmd.index("--size") + 1], "3840x1080")
                    self.assertEqual(
                        cmd[cmd.index("--portrait-area") + 1], "1920x1080+0+0"
                    )
                    self.assertEqual(
                        cmd[cmd.index("--panels") + 1], "1920x1080+0+0,1920x1080+1920+0"
                    )
        self.assertEqual(len(seen), 4)

    def test_the_long_return_keeps_the_original_flight_and_a_quiet_alternative(self):
        short = witness.PAIRS[0]
        full, quiet = witness.LONG_RETURN
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        names = {
            v.name
            for s in witness.PAIRS + witness.RETURNS + witness.SCENES
            for v in s.cameras
        }
        self.assertEqual(full.samples, quiet.samples)
        self.assertEqual(full.frames, 10800)
        self.assertTrue(short.samples <= full.samples)
        self.assertEqual(full.section, 120)
        for n in range(120, full.frames, 120):
            self.assertTrue({n - 1, n} <= full.samples)
        self.assertTrue({8174, 10799} <= full.samples)
        self.assertLess(max(full.samples), full.frames)
        for old, main, free in zip(
            short.cameras, full.cameras, quiet.cameras, strict=True
        ):
            shot = full.shot(main)
            self.assertEqual(shot, json.loads(json.dumps(shot)))
            sampling = shot["sampling"]
            self.assertEqual(
                shot, dict(short.shot(old), frames=10800, sampling=sampling)
            )
            self.assertEqual(quiet.shot(free), dict(shot, natural=True))
            self.assertEqual(len(sampling), 2)
            for n in (840, 1026, 1080, 1092, 1199):
                self.assertEqual(witness.instant(shot, n)["exposures"], 64)
            for n in (839, 1200, 1919, 2160):
                self.assertEqual(witness.instant(shot, n)["exposures"], 8)
            self.assertGreater(witness.instant(shot, 2018)["exposures"], 8)
            self.assertEqual(witness.instant(shot, 1515)["exposures"], 8)
            with self.assertRaises(ValueError):
                capture.native_command(args, shot)
            first = list(capture.sections(shot, 120))[:25]
            for index, prior in enumerate(capture.sections(short.shot(old), 120)):
                part = first[index]
                self.assertEqual(dict(part, exposures=8), prior)
                for offset in (0, 119):
                    self.assertEqual(
                        witness.instant(shot, 120 * index + offset),
                        dict(part, at=267 + (120 * index + offset) / 60, frames=1),
                    )
            for scene, camera in ((full, main), (quiet, free)):
                self.assertNotIn(camera.name, names)
                names.add(camera.name)
                self.assertEqual(list(dict(camera.marks)), [0, 1026, 1515, 2018, 8174])
                for picture in (None, Path("still.png")):
                    plan = scene.shot(camera)
                    plan = (
                        witness.instant(plan, 8174)
                        if picture
                        else next(capture.sections(plan, 120))
                    )
                    cmd = capture.native_command(args, plan, picture=picture)
                    self.assertEqual("--natural" in cmd, scene is quiet)
                    self.assertEqual("--locked" in cmd, old.fixed)
                    self.assertEqual("--cue" in cmd, old.fixed)
                    self.assertNotIn("great", cmd)

    def test_the_4k_flight_uses_the_whole_screen_at_the_same_moments(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        names = [
            v.name
            for _, scenes in witness.PROGRAMMES.values()
            for scene in scenes
            for v in scene.cameras
        ]
        self.assertEqual(len(names), len(set(names)))
        for pair, solo in zip(witness.LONG_RETURN, witness.UHD_RETURN, strict=True):
            self.assertEqual(solo.size, (3840, 2160))
            self.assertEqual(solo.panels, [])
            self.assertEqual(pair.samples, solo.samples)
            self.assertEqual(pair.key, solo.key)
            for a, b in zip(pair.cameras, solo.cameras, strict=True):
                self.assertEqual((a.key, a.marks), (b.key, b.marks))
                expected = pair.shot(a)
                del expected["panels"], expected["portrait_area"]
                expected["height"] = 2160
                plan = solo.shot(b)
                self.assertEqual(
                    plan["sampling"],
                    [[720, 1200, 128], [1200, 1920, 32], [1920, 2160, 128]],
                )
                self.assertEqual(plan, dict(expected, sampling=plan["sampling"]))
                for n in (
                    0,
                    719,
                    720,
                    839,
                    1026,
                    1080,
                    1199,
                    1200,
                    1515,
                    1919,
                    1920,
                    2018,
                    2160,
                    8174,
                    10799,
                ):
                    at = witness.instant(plan, n)
                    self.assertGreaterEqual(
                        at["exposures"], witness.instant(expected, n)["exposures"]
                    )
                    cmd = capture.native_command(args, at, picture=Path("still.png"))
                    self.assertEqual(cmd[cmd.index("--size") + 1], "3840x2160")
                    self.assertNotIn("--panels", cmd)
                    self.assertNotIn("--portrait-area", cmd)

    def test_the_stillness_passes_through_the_last_view_of_the_visit(self):
        for code, size in (
            ("stillness", (3840, 2160)),
            ("stillness-portrait", (2160, 3840)),
        ):
            _, pair = witness.PROGRAMMES[code]
            self.assertEqual([scene.key for scene in pair], ["still", "open"])
            for visit, scene in zip(witness.UHD_RETURN, pair, strict=True):
                self.assertEqual(scene.size, size)
                self.assertEqual(scene.panels, [])
                self.assertEqual(scene.frames, 1440)
                self.assertEqual(scene.rate, 60)
                self.assertFalse(scene.later)
                self.assertEqual(scene.natural, scene.key == "open")
                self.assertTrue({0, 719, 720, 721, 1439} <= scene.samples)
                self.assertTrue(all(0 <= n < scene.frames for n in scene.samples))
                for source, camera in zip(visit.cameras, scene.cameras, strict=True):
                    earlier = visit.later_shots(source)[67351]
                    shot = scene.shot(camera)
                    self.assertEqual(
                        witness.instant(shot, 720),
                        dict(earlier, width=size[0], height=size[1]),
                    )
                    self.assertEqual(shot["at"], earlier["at"] - 12)
                    for start, count in (
                        (479, 8),
                        (480, 64),
                        (599, 64),
                        (600, 128),
                        (839, 128),
                        (840, 64),
                        (959, 64),
                        (960, 8),
                    ):
                        self.assertIn(start, scene.samples)
                        sample = witness.instant(shot, start)
                        self.assertEqual(sample["exposures"], count)
                        self.assertEqual(sample["shutter"], 126)
                    self.assertEqual(shot["locked"], camera.key == "shore")
                    self.assertEqual(shot["cue"], "lookout" if camera.fixed else "")
                    self.assertEqual(
                        [n for n, _ in camera.marks],
                        [n for n, _ in pair[0].cameras[0].marks],
                    )
                    self.assertEqual(len(camera.marks), 5)
                    self.assertIn(720, dict(camera.marks))
                    self.assertTrue(set(dict(camera.marks)) <= scene.samples)
                    self.assertEqual(
                        sum(
                            part["frames"]
                            for part in capture.sections(shot, scene.section)
                        ),
                        scene.frames,
                    )

    def test_the_awakening_and_open_sky_share_one_undirected_turn(self):
        for key in ("awakening", "awakening-desk"):
            _, scenes = witness.PROGRAMMES[key]
            self.assertEqual([s.key for s in scenes], ["gaze", "open"])
            for scene in scenes:
                self.assertEqual(scene.frames, 32 * 60)
                self.assertEqual(scene.natural, scene.key == "open")
                self.assertEqual([v.key for v in scene.cameras], ["flight", "shore"])
                for view in scene.cameras:
                    shot = scene.shot(view)
                    self.assertEqual(shot["cue"], "lookout" if view.fixed else "")
                    self.assertEqual(shot["moment"], 0)
                    self.assertAlmostEqual(shot["at"], 386529.55)
                    self.assertEqual(shot["fps"], 60)
                    self.assertEqual(view.fixed, view.key == "shore")
                    self.assertEqual(shot.get("natural", False), scene.natural)
                    self.assertEqual(list(dict(view.marks)), [0, 705, 840, 922, 1194])
                    self.assertTrue(set(dict(view.marks)) <= scene.samples)
                    self.assertAlmostEqual(witness.instant(shot, 840)["at"], 386543.55)
                    if key == "awakening-desk":
                        self.assertEqual(scene.size, (3424, 2560))
                        self.assertEqual(shot["portrait_area"], [0, 1480, 1920, 1080])
                        self.assertEqual(
                            shot["panels"],
                            [[0, 1480, 1920, 1080], [1984, 0, 1440, 2560]],
                        )
                    else:
                        self.assertEqual(scene.size, (3840, 1600))
                        self.assertNotIn("portrait_area", shot)
                        self.assertNotIn("panels", shot)
                    for segment in capture.sections(shot, scene.section):
                        start = round((segment["at"] - scene.start) * scene.rate)
                        if start:
                            self.assertTrue({start - 1, start} <= scene.samples)
                        self.assertEqual(segment["shutter"], 126)
                        self.assertEqual(
                            segment["exposures"], 16 if 600 <= start < 1200 else 8
                        )

    def test_the_answer_keeps_both_looks_and_the_quiet_water_on_one_clock(self):
        title, (scene,) = witness.PROGRAMMES["answer"]
        self.assertEqual(title, "The Answer")
        self.assertEqual(scene.key, "answer")
        self.assertEqual((scene.size, scene.screens), ((3840, 1600), ()))
        self.assertEqual((scene.frames, scene.rate), (9600, 60))
        self.assertTrue(set(range(120, scene.frames, 120)) <= scene.samples)
        moving, shore = scene.cameras
        self.assertEqual((moving.key, shore.key), ("flight", "shore"))
        self.assertEqual(moving.marks, shore.marks)
        self.assertEqual(
            list(dict(moving.marks)), [0, 610, 1104, 1647, 7800, 7989, 8070]
        )
        self.assertTrue(set(dict(moving.marks)) | {9599} <= scene.samples)
        for view, cue in ((moving, "answer"), (shore, "lookout")):
            plan = scene.shot(view)
            self.assertEqual(plan["cue"], cue)
            self.assertEqual(plan["locked"], view is shore)
            self.assertEqual((plan["moment"], plan["at"]), (0, 1810528))
            self.assertNotIn("natural", plan)
            self.assertEqual(plan["shutter"], 126)
            offset = 0
            for segment in capture.sections(plan, scene.section):
                if offset:
                    self.assertTrue({offset - 1, offset} <= scene.samples)
                self.assertAlmostEqual(segment["at"], 1810528 + offset / 60)
                offset += segment["frames"]
            self.assertEqual(offset, 9600)
            for n, count in (
                (585, 128),
                (1104, 32),
                (1670, 128),
                (3400, 8),
                (7989, 64),
                (8070, 64),
            ):
                frame = witness.instant(plan, n)
                self.assertAlmostEqual(frame["at"], 1810528 + n / 60)
                self.assertEqual(frame["exposures"], count)
        for n in scene.samples:
            a = witness.instant(scene.shot(moving), n)
            b = witness.instant(scene.shot(shore), n)
            self.assertEqual(b, dict(a, cue="lookout", locked=True))

    def test_sunset_crosses_from_landscape_to_portrait_without_skipping_a_frame(self):
        _, (wide,) = witness.PROGRAMMES["answer"]
        _, (desk,) = witness.PROGRAMMES["answer-desk"]
        self.assertEqual(desk.size, (3424, 2560))
        panels = [[0, 1480, 1920, 1080], [1984, 0, 1440, 2560]]
        self.assertEqual(desk.panels, panels)
        self.assertEqual(wide.samples, desk.samples)
        self.assertEqual(wide.key, desk.key)
        for view, pair in zip(wide.cameras, desk.cameras, strict=True):
            self.assertEqual(view.key, pair.key)
            self.assertEqual(view.marks, pair.marks)
            self.assertNotEqual(view.name, pair.name)
            self.assertEqual(
                desk.shot(pair),
                dict(
                    wide.shot(view),
                    width=3424,
                    height=2560,
                    panels=panels,
                    portrait_area=panels[0],
                ),
            )
        for source, target in (("answer", "answer-desk"), ("answer-desk", "answer")):
            self.assertEqual(witness.COMPANIONS[source][0], target)

    def test_the_evening_continues_with_the_same_camera_and_panels(self):
        frames = [19776, 32408, 43362, 58340, 68494]
        for code in ("answer", "answer-desk"):
            _, (scene,) = witness.PROGRAMMES[code]
            self.assertEqual([n for n, _ in scene.later], frames)
            self.assertTrue(scene.samples.isdisjoint(frames))
            for view in scene.cameras:
                plan = scene.shot(view)
                first = witness.instant(plan, 0)
                for n, shot in scene.later_shots(view).items():
                    self.assertEqual(
                        shot, dict(first, at=1810528 + n / 60, exposures=64)
                    )
                    with self.assertRaises(ValueError):
                        witness.instant(plan, n)

    def test_leviathan_opens_twelve_seconds_before_the_same_breach(self):
        title, (scene,) = witness.PROGRAMMES["leviathan"]
        _, (evening,) = witness.PROGRAMMES["answer"]
        self.assertEqual(dict(evening.later)[43362], title)
        self.assertEqual((scene.frames, scene.rate), (1440, 60))
        self.assertEqual((scene.size, scene.panels), ((3840, 1600), []))
        self.assertFalse(scene.later)
        for source, view in zip(evening.cameras, scene.cameras, strict=True):
            self.assertEqual(view.key, source.key)
            self.assertEqual(
                evening.later_shots(source)[43362],
                witness.instant(scene.shot(view), 720),
            )
            self.assertEqual(dict(view.marks)[720], "Breach")
            self.assertTrue(set(dict(view.marks)).issubset(scene.samples))

    def test_follow_the_light_keeps_one_instant_across_four_cameras(self):
        for programme, sky in (
            ("follow", witness.AWAKENING[0]),
            ("follow-desk", witness.AWAKENING_DESK[0]),
        ):
            _, (scene,) = witness.PROGRAMMES[programme]
            self.assertEqual((scene.size, scene.panels), (sky.size, sky.panels))
            self.assertEqual(scene.key, "turn")
            self.assertEqual(
                [c.key for c in scene.cameras], ["glint", "brow", "wide", "shore"]
            )
            self.assertEqual(scene.rate, 60)
            self.assertEqual(scene.frames, 1920)
            for view, cue in zip(
                scene.cameras, ("catchlight", "gaze", "", ""), strict=True
            ):
                shot = scene.shot(view)
                self.assertEqual(shot["cue"], cue)
                self.assertEqual(shot["locked"], view.key == "shore")
                self.assertEqual(shot["moment"], 0)
                self.assertEqual(view.exposures, 1)
                self.assertTrue(set(dict(view.marks)) <= scene.samples)
                self.assertEqual(
                    list(dict(view.marks)), [0, 720, 840, 922, 966, 1194, 1680]
                )
                self.assertTrue({0, 95, 96, 1535, 1536, 1919} <= scene.samples)
                self.assertFalse(
                    {"exposures", "sampling", "shutter", "natural"} & shot.keys()
                )
                for frame in scene.samples:
                    control = witness.instant(sky.shot(sky.cameras[0]), frame)
                    control.pop("exposures")
                    control.pop("shutter")
                    self.assertEqual(
                        witness.instant(shot, frame),
                        dict(control, cue=cue, locked=view.fixed),
                    )

    def test_the_four_lenses_keep_their_layout_link_without_a_second_sky(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(tmp)
            witness.gallery(root, "pack", "follow")
            single = root / "Follow the light.html"
            self.assertIn('"companion": null', single.read_text())
            witness.gallery(root, "pack", "follow-desk")
            witness.gallery(root, "pack", "follow")
            desk = root / "Follow the light across displays.html"
            for page, companion in [(single, desk), (desk, single)]:
                data = page.read_text()
                self.assertIn('"matched": false', data)
                self.assertIn(f'"companion": "{companion.name}"', data)
                self.assertIn('"visit": null', data)

    def test_the_canvas_dimensions_alone_do_not_select_a_screen_layout(self):
        for wide in (witness.AWAKENING_DESK[0], witness.PAIRS[0]):
            single = replace(witness.RETURNS[0], size=wide.size)
            self.assertEqual(len(wide.panels), 2)
            self.assertEqual(single.panels, [])
            self.assertNotIn("panels", single.shot(single.cameras[0]))

    def test_the_awakening_links_the_same_evening_in_both_compositions(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(tmp)
            (root / "Twenty minutes.html").touch()
            witness.gallery(root, "pack", "awakening")
            screen = root / "The Awakening.html"
            self.assertIn('"companion": null', screen.read_text())
            witness.gallery(root, "pack", "awakening-desk")
            witness.gallery(root, "pack", "awakening")
            desk = root / "The Awakening Across Displays.html"
            for path, link in [(screen, desk), (desk, screen)]:
                data = path.read_text()
                self.assertIn('"matched": true', data)
                self.assertIn(f'"companion": "{link.name}"', data)
                self.assertIn('"visit": null', data)
                self.assertNotIn("Twenty%20minutes.html", data)

    def test_uneven_screen_checks_detect_a_difference_on_either_panel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "turn.png"
            desk = witness.AWAKENING_DESK[0]
            size = desk.size
            Image.new("RGB", size, (18, 39, 55)).save(path)
            decoded = np.full((512, 684, 3), (18, 39, 55), np.uint8)
            self.assertEqual(
                witness.compare(path, decoded, size, desk.panels),
                [0, 0, sha(path), 0, 0],
            )
            for ys, xs in [
                (slice(296, 512), slice(384)),
                (slice(512), slice(397, 684)),
            ]:
                broken = decoded.copy()
                broken[ys, xs] += 4
                with self.assertRaisesRegex(ValueError, "Frame differs"):
                    witness.compare(path, broken, size, desk.panels)

    def test_the_stillness_offers_a_second_orientation_only_when_present(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(tmp)
            tall = root / "The Stillness Portrait.html"
            wide = root / "The Stillness.html"
            witness.gallery(root, "pack", "stillness-portrait")
            self.assertFalse(wide.exists())
            self.assertIn('"companion": null', tall.read_text())
            self.assertIn('"matched": true', tall.read_text())
            self.assertEqual(tall.read_text().count('"size": [2160, 3840]'), 2)
            witness.gallery(root, "pack", "stillness")
            self.assertIn(
                '"companion": "The Stillness Portrait.html"', wide.read_text()
            )
            self.assertIn('"companionLabel": "Portrait', wide.read_text())
            witness.gallery(root, "pack", "stillness-portrait")
            self.assertIn('"companion": "The Stillness.html"', tall.read_text())
            self.assertIn('"companionLabel": "Landscape', tall.read_text())

    def test_only_films_from_the_same_visit_link_to_available_studies(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(tmp)
            glances = 'href="One%20and%20Many.html"'
            timeline = 'href="Twenty%20minutes.html"'
            for study in (None, "Twenty minutes.html", "One and Many.html"):
                if study:
                    (root / study).touch()
                for name, (title, _) in witness.PROGRAMMES.items():
                    witness.gallery(root, "pack", name)
                    page = (root / (title + ".html")).read_text()
                    long = name.startswith("long-return")
                    matched = long or name.startswith("stillness")
                    self.assertEqual(
                        page.count(timeline), int(matched and study is not None)
                    )
                    settings = json.loads(
                        page.split("const options = ")[1].splitlines()[0]
                    )
                    if matched and study is not None:
                        self.assertEqual(
                            settings["visit"],
                            {
                                "file": "Twenty minutes.html",
                                "origin": 0 if long else 66631,
                                "step": 600,
                                "marks": [
                                    1515,
                                    8174,
                                    20505,
                                    30629,
                                    43795,
                                    55295,
                                    67351,
                                ],
                            },
                        )
                    else:
                        self.assertIsNone(settings["visit"])
                    self.assertEqual(
                        page.count(glances), int(long and study == "One and Many.html")
                    )

    def test_later_flight_offers_the_recorded_pass_when_present(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(tmp)
            long = root / "The Long Return 4K.html"
            witness.gallery(root, "pack", "long-return-4k")
            self.assertIn('"crossing": null', long.read_text())
            witness.gallery(root, "pack", "stillness")
            witness.gallery(root, "pack", "long-return-4k")
            self.assertIn('"crossing": "The Stillness.html"', long.read_text())
            witness.gallery(root, "pack", "answer-desk")
            self.assertIn(
                '"crossing": null',
                (root / "The Answer Across Displays.html").read_text(),
            )
            witness.gallery(root, "pack", "leviathan")
            for code, (title, _) in witness.PROGRAMMES.items():
                witness.gallery(root, "pack", code)
                page = (root / (title + ".html")).read_text()
                if code.startswith("answer"):
                    self.assertIn('"crossing": "The Leviathan.html"', page)
                else:
                    self.assertEqual(
                        '"crossing": null' in page, not code.startswith("long-return")
                    )

    def test_gallery_offers_the_other_framing_only_when_assembled(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(tmp)
            wide = root / "The Long Return.html"
            screen = root / "The Long Return 4K.html"
            witness.gallery(root, "pack", "long-return-4k")
            self.assertFalse(wide.exists())
            content = screen.read_text()
            self.assertIn('"matched": true', content)
            self.assertNotIn('"portrait": [', content)
            self.assertEqual(content.count('"size": [3840, 2160]'), 2)
            self.assertNotIn('"companion": "The Long Return.html"', content)
            witness.gallery(root, "pack", "long-return")
            self.assertIn('"companion": "The Long Return 4K.html"', wide.read_text())
            self.assertEqual(screen.read_text(), content)
            witness.gallery(root, "pack", "long-return-4k")
            self.assertIn('"companion": "The Long Return.html"', screen.read_text())

    def test_later_stills_keep_the_camera_and_sky_off_the_film_timeline(self):
        times = [20505, 30629, 43795, 55295, 67351]
        for scene in witness.SCENES + witness.PAIRS + witness.RETURNS:
            self.assertFalse(scene.later)
        for scene in witness.LONG_RETURN + witness.UHD_RETURN:
            self.assertEqual([n for n, _ in scene.later], times)
            self.assertTrue(set(times).isdisjoint(scene.samples))
            self.assertEqual(len(scene.samples), 224)
            self.assertEqual(
                "The Passage" in dict(scene.later).values(), not scene.natural
            )
            for view in scene.cameras:
                first = witness.instant(scene.shot(view), 0)
                for n, shot in scene.later_shots(view).items():
                    count = 8 if scene.panels else 128
                    self.assertEqual(
                        shot, dict(first, at=267 + n / 60, exposures=count)
                    )
                    with self.assertRaises(ValueError):
                        witness.instant(scene.shot(view), n)

    def test_a_panorama_checks_each_side_and_preserves_its_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("stills", "thumbs"):
                (root / name).mkdir()
            path = root / "stills/pair-5.png"
            wide = witness.PAIRS[0]
            Image.new("RGB", wide.size, (18, 39, 55)).save(path)
            decoded = np.full((216, 768, 3), (18, 39, 55), np.uint8)
            detail = witness.compare(path, decoded, wide.size, wide.panels)
            self.assertEqual(detail, [0, 0, sha(path), 0, 0])
            info = witness.picture(root, "pair", 5, "Light", detail[2], wide.size)
            with Image.open(root / info["thumb"]) as thumb:
                self.assertEqual(thumb.size, (960, 270))
            with self.assertRaisesRegex(ValueError, "Still differs"):
                witness.picture(root, "pair", 5, "Light", "wrong digest", wide.size)
            for part in (0, 384):
                broken = decoded.copy()
                broken[:, part : part + 384] += 4
                with self.assertRaisesRegex(ValueError, "Frame differs"):
                    witness.compare(path, broken, wide.size, wide.panels)
            with self.assertRaisesRegex(ValueError, "size"):
                witness.compare(path, decoded)

    def test_the_return_page_keeps_the_original_gallery(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch("screening.witness.camera", return_value={}),
        ):
            root = Path(temp)
            witness.gallery(root, "pack")
            prior = (root / "The Witness.html").read_bytes()
            witness.gallery(root, "pack", "returns")
            self.assertEqual((root / "The Witness.html").read_bytes(), prior)
            page = (root / "The Return.html").read_text()
            self.assertIn("Under the Moon", page)
            self.assertNotIn("Last Gold", page)
            self.assertNotIn("__VIEWS__", page)
            witness.gallery(root, "pack", "pair")
            self.assertEqual((root / "The Return.html").read_text(), page)
            panorama = (root / "Into the light.html").read_text()
            self.assertIn('"size": [3840, 1080]', panorama)
            self.assertIn('"portrait": [0, 0, 1920, 1080]', panorama)
            self.assertNotIn('"size": [3840, 1080]', page)
            witness.gallery(root, "pack", "long-return")
            self.assertEqual((root / "Into the light.html").read_text(), panorama)
            longer = (root / "The Long Return.html").read_text()
            self.assertIn("Open Sky", longer)
            self.assertEqual(longer.count('"frames": 10800'), 2)
            self.assertEqual(longer.count('"natural": true'), 1)
            self.assertIn('"matched": true', longer)
            self.assertNotIn('"matched": true', panorama)

    def test_a_still_uses_world_time_including_the_last_exposure(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        for scene in witness.SCENES:
            for camera in scene.cameras:
                plan = scene.shot(camera)
                for n in [0, plan["frames"] - 1]:
                    shot = witness.instant(plan, n)
                    cmd = capture.native_command(args, shot, picture=Path("draw.png"))
                    self.assertEqual(cmd[1], "still")
                    self.assertNotIn("--frames", cmd)
                    self.assertAlmostEqual(
                        float(cmd[cmd.index("--at") + 1]), plan["at"] + n / plan["fps"]
                    )
                    self.assertEqual(cmd[cmd.index("--output") + 1], Path("draw.png"))
                    self.assertEqual("--locked" in cmd, camera.fixed)
                    if scene.rate == 360:
                        self.assertEqual(cmd[cmd.index("--fps") + 1], "360")
                        self.assertEqual(cmd[cmd.index("--shutter") + 1], "126")
                        self.assertEqual(
                            cmd[cmd.index("--exposures") + 1], str(camera.exposures)
                        )
                        self.assertAlmostEqual(shot["at"], 33.75 + n / 360)
                for n in (-1, plan["frames"]):
                    with self.assertRaises(ValueError):
                        witness.instant(plan, n)

    def test_validate_gaps_and_each_split(self):
        for scene in witness.SCENES:
            for n in range(scene.section, scene.frames, scene.section):
                self.assertTrue({n - 1, n} <= scene.samples)
        baseline = np.zeros((8, 12, 3), np.uint8)
        data = [baseline, baseline + 3, baseline + 21, baseline + 22]
        self.assertEqual(witness.motion(iter(data)), [3, 18, 1])
        with self.assertRaisesRegex(ValueError, "Repeated frame 1"):
            witness.motion(iter([baseline, baseline]))

    def test_thin_wings_cover_the_same_area_in_the_movie_and_the_still(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wings.png"
            pixels = np.zeros((10, 22, 3), np.uint8)
            pixels[:, 5] = 220
            pixels[:, 11:] = 220
            pixels[:, 16] = 0
            Image.fromarray(pixels).save(path)
            decoded = np.empty((2, 4, 3), np.uint8)
            decoded[:, :2] = 20
            decoded[:, 2:] = 200
            panels = [(0, 0, 11, 10), (11, 0, 11, 10)]
            self.assertEqual(
                witness.compare(path, decoded, (22, 10), panels),
                [0, 0, sha(path), 0, 0],
            )
            decoded[:, :2] += 4
            with self.assertRaisesRegex(ValueError, "Frame differs"):
                witness.compare(path, decoded, (22, 10), panels)

    def test_recheck_a_frame_against_its_movie(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "original.png"
            size = (768, 320)
            Image.new("RGB", (3840, 1600), (23, 48, 80)).save(path)
            decoded = np.broadcast_to(
                np.array([23, 48, 81], dtype=np.uint8), (*reversed(size), 3)
            )
            mae, peak, digest = witness.compare(path, decoded)
            self.assertAlmostEqual(mae, 1 / 3, places=4)
            self.assertEqual((peak, digest), (1, sha(path)))
            with self.assertRaisesRegex(ValueError, "Frame differs"):
                witness.compare(path, decoded + 20)
            Image.new("RGB", size).save(path)
            with self.assertRaisesRegex(ValueError, "size"):
                witness.compare(path, decoded)

    def test_the_later_images_have_their_own_checks(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("screening.capture.finished", return_value=True),
        ):
            root = Path(tmp)
            for name in ("checks", "stills", "thumbs"):
                (root / name).mkdir()
            scene = replace(witness.UHD_RETURN[0], size=(80, 44))
            view = scene.cameras[0]

            def still(n):
                path = root / "stills" / f"{view.name}-{n}.png"
                Image.new("RGB", scene.size, (6, 12, n % 256)).save(path)
                return sha(path)

            parts = {str(n): [0.1, 4, "unused"] for n in scene.samples}
            for n, _ in view.marks:
                parts[str(n)][2] = still(n)
            proof = {
                "file": view.name + ".mp4",
                "sha256": "film",
                "frames": scene.frames,
                "repeated": [],
                "max_gop_frames": 60,
                "parts": parts,
            }

            def load():
                receipt = root / "checks" / (view.name + ".json")
                receipt.write_text(json.dumps(proof))
                return witness.camera(root, scene, view, "shore")

            self.assertEqual(load()["later"], [])
            proof["later"] = {str(n): still(n) for n, _ in scene.later}
            data = load()
            self.assertEqual([p["n"] for p in data["stills"]], list(dict(view.marks)))
            for p, (n, label) in zip(data["later"], scene.later, strict=True):
                self.assertEqual((p["n"], p["name"]), (n, label))
                self.assertTrue((root / p["thumb"]).is_file())
                self.assertEqual(sha(root / p["full"]), proof["later"][str(n)])
            proof["later"]["55295"] = parts["1515"][2]
            with self.assertRaisesRegex(ValueError, "Still differs"):
                load()
            proof["later"].popitem()
            with self.assertRaisesRegex(ValueError, "pictures"):
                load()

    def test_gallery_requires_a_matching_film_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "films").mkdir()
            (root / "checks").mkdir()
            (root / "stills").mkdir()
            (root / "thumbs").mkdir()
            scene = witness.SCENES[0]
            view = scene.cameras[0]
            base = root / "films" / view.name
            movie = base.with_suffix(".mp4")
            movie.write_bytes(b"fjord")
            result = {
                "file": movie.name,
                "sha256": sha(movie),
                "bytes": 5,
                "frames": scene.frames,
                "repeated": [],
                "max_gop_frames": 60,
                "parts": {str(n): [0.1, 4, "unused"] for n in scene.samples},
            }
            receipt = root / "checks" / (view.name + ".json")
            receipt.write_text(json.dumps(result))
            info = {
                "engine": "native",
                "pack": "shore",
                "shot": scene.shot(view),
                "sha256": sha(movie),
                "bytes": 5,
            }
            base.with_suffix(".json").write_text(json.dumps(info))
            with patch("screening.witness.picture", return_value={}) as image:
                data = witness.camera(root, scene, view, "shore")
                self.assertEqual(image.call_count, 5)
                self.assertEqual(data["movie"], "films/sky.mp4")
                with self.assertRaises(ValueError):
                    witness.camera(root, scene, view, "wrong")
                for bad in [
                    dict(result, repeated=[100]),
                    dict(result, sha256="other"),
                    dict(result, parts={}),
                    dict(result, max_gop_frames=150),
                ]:
                    receipt.write_text(json.dumps(bad))
                    with self.assertRaises(ValueError):
                        witness.camera(root, scene, view, "shore")
                receipt.write_text(json.dumps(result))
                movie.write_bytes(b"FIORD")
                with self.assertRaises(ValueError):
                    witness.camera(root, scene, view, "shore")
