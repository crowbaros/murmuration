import json
import unittest

from display_layout import Box, Screen, arrange, with_sizes


class DisplayLayout(unittest.TestCase):
    def setUp(self):
        self.screens = [
            Screen("A", Box(-1920, 80, 1920, 1080), 1),
            Screen("B", Box(0, 0, 1152, 2048), 1.25),
        ]

    def test_inspect_one_source_pixel_per_surface_pixel(self):
        view = Box(0, 0, 480, 320)
        for scale in (1, 1.25, 1.5, 2):
            with self.subTest(scale=scale):
                width, height = 3840, 2160
                size = width, height
                crop = view.actual_size(size, (1741, 1201), scale)
                self.assertEqual((crop.width * scale, crop.height * scale), size)
                self.assertAlmostEqual((240 - crop.x) * scale, 1741)
                self.assertAlmostEqual((160 - crop.y) * scale, 1201)
                left = view.actual_size(size, (-40, 0), scale)
                self.assertEqual((left.x, left.y), (0, 0))
                right = view.actual_size(size, (4000, 3000), scale)
                self.assertEqual(right.x + right.width, view.width)
                self.assertEqual(right.y + right.height, view.height)

    def test_inspect_centres_small_images_and_clips_only_the_long_edge(self):
        view = Box(0, 0, 440, 300)
        tall = view.actual_size((400, 1600), (0, 1550), 2)
        self.assertEqual(tall, Box(120, -500, 200, 800))
        tiny = view.actual_size((161, 91), (1, 1), 1.5)
        self.assertEqual(tiny.x * 1.5, 249)
        self.assertEqual(tiny.y * 1.5, 179)
        self.assertAlmostEqual(tiny.width * 1.5, 161)
        self.assertAlmostEqual(tiny.height * 1.5, 91)

    def test_panorama_uses_logical_positions_and_a_single_crop(self):
        a, b = arrange(self.screens, [True, True], False, 384, 256, (960, 540))
        self.assertEqual(a.screen, Box(0, 10, 240, 135))
        self.assertEqual(b.screen, Box(240, 0, 144, 256))
        self.assertEqual(a.film, Box(0, 0, 384, 256))
        self.assertEqual((a.film, a.sample), (b.film, b.sample))
        self.assertAlmostEqual(a.sample.width / a.sample.height, 16 / 9)
        self.assertEqual(a.sample.height, 256)
        self.assertLess(a.sample.x, 0)
        self.assertTrue(a.screen.contains(0, 10))
        self.assertFalse(a.screen.contains(240, 10))
        self.assertTrue(b.screen.contains(240, 10))
        self.assertFalse(a.screen.contains(10, 5))

    def test_a_dark_screen_leaves_the_map_in_place_but_gives_up_the_picture(self):
        for mirror in (True, False):
            a, b = arrange(self.screens, [True, False], mirror, 384, 256, (960, 540))
            self.assertEqual(a.film, a.screen)
            self.assertEqual(a.sample, a.film)
            self.assertEqual(b.screen, Box(240, 0, 144, 256))
            self.assertIsNone(b.sample)
            self.assertIsNone(b.film)
            dark = arrange(self.screens, [False, False], mirror, 384, 256, (960, 540))
            self.assertEqual([tile.screen for tile in dark], [a.screen, b.screen])
            self.assertTrue(all(tile.film is None for tile in dark))

    def test_mirror_uses_pixel_area_then_width_and_keeps_the_whole_film(self):
        # The smaller logical screen has the most pixels.
        screens = [self.screens[0], Screen("B", Box(0, 0, 720, 1280), 2)]
        self.assertEqual(screens[1].pixels, (1440, 2560))
        a, b = arrange(screens, [True, True], True, 264, 128, (960, 540))
        self.assertEqual(b.screen, b.film)
        self.assertAlmostEqual(a.film.width / a.film.height, 9 / 16)
        self.assertGreater(a.film.x, a.screen.x)
        self.assertEqual(a.film.height, a.screen.height)
        for tile in (a, b):
            self.assertAlmostEqual(tile.sample.width / tile.sample.height, 16 / 9)
        screens[1] = Screen("B", Box(0, 0, 720, 1280), 1.5)
        a, b = arrange(screens, [True, True], True, 264, 128, (960, 540))
        self.assertEqual(a.film, a.screen)
        self.assertEqual(b.film.width, b.screen.width)
        self.assertAlmostEqual(b.film.height, 40.5)

    def test_matching_film_uses_the_exact_panel_bounds_at_fractional_sizes(self):
        screens = [
            Screen("A", Box(0, 0, 1920, 1080), 1),
            Screen("B", Box(1920, 0, 720, 1152), 1.25),
        ]
        a, b = arrange(screens, [True, True], True, 313, 137, (960, 540))
        self.assertEqual(a.screen, a.film)
        self.assertEqual(a.sample, a.film)
        self.assertLess(b.film.height, b.screen.height)

    def test_rotated_fractional_outputs_use_the_player_report(self):
        wrong = [self.screens[0], Screen("B", Box(1920, 0, 720, 1152), 2)]
        pixels = [
            {"connector": "B", "pixels": [900, 1440]},
            {"connector": "A", "pixels": [1920, 1080]},
        ]
        corrected = with_sizes(wrong, json.dumps(pixels))
        self.assertEqual(corrected[1].pixels, (900, 1440))
        a, b = arrange(corrected, [True, True], True, 420, 180, (960, 540))
        self.assertEqual(a.film, a.screen)
        self.assertLess(b.film.height, b.screen.height)
        for bad in (
            b"not json",
            b"null",
            b"{}",
            json.dumps(pixels[:1]),
            json.dumps(pixels * 2),
            json.dumps([pixels[0]] * 2),
            json.dumps([pixels[0], {"connector": "C", "pixels": [1920, 1080]}]),
            json.dumps([pixels[0], {"connector": "A", "pixels": [0, True]}]),
        ):
            self.assertIs(with_sizes(wrong, bad), wrong)

    def test_empty_or_unallocated_map_is_safe(self):
        self.assertEqual(arrange([], [], False, 320, 180, (16, 9)), [])
        self.assertEqual(arrange(self.screens, [True, True], True, 0, 0, (16, 9)), [])
        self.assertNotIn("DP-1", repr(Screen("DP-1", Box(0, 0, 16, 9), 1)))
