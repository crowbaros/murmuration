import copy
import json
import tempfile
import unittest
from pathlib import Path

from builds import sha
from gaze_panels import (
    ANSWER,
    DESKS,
    FACE,
    FIRST,
    FRAMES,
    START,
    command,
    metadata,
    summarize,
    verify_manifest,
)


def observations():
    group = {
        "kind": 8,
        "count": 38170,
        "seed": [12, 34, 56, 1.07],
        "samples": [[i * 3181, 0, 0, 0, 0, 0, i / 12] for i in range(12)],
        "gaze": {
            "total": FACE,
            "views": [{"eyes": [0, 0], "brows": 0, "bill": 0}, copy.deepcopy(FACE)],
            "world": [0, 0.5, 1.3375, 1],
        },
    }
    return [
        {
            "frame": n,
            "time": START + (FIRST + n) / 60,
            "bands": [copy.deepcopy(group), {"kind": 0}],
        }
        for n in range(FRAMES)
    ]


class Gaze(unittest.TestCase):
    def test_same_camera_and_clock_on_both_sides_of_the_comparison(self):
        for camera in ("moving", "fixed", "shore"):
            control = command("desk", camera, False)
            framed = command("desk", camera, True)
            self.assertEqual(framed, control + ["--portrait-area", "1920x1080+0+1480"])
            self.assertIn("1920x1080+0+1480,1440x2560+1984+0", framed)
            self.assertEqual("--locked" in framed, camera != "moving")
            self.assertEqual("lookout" in framed, camera == "shore")
            self.assertNotIn("awakening", framed)
            at = float(framed[framed.index("--at") + 1])
            self.assertAlmostEqual(at + (840 - FIRST) / 60, 386543.55)

    def test_the_answer_follows_the_turn_over_the_same_sunset_from_both_cameras(self):
        for camera, cue in (
            ("moving", "answer"),
            ("shore", "lookout"),
            ("fixed", None),
        ):
            flags = command("desk", camera, True, ANSWER)
            self.assertEqual("--locked" in flags, camera != "moving")
            self.assertEqual(
                flags[flags.index("--cue") + 1] if "--cue" in flags else None, cue
            )
            start = float(flags[flags.index("--at") + 1])
            self.assertAlmostEqual(start + (7989 - 7787) / 60, 1810661.15)
            self.assertEqual(flags[-2:], ["--portrait-area", "1920x1080+0+1480"])
        rows = observations()
        with self.assertRaises(ValueError):
            summarize(rows, 2, ANSWER)
        for n, row in enumerate(rows):
            row["time"] = 1810528 + (7787 + n) / 60
        self.assertEqual(summarize(rows, 2, ANSWER)["whole_panel"], 2)
        with self.assertRaises(ValueError):
            summarize(rows, 2)

    def test_a_turn_from_another_evening_cannot_supply_the_sunset_record(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            table = root / "gaze.csv"
            table.write_text("layout,camera,framing\n")
            record = root / "gaze.json"
            info = dict(metadata(table, ANSWER), native="1" * 64, pack="2" * 64)
            self.assertEqual(info["cue"], "answer")
            record.write_text(json.dumps(info))
            verify_manifest(record, table, ANSWER)
            with self.assertRaises(ValueError):
                verify_manifest(record, table)
            info["cue"] = "gaze"
            record.write_text(json.dumps(info))
            with self.assertRaises(ValueError):
                verify_manifest(record, table, ANSWER)

    def test_a_shift_of_the_camera_is_separate_from_a_change_of_course(self):
        rows = observations()
        still = summarize(rows, 2)
        self.assertEqual(still["camera_frames"], 1)
        rows[56]["bands"][0]["gaze"]["world"][0] = 0.29
        moved = summarize(rows, 2)
        self.assertEqual(moved["camera_frames"], 2)
        self.assertNotEqual(still["camera_sha256"], moved["camera_sha256"])
        self.assertEqual(still["whole_panel"], moved["whole_panel"])
        for bad in ([1, 2, 3], [0, 0, -1, 2], [0, 0, 1, float("nan")]):
            rows[56]["bands"][0]["gaze"]["world"] = bad
            with self.assertRaises(ValueError):
                summarize(rows, 2)

    def test_missing_a_single_eye_bird_differs_from_splitting_the_face(self):
        rows = observations()
        result = summarize(rows, 2)
        self.assertEqual(result["whole_panel"], 2)
        self.assertEqual(result["incomplete_frames"], 0)
        self.assertEqual(result["lost_eye_frames"], 0)
        for index in (0, FRAMES - 1):
            face = rows[index]["bands"][0]["gaze"]
            face["views"][1]["eyes"][0] -= 1
        rows[0]["bands"][0]["gaze"]["views"][0]["eyes"][0] = 1
        result = summarize(rows, 2)
        self.assertEqual(result["whole_panel"], 0)
        self.assertEqual(result["incomplete_frames"], 2)
        self.assertEqual(result["lost_eye_frames"], 1)
        self.assertEqual(result["most_eyes_lost"], 1)
        self.assertEqual(result["most_features_lost"], 1)

    def test_a_whole_face_changing_panels_does_not_count_as_a_hold(self):
        rows = observations()
        rows[99]["bands"][0]["gaze"]["views"].reverse()
        result = summarize(rows, 2)
        self.assertEqual(result["whole_panel"], 0)
        self.assertEqual(result["incomplete_frames"], 0)

    def test_incomplete_or_inconsistent_projections_are_rejected(self):
        for field, value in [
            ("eyes", [821, 820]),
            ("bill", -1),
            ("brows", 0.5),
        ]:
            rows = observations()
            rows[55]["bands"][0]["gaze"]["views"][1][field] = value
            with self.assertRaises(ValueError):
                summarize(rows, 2)
        rows = observations()
        for field, value in [("frame", 7), ("time", START), ("bands", [])]:
            bad = rows.copy()
            bad[0] = {**bad[0], field: value}
            with self.assertRaises(ValueError):
                summarize(bad, 2)
        with self.assertRaises(ValueError):
            summarize(rows[:-1], 2)
        with self.assertRaises(ValueError):
            summarize(rows, 3)
        rows[5]["bands"][0]["samples"][0][-1] = 0.1
        with self.assertRaises(ValueError):
            summarize(rows, 2)

    def test_twelve_copies_of_a_single_path_are_not_twelve_identities(self):
        rows = observations()
        for row in rows:
            samples = row["bands"][0]["samples"]
            samples[5] = samples[0]
        with self.assertRaises(ValueError):
            summarize(rows, 2)

    def test_offline_verification_checks_the_camera_clock_and_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            table = root / "gaze.csv"
            table.write_text("layout,camera,framing\n")
            record = root / "gaze.json"
            metadata = {
                "native": "1" * 64,
                "pack": "2" * 64,
                "table": sha(table),
                "layouts": DESKS,
                "first": FIRST,
                "frames": FRAMES,
                "start": START,
                "rate": 60,
                "cameras": ["moving", "fixed", "shore"],
            }
            record.write_text(json.dumps(metadata))
            verify_manifest(record, table)
            for key, value in [
                ("native", "changed"),
                ("pack", "0" * 63),
                ("table", "0" * 64),
                ("layouts", {**DESKS, "desk": DESKS["reverse"]}),
                ("first", FIRST + 1),
                ("rate", 30),
                ("cameras", ["moving", "shore"]),
                ("start", START + 2),
            ]:
                record.write_text(json.dumps({**metadata, key: value}))
                with self.assertRaises(ValueError, msg=key):
                    verify_manifest(record, table)
