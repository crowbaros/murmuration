import unittest
from unittest.mock import patch

import numpy as np
from air_check import Screen
from awakening_check import brow, eye, mandibles, y, z
from gathering_check import Tracks
from scope import Scope


class Sunset(unittest.TestCase):
    def test_folded_secondary_keeps_its_colour_in_the_shade(self):
        camera = Scope(1280, 720)
        self.addCleanup(camera.close)
        screen = Screen(camera.ctx)
        clearing = dict(
            cover=0.36, rain=0.02, fog=0.38, wind=0.33, heading=0.67, wetness=0.76
        )
        for t in (120, 135):
            with self.subTest(t=t):
                shot = camera.fetch(t, 383600, natural=True, weather=clearing)
                uv, _ = screen.project(shot)
                vane = uv[screen.ice] * camera.size
                left, top = np.floor(vane.min(axis=0)).astype(int)
                right, bottom = np.ceil(vane.max(axis=0)).astype(int)
                camera.paint(dict(shot, flocks=[], cast=[]))
                patch = camera.read()[top:bottom, left:right].astype(int)
                b, g, r = patch.transpose(2, 0, 1)
                cyan = (b - r > 32) & (g - r > 22) & (b > g)
                self.assertGreater(cyan.sum(), 300)
                body, highlight = np.percentile(b[cyan], [50, 95])
                self.assertLess(body, 120)
                self.assertGreater(highlight - body, 25)
                self.assertLess(highlight, 196)
                # Keep the pose and coverts still while the skylight fades.
                shot["common"]["uLight"][1] = 1
                shot["common"]["uBeam"][2] = 0
                camera.paint(dict(shot, flocks=[], cast=[]))
                dark = camera.read()[top:bottom, left:right, 0]
                self.assertLess(np.median(dark[cyan]), 0.55 * body)

    def test_both_eyes_catch_a_little_light_under_the_brow(self):
        camera = Scope(2304, 960)
        self.addCleanup(camera.close)
        screen = Screen(camera.ctx)
        for cue in ("answer", "lookout"):
            for offset in (18.22, 18.4, 18.67):
                with self.subTest(cue=cue, offset=offset):
                    shot = camera.fetch(
                        1810528 + offset, 0, cue, locked=cue == "lookout"
                    )
                    uv, _ = screen.project(shot)
                    eyes = uv[screen.eye] * camera.size
                    camera.paint(shot)
                    light = camera.read().mean(axis=2)
                    side = eyes[:, 0] < eyes[:, 0].mean()
                    for points in (eyes[side], eyes[~side]):
                        left, top = np.floor(points.min(axis=0)).astype(int)
                        right, bottom = np.ceil(points.max(axis=0)).astype(int)
                        iris = light[top:bottom, left:right]
                        self.assertGreater(iris.max(), 72)
                        self.assertLess(iris.mean(), 40)
                        self.assertLess((iris > 72).mean(), 0.18)


