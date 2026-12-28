import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import check_handoff
from check_handoff import focus, handoff
from check_marks import pixels
from selections import programme


class HandoffTest(unittest.TestCase):
    def test_every_illustration_has_a_unique_route_in_its_programme(self):
        counts = {
            "ridge": 12,
            "water": 12,
            "quiet": 12,
            "weather": 12,
            "ten": 20,
            "light": 8,
            "passage": 2,
        }
        for key, count in counts.items():
            with self.subTest(programme=key):
                shots = check_handoff.illustrations(key)
                self.assertEqual(len(shots), count)
                routes = {
                    check_handoff.keys(key, film, number)
                    for film, number in shots.values()
                }
                self.assertEqual(len(routes), count)

    def test_starting_camera_light_and_tenth_chapter(self):
        for key, scene, expected in (
            ("ridge", "divide-shore", "1p"),
            ("water", "sunset", "2cp"),
            ("quiet", "treetops-shore", "2p"),
            ("quiet", "daybreak", "6cp"),
            ("weather", "after-rain-moving", "3cp"),
            ("ten", "06-crossing-shore", "6p"),
            ("ten", "10-rock-moving", "0cp"),
            ("light", "passage-soft-moving", "a"),
            ("light", "eclipse-original-shore", "elca"),
            ("passage", "Shore", "cp"),
            ("passage", "Moving", "p"),
        ):
            with self.subTest(key=key, scene=scene):
                args = check_handoff.illustrations(key)[scene]
                self.assertEqual(check_handoff.keys(key, *args), expected)

    @patch("check_handoff.keyboard_desktop")
    def test_reject_unknown_or_ambiguous_choices_before_opening_a_window(self, desktop):
        for flags in (
            [],
            ["--last"],
            ["--evening"],
            ["--water", "--ten"],
            ["--ten", "--scene", "dark-water"],
            ["--passage", "--scene", "Moving.json"],
        ):
            with (
                self.subTest(flags=flags),
                patch("sys.argv", ["check_handoff.py", ".", *flags]),
                patch("sys.stderr"),
                self.assertRaises(SystemExit) as quit,
            ):
                check_handoff.main()
            self.assertEqual(quit.exception.code, 2)
        desktop.assert_not_called()

    def test_paused_picture_needs_the_expected_video_and_silence(self):
        player = Mock()
        track = {
            "type": "video",
            "selected": True,
            "external-filename": "/films/Moving.mp4",
        }
        props = {
            "track-list": [track],
            "path": "/films/Shore.mp4",
            "aid": False,
            "pause": True,
        }
        player.get.side_effect = props.__getitem__
        self.assertTrue(check_handoff.selected(player, "Moving"))
        for prop, value in (
            ("aid", 2),
            ("pause", False),
            ("track-list", []),
            ("track-list", [dict(track, selected=False)]),
            ("track-list", [dict(track, **{"external-filename": None})]),
        ):
            with self.subTest(prop=prop), patch.dict(props, {prop: value}):
                self.assertFalse(check_handoff.selected(player, "Moving"))
        del track["external-filename"]
        self.assertTrue(check_handoff.selected(player, "Shore"))

    def test_only_the_visible_focused_window_matches(self):
        tree = {
            "nodes": [
                {"app_id": "film", "visible": False, "focused": True},
                {"app_id": "studio", "visible": True, "focused": False},
            ],
            "floating_nodes": [
                {"nodes": [{"app_id": "player", "visible": True, "focused": True}]}
            ],
        }
        self.assertEqual(focus(tree), "player")
        tree["floating_nodes"].clear()
        self.assertIsNone(focus(tree))

    @patch("check_handoff.subprocess.check_output")
    def test_no_commands_on_an_existing_desktop(self, command):
        root = Path("/private")
        env = {
            "WLR_BACKENDS": "headless",
            "SWAYSOCK": str(root / "sway"),
            "WAYLAND_DISPLAY": "wayland-0",
        }
        _, films = programme(gallery="water")
        film = next(films)
        for key, value in (
            ("WLR_BACKENDS", "wayland"),
            ("SWAYSOCK", "/elsewhere/sway"),
            ("WAYLAND_DISPLAY", "/elsewhere/wayland-0"),
        ):
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "private compositor|test folder"),
            ):
                handoff(root, "water", film, 1, root, {**env, key: value})
        command.assert_not_called()

    @patch("check_marks.SIZE", (2, 1))
    def test_read_exactly_one_rgb_picture_including_whitespace(self):
        rgb = b"\n \x00\xff\r\n"
        header = b"P6\n2 1\n255\n"
        command = Mock(return_value=header + rgb)
        self.assertEqual(pixels(command, "HEADLESS-1"), rgb)
        command.assert_called_once_with("grim", "-t", "ppm", "-o", "HEADLESS-1", "-")
        for other in (
            b"P5\n2 1\n255\n" + rgb,
            b"P6\n1 2\n255\n" + rgb,
            b"P6\n2 1\n127\n" + rgb,
            header + rgb[:-1],
            header + rgb + b"\0",
        ):
            command.return_value = other
            with self.subTest(other=other), self.assertRaises(ValueError):
                pixels(command, "HEADLESS-1")
