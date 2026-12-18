import unittest
from pathlib import Path

import numpy as np

from compare import (
    answer_captures,
    awakening_captures,
    captures,
    compare_picture,
    eye_captures,
    reference,
    retreat_captures,
)


class Comparisons(unittest.TestCase):
    def test_dusk_players_use_the_same_instants_and_portrait_as_the_films(self):
        jobs = list(awakening_captures(Path("frames")))
        names = {Path(job["png"]).stem: job for job in jobs}
        self.assertEqual(len(names), 24)
        self.assertEqual(len(names), len(jobs))
        for name, job in names.items():
            self.assertEqual(job["frames"], 1)
            self.assertEqual(job["fps"], 60)
            self.assertNotIn("shutter", job)
            self.assertNotIn("sampling", job)
            self.assertNotIn("exposures", job)
            self.assertEqual(job["moment"], 0)
            self.assertEqual(job["cue"], "lookout" if job["locked"] else "")
            self.assertEqual(job["locked"], "shore" in name)
            self.assertEqual(bool(job.get("natural")), "open" in name)
            frame = int(name.split("-")[-1])
            self.assertIn(frame, [840] if "open" in name else [840, 922])
            self.assertAlmostEqual(job["at"], 386529.55 + frame / 60)
            desk = "desk" in name
            expected = (
                [[0, 1480, 1920, 1080], [1984, 0, 1440, 2560]]
                if desk
                else [[0, 0, 1729, 1600], [1729, 0, 2111, 1600]]
            )
            if desk:
                self.assertEqual(job["portrait_area"], expected[0])
            else:
                self.assertNotIn("portrait_area", job)
            if name.startswith("pair-"):
                self.assertEqual(job["panels"], expected)
                plain = names[name[5:]]
                self.assertEqual(job, dict(plain, png=job["png"], panels=expected))
            else:
                self.assertNotIn("panels", job)

    def test_live_closeups_use_the_same_clock_with_and_without_panel_crops(self):
        records = list(eye_captures(Path("frames")))
        names = {Path(shot["png"]).stem: shot for shot in records}
        self.assertEqual(len(records), len(names))
        self.assertEqual(len(records), 56)
        for lens in ("gaze", "catchlight"):
            for desk in ("", "-desk"):
                for frame in (300, 720, 840, 922, 966, 1320, 1680):
                    label = f"{lens}{desk}-{frame}"
                    plain, tiles = names[label], names["pair-" + label]
                    self.assertEqual(plain["cue"], lens)
                    self.assertFalse(plain["locked"])
                    self.assertFalse(plain.get("natural"))
                    self.assertEqual(plain["frames"], 1)
                    self.assertAlmostEqual(
                        plain["moment"] + plain["at"], 386529.55 + frame / 60
                    )
                    self.assertNotIn("shutter", plain)
                    self.assertNotIn("exposures", plain)
                    self.assertNotIn("panels", plain)
                    self.assertEqual(plain["fps"], 60)
                    self.assertEqual(plain["seed"], 9801)
                    self.assertNotIn("sampling", plain)
                    self.assertEqual(
                        tiles, dict(plain, png=tiles["png"], panels=tiles["panels"])
                    )
                    if desk:
                        self.assertEqual(
                            tiles["panels"],
                            [[0, 1480, 1920, 1080], [1984, 0, 1440, 2560]],
                        )
                        self.assertEqual(plain["portrait_area"], tiles["panels"][0])
                    else:
                        self.assertNotIn("portrait_area", plain)
                        self.assertEqual(
                            tiles["panels"], [[0, 0, 1729, 1600], [1729, 0, 2111, 1600]]
                        )

    def test_sunset_compares_both_cameras_through_landing_flight_and_release(self):
        shots = list(answer_captures(Path("frames")))
        names = {Path(shot["png"]).stem: shot for shot in shots}
        times = (610, 1104, 1647, 3400, 7800, 7989, 8070, 8310)
        self.assertEqual(len(shots), len(names))
        self.assertEqual(len(names), len(times) * 8)
        for stem in ("answer", "answer-desk"):
            for angle in ("", "-shore"):
                for n in times:
                    key = f"{stem}{angle}-{n}"
                    view, pair = names[key], names["pair-" + key]
                    self.assertEqual(view["cue"], "lookout" if angle else "answer")
                    self.assertEqual(view["locked"], bool(angle))
                    self.assertEqual(view["frames"], 1)
                    self.assertEqual(view["fps"], 60)
                    self.assertAlmostEqual(
                        view["at"] + view["moment"], 1810528 + n / 60
                    )
                    self.assertFalse(
                        {"shutter", "sampling", "exposures", "panels"} & view.keys()
                    )
                    if stem == "answer":
                        panels = [[0, 0, 1729, 1600], [1729, 0, 2111, 1600]]
                        self.assertNotIn("portrait_area", view)
                    else:
                        panels = [[0, 1480, 1920, 1080], [1984, 0, 1440, 2560]]
                        self.assertEqual(view["portrait_area"], panels[0])
                    self.assertEqual(pair, dict(view, png=pair["png"], panels=panels))

    def test_cove_pullback_keeps_the_same_camera_on_two_32_by_9_displays(self):
        shots = list(retreat_captures(Path("frames")))
        names = {Path(shot["png"]).stem: shot for shot in shots}
        self.assertEqual(len(shots), 14)
        self.assertEqual(len(names), 14)
        panels = [[0, 0, 5120, 1440], [5120, 0, 5120, 1440]]
        for mode, cue in (("flight", "answer"), ("shore", "lookout"), ("quiet", "")):
            frames = (
                (16507, 16593, 16922, 17108, 17182) if mode == "flight" else (16922,)
            )
            for n in frames:
                key = f"{mode}-{n}"
                view, pair = names[key], names["pair-" + key]
                self.assertEqual(view["cue"], cue)
                self.assertEqual(view["locked"], mode == "shore")
                self.assertEqual(view["natural"], mode == "quiet")
                self.assertEqual((view["width"], view["height"]), (10240, 1440))
                self.assertEqual(view["portrait_area"], panels[0])
                self.assertEqual(view["at"] + view["moment"], 1810528 + n / 60)
                self.assertNotIn("panels", view)
                self.assertEqual(pair, dict(view, png=pair["png"], panels=panels))

    def test_a_small_panel_cannot_hide_behind_unused_canvas_in_an_engine_comparison(
        self,
    ):
        first = np.zeros((100, 200, 3), np.uint8)
        second = first.copy()
        second[0:10, 0:10] = 32
        self.assertLess(compare_picture(first, second, (200, 100), [])["mean"], 0.6)
        with self.assertRaises(AssertionError):
            compare_picture(first, second, (200, 100), [[0, 0, 10, 10]])
        with self.assertRaises(ValueError):
            compare_picture(first, second, (100, 200), [])

    def test_landings_use_the_native_portrait_on_the_whole_view_and_both_panels(self):
        folder = Path("stills")
        jobs = list(captures(folder))
        by_name = {Path(job["png"]).name: job for job in jobs}
        self.assertEqual(len(by_name), 2 * len(reference.SHOTS))
        for moment, at in [(267, 25.25), (25409, 23.65)]:
            name = f"rest-{moment}.png"
            whole = by_name[name]
            self.assertEqual(whole["cue"], "")
            self.assertEqual(whole["moment"], moment)
            self.assertEqual(whole["at"], at)
            self.assertEqual(whole["portrait_area"], [817, 90, 1103, 900])
            self.assertNotIn("panels", whole)
            self.assertEqual(
                by_name["pair-" + name],
                {
                    **whole,
                    "png": str(folder / ("pair-" + name)),
                    "panels": [[0, 0, 817, 1080], [817, 0, 1103, 1080]],
                },
            )
        for filename, job in by_name.items():
            if job["cue"]:
                self.assertNotIn("portrait_area", job)
                self.assertEqual(filename.removeprefix("pair-"), job["cue"] + ".png")
