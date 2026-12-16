import configparser
import json
import math
import tempfile
import unittest
from bisect import bisect_right
from itertools import pairwise
from pathlib import Path

import author
import timeline
from choreography import CAMERAS, FPS, SECONDS, framing, membrane


def at(curve, tick):
    n = bisect_right(curve, (tick, math.inf))
    if n == len(curve):
        return curve[-1][1]
    a, b = curve[n - 1 : n + 1]
    u = (tick - a[0]) / (b[0] - a[0])
    if a[2] is None:
        return a[1] + (b[1] - a[1]) * u
    scale = (b[0] - a[0]) / 3
    controls = [a[1], a[1] + scale * a[2], b[1] - scale * b[2], b[1]]
    while len(controls) > 1:
        controls = [(1 - u) * p + u * q for p, q in pairwise(controls)]
    return controls[0]


class Sequencer(unittest.TestCase):
    def test_the_editor_reads_the_offline_default_in_its_settings_category(self):
        config = configparser.ConfigParser(strict=False)
        config.read(author.HERE / "Lookout/Config/DefaultEditorSettings.ini")
        self.assertFalse(
            config.getboolean(
                "/Script/UnrealEd.AnalyticsPrivacySettings", "bSendUsageData"
            )
        )

    def test_all_camera_channels_match_the_capture_at_each_half_frame(self):
        rate = timeline.TICKS
        self.assertEqual(rate % (2 * FPS), 0)
        for track in CAMERAS:
            with self.subTest(track=track):
                curves = timeline.curves(track)
                self.assertEqual(
                    set(curves),
                    {
                        "X",
                        "Y",
                        "Z",
                        "Roll",
                        "Pitch",
                        "Yaw",
                        "CurrentFocalLength",
                        "FocusSettings.ManualFocusDistance",
                        "CurrentAperture",
                        "Blink",
                        "Elapsed",
                    },
                )
                for key, channel in curves.items():
                    ticks = [k[0] for k in channel]
                    self.assertEqual(ticks, sorted(set(ticks)))
                    self.assertEqual((ticks[0], ticks[-1]), (0, rate * SECONDS))
                    self.assertLess(len(ticks), 50)
                    if track != "moving" and key != "Blink":
                        self.assertEqual(len(ticks), 2)
                for tick in range(0, rate * SECONDS + 1, rate // (2 * FPS)):
                    time = tick / rate
                    shot = framing(time, track)
                    value = {
                        name: at(channel, tick) for name, channel in curves.items()
                    }
                    eye = tuple(value[axis] for axis in "XYZ")
                    self.assertLess(math.dist(eye, shot.eye), 0.002)
                    yaw, pitch = map(math.radians, (value["Yaw"], value["Pitch"]))
                    self.assertEqual(value["Roll"], 0)
                    sight = (
                        math.cos(pitch) * math.cos(yaw),
                        math.cos(pitch) * math.sin(yaw),
                        math.sin(pitch),
                    )
                    target = tuple(
                        p + u * math.dist(eye, shot.target)
                        for p, u in zip(eye, sight, strict=True)
                    )
                    self.assertLess(math.dist(target, shot.target), 0.002)
                    self.assertAlmostEqual(
                        value["CurrentFocalLength"], shot.focal, delta=0.001
                    )
                    self.assertAlmostEqual(
                        value["FocusSettings.ManualFocusDistance"],
                        shot.focus,
                        delta=0.001,
                    )
                    self.assertAlmostEqual(value["CurrentAperture"], shot.aperture)
                    self.assertAlmostEqual(value["Elapsed"], time, places=7)
                    self.assertAlmostEqual(value["Blink"], membrane(time), places=7)

    def test_missing_peaks_are_kept_even_when_both_ends_and_middle_agree(self):
        samples = [timeline.Key(i, float(i in (1, 7))) for i in range(9)]
        keys = timeline.simplify(samples, 0.0001)
        self.assertEqual([at(keys, t) for t in range(9)], [p[1] for p in samples])
        self.assertLess(len(keys), len(samples))

    def test_editor_copy_has_its_own_level_and_the_two_sequencer_plugins(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stage = root / "stage"
            original = stage / "Lookout"
            project = original / "Lookout.uproject"
            config = original / "Config/DefaultEngine.ini"
            level = original / "Content/Vigil/TheShore.umap"
            binary = original / "Binaries/Linux/libUnrealEditor-Lookout.so"
            for f in (
                project,
                config,
                level,
                binary,
                original / "Source/Lookout.Target.cs",
            ):
                f.parent.mkdir(exist_ok=True, parents=True)
                f.write_text("untouched")
            project.write_text(
                json.dumps(
                    {
                        "Plugins": [
                            {"Name": "PythonScriptPlugin", "Enabled": True},
                            {"Name": "SequencerScripting", "Enabled": False},
                        ]
                    }
                )
            )
            config.write_text(
                "EditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n"
            )
            copy = root / "edit"
            path = author.prepare(stage, copy)
            self.assertEqual(path, copy / "Lookout/Lookout.uproject")
            self.assertEqual(
                (copy / "first_light.py").read_bytes(),
                (author.HERE / "first_light.py").read_bytes(),
            )
            active = {
                p["Name"]
                for p in json.loads(path.read_text())["Plugins"]
                if p["Enabled"]
            }
            self.assertEqual(
                active,
                {"SequencerScripting", "LevelSequenceEditor", "PythonScriptPlugin"},
            )
            self.assertEqual(len(json.loads(path.read_text())["Plugins"]), 3)
            self.assertFalse(json.loads(project.read_text())["Plugins"][1]["Enabled"])
            self.assertEqual(
                (path.parent / "Config/DefaultEditorSettings.ini").read_bytes(),
                (author.HERE / "Lookout/Config/DefaultEditorSettings.ini").read_bytes(),
            )
            self.assertEqual(
                (path.parent / "Config/DefaultEngine.ini")
                .read_text()
                .count("/Game/Vigil/TheShore"),
                2,
            )
            self.assertNotIn("/Game/Vigil/", config.read_text())
            (path.parent / "Content/Vigil/TheShore.umap").write_text("shot")
            self.assertEqual(level.read_text(), "untouched")
            with self.assertRaises(FileExistsError):
                author.prepare(stage, copy)
            with self.assertRaises(ValueError):
                author.prepare(stage, original / "Content/New")


if __name__ == "__main__":
    unittest.main()
