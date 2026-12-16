import unittest
from unittest.mock import patch

import numpy as np
from scope import Scope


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
