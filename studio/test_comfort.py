"""Only explicitly chosen comfort settings may survive a Studio session."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from comfort import Comfort, forget, load, save
from scene import ILLUSTRATIONS


class ComfortTest(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.folder = Path(home.name) / "config" / "murmuration"
        self.file = self.folder / "studio-comfort.json"
        env = patch.dict(os.environ, HOME=home.name, XDG_CONFIG_HOME=str(self.folder.parent))
        env.start()
        self.addCleanup(env.stop)
        self.choice = Comfort(
            gentle=True,
            speed=37,
            fixed=True,
            natural=False,
            exclude=frozenset({"great", "eclipse"}),
            dim=True,
            highlights=61,
            soft_light=True,
        )

    def test_no_writes_until_save_and_no_other_settings(self):
        self.assertIsNone(load())
        forget()
        self.assertFalse(self.folder.exists())
        save(self.choice)
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual(load(), self.choice)
        self.assertEqual(
            json.loads(self.file.read_bytes()),
            {
                "version": 1,
                "gentle": True,
                "speed": 37,
                "fixed": True,
                "natural": False,
                "exclude": ["great", "eclipse"],
                "dim": True,
                "highlights": 61,
                "soft_light": True,
            },
        )
        sibling = self.folder / "other"
        sibling.write_bytes(b"leave alone")
        save(Comfort())
        self.assertEqual(load(), Comfort())
        forget()
        self.assertIsNone(load())
        self.assertEqual(list(self.folder.iterdir()), [sibling])
        self.assertEqual(sibling.read_bytes(), b"leave alone")

    def test_app_config_stays_under_home_for_missing_or_relative_xdg_paths(self):
        default = Path.home() / ".config/murmuration/studio-comfort.json"
        for location in ("", "relative"):
            with patch.dict(os.environ, XDG_CONFIG_HOME=location):
                save(self.choice)
                self.assertEqual(load(), self.choice)
                self.assertTrue(default.is_file())
                forget()
                self.assertFalse(default.exists())
        self.assertFalse(self.folder.exists())

    def test_whole_document_must_match(self):
        save(self.choice)
        before = json.loads(self.file.read_bytes())
        for key, invalid in (
            ("version", (2, True, None)),
            ("speed", (24, 101, True, 25.0)),
            ("highlights", (0, 101, False, "87")),
            ("gentle", (None, "yes", 1)),
            ("fixed", (0,)),
            ("natural", (1,)),
            ("dim", (0,)),
            ("soft_light", ([],)),
            ("exclude", (["bogus"], ["great", "great"], ["eclipse", {}], "", None)),
            ("sound", (True,)),
        ):
            for value in invalid:
                with self.subTest(key=key, value=value):
                    self.file.write_text(json.dumps({**before, key: value}))
                    with self.assertRaises(ValueError):
                        load()
        for key in before:
            self.file.write_text(json.dumps({k: v for k, v in before.items() if k != key}))
            with self.assertRaises(ValueError):
                load()
        for data in (b"", b"{", b"null", b"[]", b"\xff", json.dumps(before).encode() + b" " * 4096):
            self.file.write_bytes(data)
            with self.assertRaises(ValueError):
                load()
            self.assertEqual(self.file.read_bytes(), data)

    def test_never_guess_between_two_conflicting_limits(self):
        save(self.choice)
        conflict = b'{"highlights": 100, ' + self.file.read_bytes()[1:]
        self.file.write_bytes(conflict)
        with self.assertRaises(ValueError):
            load()
        self.assertEqual(self.file.read_bytes(), conflict)
        forget()
        self.assertIsNone(load())

    def test_a_failed_update_keeps_the_previous_choice_and_leaves_no_temporary_copy(self):
        save(self.choice)
        with patch.object(Path, "replace", side_effect=OSError), self.assertRaises(OSError):
            save(Comfort())
        self.assertEqual(load(), self.choice)
        self.assertEqual(list(self.folder.iterdir()), [self.file])

    def test_do_not_read_or_replace_a_redirected_file(self):
        self.folder.mkdir(parents=True)
        other = self.folder / "not-studio"
        other.write_bytes(b"unrelated")
        self.file.symlink_to(other)
        for op in (load, lambda: save(self.choice), forget):
            with self.assertRaises(OSError):
                op()
            self.assertTrue(self.file.is_symlink())
            self.assertEqual(other.read_bytes(), b"unrelated")

    def test_all_exclusions_are_distinct_from_turning_spectacles_off(self):
        for prefs in (
            Comfort(highlights=1, speed=25),
            Comfort(exclude=frozenset(ILLUSTRATIONS)),
            Comfort(natural=True),
        ):
            save(prefs)
            self.assertEqual(load(), prefs)
