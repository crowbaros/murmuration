import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

from gaze_panels import DESKS
from screening import horizons, sunset, witness
from shots import SUNSET


class Sunset(unittest.TestCase):
    def test_the_two_looks_have_the_same_clock_on_all_screens(self):
        scene = witness.answer()
        layouts = sunset.layouts()
        self.assertEqual(len(layouts), 28)
        jobs = list(sunset.shots())
        self.assertEqual(len(jobs), 112)
        self.assertEqual(len({name for name, *_ in jobs}), len(jobs))
        self.assertEqual(sum(bool(panels) for _, _, panels in jobs), 72)
        for name, shot, panels in jobs:
            mark, layout, *camera = name.split("-")
            view = scene.cameras[int(bool(camera))]
            at = 1104 if mark == "look" else 7989
            self.assertIn(at, dict(view.marks))
            self.assertEqual(shot["cue"], view.cue)
            self.assertEqual(shot["locked"], view.fixed)
            self.assertEqual(shot["moment"], 0)
            self.assertEqual(shot["at"], SUNSET + at / 60)
            self.assertEqual(shot["seed"], 9801)
            self.assertEqual(layouts[layout]["panels"], panels)
            if panels:
                self.assertIn(shot["portrait_area"], panels)
                self.assertEqual(shot["portrait_area"], layouts[layout]["portrait"])
            else:
                self.assertNotIn("portrait_area", shot)
        for key, (size, panels) in DESKS.items():
            self.assertEqual(layouts[key]["size"], list(size))
            self.assertEqual(layouts[key]["panels"], list(map(list, panels)))

    def test_panel_borders_are_part_of_both_the_reference_and_the_crops(self):
        parts = [[0, 0, 17, 12], [20, 0, 20, 12]]
        commands = []
        shot = dict(
            width=40,
            height=12,
            cue="lookout",
            locked=True,
            at=1810546.4,
            seed=9801,
            moment=0,
            portrait_area=parts[1],
        )

        def draw(command, **kwargs):
            commands.append(list(command))
            img = np.zeros((12, 40, 3), np.uint8)
            img[:, :17] = 240
            img[:, 20:] = 150
            self.assertTrue(cv.imwrite(str(command[-1]), img))

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(horizons.subprocess, "run", side_effect=draw),
        ):
            result = horizons.draw(
                "binary", "pack", Path(tmp) / "trial.png", shot, parts
            )
        self.assertEqual(result["seams"]["peak"], 0)
        self.assertEqual(len(commands), 2)
        self.assertNotIn("--panels", commands[0])
        self.assertIn("--panels", commands[1])
        for cmd in commands:
            self.assertEqual(cmd[cmd.index("--cue") + 1], "lookout")
            self.assertIn("--locked", cmd)
            self.assertEqual(cmd[cmd.index("--portrait-area") + 1], "20x12+20+0")
