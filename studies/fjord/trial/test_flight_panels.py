import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

from flight_panels import FLIGHTS, PANELS, command, pictures, samples, survey
from shots import FlockTake


class FlightPanels(unittest.TestCase):
    def test_sample_times_cannot_be_rounded_or_overwrite_another_capture(self):
        for poses in [
            (("turn", 1.25),),
            (("turn", -1),),
            (("turn", 28),),
            (("turn", 2), ("return", 2)),
            (("turn", 2), ("turn", 3)),
        ]:
            with self.subTest(poses=poses), self.assertRaises(ValueError):
                samples(FlockTake(691, 28, lead=4, poses=poses))

    def test_whole_canvas_has_the_same_director_as_the_panels(self):
        for flight in FLIGHTS:
            for locked in (False, True):
                whole = command(flight, "triple", locked, False)
                split = command(flight, "triple", locked, True)
                self.assertEqual(
                    split,
                    whole
                    + [
                        "--panels",
                        "3840x2160+0+0,3840x2160+3840+0,3840x2160+7680+0",
                    ],
                )
                self.assertIn("3840x2160+3840+0", whole)
                self.assertEqual("--locked" in whole, locked)
        mixed = command("crow", "mixed", False, True)
        self.assertIn("3840x2160+0+200", mixed)
        self.assertIn("3840x2160+0+200,1440x2560+3896+0", mixed)

    def test_keep_the_lead_in_for_every_pose(self):
        for flight, start, count, rate, length in [
            ("headland", 383741, 8192, 2, 66),
            ("split", 383600, 2048, 1, 28),
            ("crow", 691, 2048, 1, 25),
        ]:
            cmd = command(flight, "dual", False, True)
            for option, value in [
                ("--moment", start),
                ("--flock", count),
                ("--fps", rate),
                ("--frames", length),
            ]:
                self.assertEqual(cmd[cmd.index(option) + 1], str(value))
            self.assertEqual("--natural" in cmd, flight != "crow")
            if flight == "crow":
                self.assertEqual(cmd[cmd.index("--at") + 1], "-14.4")
            else:
                self.assertNotIn("--at", cmd)

    def test_extract_the_selected_frames_in_colour(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch("flight_panels.read_frames") as reader,
        ):
            folder = Path(root)
            args = Namespace(
                output=folder,
                binary=folder / "player",
                pack=folder / "pack",
                check_only=False,
            )
            (folder / "panels").mkdir()
            reader.return_value = (
                np.array([[[i, 2, 3, 255]]], np.uint8) for i in range(28)
            )
            paths = pictures(args, "split", "dual", True, True)
            self.assertEqual(reader.call_args.args[1:], ((7680, 2160), 28))
            self.assertEqual(
                sorted(p.name for p in paths.values()),
                ["rejoin-dual-shore.png", "split-dual-shore.png"],
            )
            self.assertEqual(cv.imread(str(paths["split"])).tolist(), [[[3, 2, 15]]])
            self.assertEqual(cv.imread(str(paths["rejoin"])).tolist(), [[[3, 2, 27]]])

    def test_recheck_needs_real_pictures_from_both_cameras(self):
        desk = ((20, 8), ((0, 0, 10, 8), (10, 0, 10, 8)))
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(PANELS, {"dual": desk}, clear=True),
            patch.dict(FLIGHTS, {"flight": (2, {1: "turn"})}, clear=True),
        ):
            args = Namespace(output=Path(root), check_only=True)
            image = np.zeros((8, 20, 3), dtype=np.uint8)
            image[:, 5:15] = 100
            for kind in ("whole", "panels"):
                folder = args.output / kind
                folder.mkdir()
                for name in ("turn-dual.png", "turn-dual-shore.png"):
                    cv.imwrite(str(folder / name), image)
            moving, shore = survey(args)
            self.assertEqual((moving["camera"], shore["camera"]), ("moving", "shore"))
            self.assertEqual((moving["seconds"], shore["seconds"]), (0.5, 0.5))
            self.assertEqual((moving["edge"], shore["edge"]), (0, 0))
            image[:] = 0
            for kind in ("whole", "panels"):
                cv.imwrite(str(args.output / kind / "turn-dual-shore.png"), image)
            with self.assertRaisesRegex(ValueError, "turn-dual-shore"):
                list(survey(args))
