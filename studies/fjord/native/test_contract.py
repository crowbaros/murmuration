import unittest

from check_contract import check_guide

GUIDE = """
Use `--snapshot-mark` to return the time with a picture.

| JSON object | Fields |
| --- | --- |
| `fjord --studio-info` | `options`, `paused_step_fps` |
| `fjord inspect` | `version`, `files` |
| `files[]` | `name`, `sha256` |
"""


class PlayerGuide(unittest.TestCase):
    def setUp(self):
        self.info = {"options": ["--snapshot-mark"], "paused_step_fps": 30}
        self.manifest = {
            "version": 2,
            "files": [{"name": "tracks.bin", "sha256": "abc"}],
        }

    def test_only_a_complete_option_name_counts(self):
        check_guide(GUIDE, self.info, self.manifest)
        self.info["options"].append("--snapshot")
        with self.assertRaisesRegex(ValueError, "--snapshot"):
            check_guide(GUIDE, self.info, self.manifest)

    def test_new_and_obsolete_fields_identify_the_changed_interface(self):
        for change, label in (
            (GUIDE.replace("`paused_step_fps`", "`old_fps`"), "paused_step_fps"),
            (GUIDE.replace("`version`, ", ""), "version"),
            (GUIDE.replace("`sha256`", "`sha256`, `url`"), "url"),
        ):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, label):
                check_guide(change, self.info, self.manifest)

    def test_later_entries_cannot_add_an_undocumented_field(self):
        self.manifest["files"].append({"name": "moon.webp", "sha256": "def", "url": ""})
        with self.assertRaisesRegex(ValueError, "url"):
            check_guide(GUIDE, self.info, self.manifest)
