import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

from flight_panels import (
    FLIGHTS,
    PANELS,
    command,
    moving_frames,
    pictures,
    samples,
    survey,
)
from shots import FlockTake


class FlightPanels(unittest.TestCase):
    def test_ordinary_flights_keep_the_full_approach_through_the_last_pose(self):
        for name, moment, poses in [
            (
                "waterfall",
                383600,
                {65: "gap", 82: "spray", 108: "lift", 135: "perch", 144: "departure"},
            ),
            ("overlook", 165900, {54: "moon", 75: "bank", 113: "glide", 143: "mist"}),
            ("climb", 165540, {64: "cloud", 93: "summit", 165: "high"}),
            ("squall", 91280, {20: "rain", 48: "wing", 132: "disc"}),
            ("clearing", 383600, {631: "approach", 638: "arch", 645: "tail"}),
        ]:
            with self.subTest(name=name):
                self.assertEqual(FLIGHTS[name], (1, poses))
                cmd = command(name, "dual", False, True)
                self.assertIn("--natural", cmd)
                self.assertNotIn("--at", cmd)
                self.assertEqual("--weather" in cmd, name in ("waterfall", "clearing"))
                self.assertEqual(cmd[cmd.index("--moment") + 1], str(moment))
                seed = 11322 if name == "squall" else 9801
                self.assertEqual(cmd[cmd.index("--seed") + 1], str(seed))
                self.assertEqual(cmd[cmd.index("--frames") + 1], str(max(poses) + 1))

    def test_capture_names_cannot_overwrite_another_flight(self):
        names = [name for _, poses in FLIGHTS.values() for name in poses.values()]
        self.assertEqual(len(names), len(set(names)))

    def test_a_moving_join_keeps_the_lead_in_and_compares_each_frame_in_order(self):
        desk = ((240, 8), ((0, 0, 120, 8), (120, 0, 120, 8)))
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(PANELS, {"dual": desk}),
            patch("crossing.read_frames") as reader,
        ):
            args = Namespace(
                output=Path(root), binary=Path("player"), pack=Path("pack")
            )

            # Match the two views even when the camera moves during the lead-in.
            def frames(cmd, size, count):
                self.assertEqual(size, (240, 8))
                self.assertEqual(count, (4 + 28) * 30)
                self.assertEqual(cmd[cmd.index("--fps") + 1], "30")
                self.assertEqual(cmd[cmd.index("--frames") + 1], str(count))
                self.assertEqual(cmd[cmd.index("--moment") + 1], "383600")
                self.assertIn("--locked", cmd)
                image = np.empty((8, 240, 4), np.uint8)
                for i in range(count):
                    image.fill(i % 200)
                    if "--panels" in cmd and i == 120:
                        image[0, 119, 1] += 1
                    yield image

            reader.side_effect = frames
            results = [row for row, _ in moving_frames(args, "split", True)]
            self.assertEqual(reader.call_count, 2)
            self.assertEqual(len(results), 960)
            self.assertEqual(sum(r["in_film"] for r in results), 840)
            self.assertEqual(results[119]["in_film"], 0)
            self.assertEqual(results[120]["in_film"], 1)
            self.assertEqual(results[120]["camera"], "shore")
            self.assertEqual([r["frame"] for r in results if r["edge_peak"]], [120])
            self.assertFalse(list(args.output.iterdir()))

    def test_a_single_divergent_frame_can_fail_an_entire_panorama(self):
        desk = ((192, 8), ((0, 0, 96, 8), (96, 0, 96, 8)))
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(PANELS, {"dual": desk}),
            patch("crossing.read_frames") as reader,
        ):
            args = Namespace(
                output=Path(root), binary=Path("player"), pack=Path("pack")
            )
            white = np.full((8, 192, 4), 255, np.uint8)
            black = np.zeros_like(white)
            reader.side_effect = [[black, white], [black, black]]
            with self.assertRaisesRegex(AssertionError, "crow moving frame 1"):
                list(moving_frames(args, "crow", False))
            self.assertFalse(list(args.output.iterdir()))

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
            patch.dict(FLIGHTS, {"flight": (2, {1: "turn"})}),
        ):
            args = Namespace(output=Path(root), check_only=True)
            image = np.zeros((8, 20, 3), dtype=np.uint8)
            image[:, 5:15] = 100
            for kind in ("whole", "panels"):
                folder = args.output / kind
                folder.mkdir()
                for name in ("turn-dual.png", "turn-dual-shore.png"):
                    cv.imwrite(str(folder / name), image)
            moving, shore = survey(args, ["flight"])
            self.assertEqual((moving["camera"], shore["camera"]), ("moving", "shore"))
            self.assertEqual((moving["seconds"], shore["seconds"]), (0.5, 0.5))
            self.assertEqual((moving["edge"], shore["edge"]), (0, 0))
            image[:] = 0
            for kind in ("whole", "panels"):
                cv.imwrite(str(args.output / kind / "turn-dual-shore.png"), image)
            with self.assertRaisesRegex(ValueError, "turn-dual-shore"):
                list(survey(args, ["flight"]))
