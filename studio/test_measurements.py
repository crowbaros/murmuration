"""Millimetre positions are private to one standalone panorama."""

import unittest
from dataclasses import replace

import display_layout as layout
from display_layout import Box, Measurement, Screen
from scene import Scene


class MeasuredScreens(unittest.TestCase):
    def setUp(self):
        self.left = Screen("panel-A", Box(0, 0, 1920, 1080), 1, (1920, 1080))
        self.right = Screen("panel-B", Box(1920, 0, 720, 1152), 2, (900, 1440))
        self.marks = (
            Measurement("panel-B", Box(0, 0, 200, 320)),
            Measurement("panel-A", Box(-500, 40, 480, 270)),
        )

    def test_one_panorama_uses_the_lit_edges_instead_of_the_desktop_scale(self):
        screens = layout.measured([self.left, self.right], self.marks)
        self.assertEqual([s.pixels for s in screens], [(1920, 1080), (900, 1440)])
        a, b = layout.arrange(screens, [True, True], False, 3150, 1440, (1920, 1080))
        self.assertEqual(a.screen, Box(0, 180, 2160, 1215))
        self.assertEqual(b.screen, Box(2250, 0, 900, 1440))
        self.assertEqual(a.film, b.film)
        self.assertEqual(a.sample, b.sample)
        self.assertFalse(any(v.screen.contains(2200, 900) for v in (a, b)))
        self.assertEqual(a.film, Box(0, 0, 3150, 1440))

    def test_hotplug_never_mixes_logical_and_measured_positions(self):
        for panel in (
            replace(self.right, connector="new-output"),
            replace(self.right, reported=(1440, 900)),
            replace(self.right, connector=None),
            replace(self.right, connector=self.left.connector, reported=self.left.reported),
        ):
            self.assertIsNone(layout.measured([self.left, panel], self.marks))
        self.assertIsNone(layout.measured([self.left], self.marks))
        good = replace(self.right, reported=(1440, 2560))
        self.assertIsNone(layout.measured([self.left, good], self.marks))
        back = layout.measured([replace(self.right, reported=(1200, 1920)), self.left], self.marks)
        self.assertEqual(back[0].area, self.marks[0].area)

    def test_only_an_unmeasured_lit_screen_can_change_the_fit(self):
        extra = Screen("panel-C", Box(-1080, 0, 1080, 1920), 1, (1080, 1920))
        desk = [extra, self.left, self.right]
        ids, fitted = layout.for_preview(desk, self.marks, [False, True, True])
        self.assertEqual(ids, [1, 2])
        self.assertEqual(fitted, layout.measured(desk[1:], self.marks))
        for active in ([True, True, True], [True, False, True], [False, True, False]):
            self.assertIsNone(layout.for_preview(desk, self.marks, active))
        ids, fitted = layout.for_preview(desk[1:], self.marks, [False, True])
        self.assertEqual(ids, [0, 1])
        self.assertEqual(fitted, layout.measured(desk[1:], self.marks))

    def test_adding_a_screen_preserves_the_known_edges_in_the_editor(self):
        extra = Screen("panel-C", Box(-1080, 0, 1080, 1920), 1, (1080, 1920))
        desk = [extra, self.left, self.right]
        start = layout.estimate(desk, self.marks)
        self.assertEqual(start[0], layout.estimate(desk)[0])
        self.assertEqual(start[1:], self.marks[::-1])
        rotated = [extra, self.left, replace(self.right, reported=(1440, 900))]
        again = layout.estimate(rotated, self.marks)
        self.assertEqual(again[1], self.marks[-1])
        self.assertEqual(again[2], layout.estimate(rotated)[2])

    def test_estimates_start_at_the_corner_and_use_the_reported_aspect(self):
        screens = [
            replace(self.left, area=Box(-1920, 80, 1920, 1080)),
            replace(self.right, area=Box(0, 0, 720, 1152)),
        ]
        positions = layout.estimate(screens)
        self.assertEqual(positions[0].area, Box(0, 21, 508, 286))
        self.assertEqual(positions[1].area, Box(508, 0, 190, 304))
        self.assertIsNotNone(layout.measured(screens, positions))
        self.assertEqual(Measurement.place(self.right, 0, -23, 200).area, Box(0, -23, 200, 320))
        self.assertEqual(Measurement.place(self.left, 0, 0, 504).area.height, 284)

    def test_ambiguous_overlapping_and_unbounded_measurements_cannot_launch(self):
        a, b = self.marks
        for bad in (
            (a,),
            (b, b),
            (a, replace(b, connector="A,B")),
            (a, replace(b, connector="")),
            (a, replace(b, area=Box(-1, 0, 2, 2))),
            (a, replace(b, area=Box(200, 0, 0, 2))),
            (a, replace(b, area=Box(200, 0, 2, 65537))),
            (a, replace(b, area=Box(-65537, 0, 2, 2))),
            (a, replace(b, area=Box(200, 0, 1.5, 2))),
            (a, replace(b, area=Box(200, 0, 2, False))),
        ):
            with self.assertRaises(ValueError):
                layout.validate(bad)
        layout.validate((a, replace(b, area=Box(-480, 5, 480, 270))))

    def test_shared_scenes_files_and_other_display_modes_never_carry_the_layout(self):
        scene = Scene(
            display="Panorama", light="Last light", weather="Fair", measurements=self.marks
        )
        watch = scene.watch("state")
        self.assertEqual(watch.count("--screen-mm"), 2)
        self.assertIn("panel-A,-500,40,480,270", watch)
        self.assertIn("panel-B,0,0,200,320", watch)
        self.assertNotIn("panel-A", repr(scene))
        self.assertNotIn("panel-A", repr(self.marks))
        for args in (
            scene.opening(),
            scene.still("out.png", 0),
            scene.clip("out.mp4", 0, 1),
            scene.viewfinder().still("view.png", 0),
            *(
                replace(scene, display=mode).watch("state")
                for mode in ("Window", "Mirror", "Fullscreen")
            ),
        ):
            self.assertNotIn("--screen-mm", args)
            self.assertFalse(any("panel-" in a for a in args))
        a, b = self.marks
        dash = replace(scene, measurements=(replace(a, connector="-screen"), b))
        self.assertIn("--screen-mm=-screen,0,0,200,320", dash.watch("state"))
        with self.assertRaises(ValueError):
            replace(scene, measurements=(a, a)).watch("state")