class CloseFlock(unittest.TestCase):
    def setUp(self):
        self.camera = Scope(1152, 480)
        self.addCleanup(self.camera.close)
        self.visit = self.camera.fetch(386543.55, 0)
        (self.flock,) = (g for g in self.visit["flocks"] if g["uWind"][1] == 8)

    def test_wings_replace_distant_pass_but_keep_shadows_and_reflections(self):
        shot = dict(self.visit, flocks=[self.flock])
        camera = self.camera
        camera.paint(shot)
        regular = camera.read()
        birds = camera.pictures["uFlock"]
        water = birds.read(level=2)
        air = camera.penumbra.read()
        self.assertTrue(any(birds.read()) and any(water) and any(air))
        with patch.object(camera, "ordinary", wraps=camera.ordinary) as mesh:
            camera.paint(shot, close_flock=True)
            mesh.render.assert_called_once()
            self.assertEqual(mesh.render.call_args.kwargs["instances"], 38170)
        self.assertFalse(any(birds.read()))
        self.assertEqual(birds.read(level=2), water)
        self.assertEqual(camera.penumbra.read(), air)
        detail = camera.read()
        self.assertGreater(np.sum(detail != regular), 1000)
        camera.paint(shot)
        np.testing.assert_array_equal(camera.read(), regular)

    def test_quiet_sky_and_other_flocks_keep_their_own_layers(self):
        camera = self.camera
        other = dict(
            self.visit, flocks=[b for b in self.visit["flocks"] if b is not self.flock]
        )
        self.assertTrue(other["flocks"])
        camera.paint(other)
        distant = camera.pictures["uFlock"].read()
        normal = camera.read()
        camera.paint(other, close_flock=True)
        np.testing.assert_array_equal(camera.read(), normal)
        camera.paint(self.visit, close_flock=True)
        self.assertEqual(distant, camera.pictures["uFlock"].read())
        self.assertGreater(np.sum(camera.read() != normal), 1000)
        camera.paint(self.visit, "quiet")
        quiet = camera.read()
        camera.paint(self.visit, "quiet", close_flock=True)
        np.testing.assert_array_equal(camera.read(), quiet)
        self.assertFalse(any(camera.pictures["uFlock"].read(level=2)))

    def test_live_lenses_share_the_reflection_and_leave_the_wide_view_intact(self):
        camera = self.camera
        camera.paint(self.visit)
        reference = camera.read()
        for lens in ("gaze", "catchlight"):
            for when in (5, 14, 22):
                with self.subTest(lens=lens, when=when):
                    shot = camera.fetch(when, 386529.55, lens)
                    (flock,) = (g for g in shot["flocks"] if g["uWind"][1] == 8)
                    near, *framing = flock["uFlockView"]
                    self.assertGreater(near, 0)
                    self.assertEqual(near == flock["number"], when == 14)
                    study = dict(shot, flocks=[flock])
                    silhouettes = dict(flock, uFlockView=[0, *framing])
                    camera.paint(dict(shot, flocks=[silhouettes]))
                    original = camera.pictures["uFlock"].read()
                    shadow = camera.penumbra.read()
                    with patch.object(
                        camera, "ordinary", wraps=camera.ordinary
                    ) as mesh:
                        camera.paint(study)
                    mesh.render.assert_called_once()
                    self.assertEqual(mesh.render.call_args.kwargs["instances"], near)
                    self.assertEqual(camera.penumbra.read(), shadow)
                    birds = camera.pictures["uFlock"]
                    self.assertTrue(any(birds.read(level=2)))
                    self.assertNotEqual(birds.read(), original)
                    camera.paint(study, "quiet")
                    self.assertFalse(any(birds.read()))
                    self.assertFalse(any(camera.penumbra.read()))
            camera.paint(self.visit)
            np.testing.assert_array_equal(camera.read(), reference)

    def test_answer_holds_the_crown_eyes_and_bill_together_through_the_blink(self):
        camera = self.camera
        tracks = Tracks(camera)
        face = eye | brow | mandibles | (z > 0.028)
        for width, height, panel, screen in [
            (3840, 1600, None, None),
            (1920, 1080, None, None),
            (1440, 2560, None, None),
            (5120, 1440, None, None),
            (7680, 2160, (0, 0, 3841, 2160), (3841, 0, 3839, 2160)),
            (11520, 2160, (3840, 0, 3840, 2160), None),
            (3424, 2560, (0, 1480, 1920, 1080), (1984, 0, 1440, 2560)),
            (3840, 4320, (0, 0, 3840, 2160), None),
            (10240, 1440, (0, 0, 5120, 1440), None),
        ]:
            camera.size = width, height
            region = screen or panel or (0, 0, width, height)
            portrait = (
                (np.array(panel) / [width, height, width, height]).tolist()
                if panel
                else None
            )
            for offset in [-2, 0.43, 1.78, 2.5]:
                with self.subTest(size=camera.size, offset=offset):
                    shot = camera.fetch(
                        132.723 + offset, 1810528, "answer", portrait=portrait
                    )
                    (host,) = (b for b in shot["flocks"] if b["uWind"][1] == 8)
                    self.assertEqual(host["uFlockView"][0], 38170)
                    uv, depth = tracks.positions(shot["common"], host)
                    self.assertTrue(np.all(depth[face] > 0))
                    local = (uv[face] * camera.size - region[:2]) / region[2:]
                    self.assertGreater(float(np.minimum(local, 1 - local).min()), 0.065)
                    self.assertGreater(float(np.ptp(local[:, 1])), 0.22)

    def test_projected_eyes_keep_their_paths_through_live_closeups(self):
        camera = self.camera
        tracks = Tracks(camera)
        for number in (720, 840, 922, 966):
            when = number / 60
            wide = camera.fetch(when, 386529.55)
            (flock,) = (b for b in wide["flocks"] if b["uWind"][1] == 8)
            side = -1 if number == 966 else 1
            selected = eye & (y * side > 0)
            self.assertEqual(np.count_nonzero(selected), 820)
            uv, distance = tracks.positions(wide["common"], flock)
            self.assertTrue(np.all(distance[selected] > 0))
            bounds = np.array(wide["common"]["uWorld"])
            positions = bounds[:2] + (uv - 0.5) * bounds[2:]
            for lens in ("gaze", "catchlight"):
                with self.subTest(lens=lens, frame=number):
                    frame = camera.fetch(when, 386529.55, lens)
                    (host,) = (b for b in frame["flocks"] if b["uWind"][1] == 8)
                    common = frame["common"]
                    centre, depth = tracks.positions(common, host)
                    crop = np.array(common["uWorld"])
                    target = 0.5 + (positions - crop[:2]) / crop[2:]
                    inside = selected & np.all((target >= 0) & (target < 1), axis=1)
                    self.assertGreaterEqual(np.count_nonzero(inside), 800)
                    shown = selected & np.all((centre >= 0) & (centre < 1), axis=1)
                    np.testing.assert_array_equal(shown, inside)
                    np.testing.assert_array_equal(depth[shown], distance[shown])
                    pixels = centre[shown] * camera.size
                    np.testing.assert_allclose(
                        pixels, target[inside] * camera.size, rtol=0, atol=0.01
                    )
                    u, v = np.rint(np.median(pixels, axis=0)).astype(int)
                    self.assertTrue(60 < u < camera.size[0] - 60)
                    self.assertTrue(60 < v < camera.size[1] - 60)
                    camera.paint(frame)
                    patch = camera.read()[v - 60 : v + 60, u - 60 : u + 60]
                    light = patch @ [0.0722, 0.7152, 0.2126]
                    self.assertLess(light.max(), 254.5)
                    if number != 922:
                        self.assertGreater(np.count_nonzero(light > 179), 5)
                    else:
                        self.assertEqual(np.count_nonzero(light > 179), 0)

    def test_the_glint_preserves_feather_detail_and_disappears_in_the_blink(self):
        camera = self.camera
        for moment, view, centre, visible in (
            (386543.55, [-0.185, 0.331, 0.2064, 0.086], 0.5, True),
            (386544.9166667, [-0.174, 0.333, 0.3048, 0.127], 0.28, False),
            (386545.6333333, [-0.107, 0.341, 0.5544, 0.231], 0.70, True),
        ):
            with self.subTest(moment=moment):
                shot = camera.fetch(moment, 0)
                shot["common"].update(uWorld=view, uView=view)
                camera.paint(shot, close_flock=True)
                x = round(camera.size[0] * centre)
                window = camera.read()[140:340, x - 100 : x + 100]
                light = window @ [0.0722, 0.7152, 0.2126]
                self.assertLess(light.max(), 254)
                if visible:
                    self.assertGreater(np.count_nonzero(light > 179), 25)
                else:
                    self.assertEqual(np.count_nonzero(light > 179), 0)


if __name__ == "__main__":
    unittest.main()
