import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from check_handoff import focus, handoff
from check_marks import pixels
from selections import programme


class HandoffTest(unittest.TestCase):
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
