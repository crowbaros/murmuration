"""Keep the original scenes with their films and select proven replays for a newer kit."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import watch

PAIRS = watch.HERE.parents[1] / "native/evidence/pair"


class StudioReplay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = Path(folder.name) / "Review #1"
        self.player = self.kit / "player"
        self.player.mkdir(parents=True)
        self.launcher = self.kit / "Studio"
        self.launcher.touch(mode=0o700)

    def rebuilt(self, folder="passage"):
        # Local builds can carry a different source revision even when
        # all flight and pack identifiers are unchanged.
        record = json.loads((PAIRS / "2026-12-29-passage.json").read_bytes())
        record["revision"] = "a" * 40
        (self.player / "edition.json").write_text(json.dumps(record))
        openings = self.kit / "scenes"
        openings.mkdir()
        for name, shot in (("divide", "Ridge"), ("spring-thaw", "Return")):
            path = watch.HERE / "scenes" / folder / f"{shot}-Moving.json"
            scene = json.loads(path.read_bytes())
            if name == "spring-thaw":
                del scene["mark"]
            (openings / f"{name}.json").write_text(json.dumps(scene))
        return openings

    def test_rebuilt_kit_uses_the_recorded_flights(self):
        self.rebuilt()
        self.assertEqual(self.select(None), watch.HERE / "scenes/passage")

    def test_only_matching_bundled_clocks_receive_half_frame_marks(self):
        self.rebuilt()
        self.assertFalse(watch.half_frames(self.launcher))
        timebase = self.kit / "timebase.json"
        for fps, parts in [(60, 100), (30, 10), (30, 100)]:
            timebase.write_text(json.dumps({"fps": fps, "subframes": parts}))
            self.assertEqual(
                watch.half_frames(self.launcher), (fps, parts) == (30, 100)
            )
        (self.player / "edition.json").unlink()
        self.assertFalse(watch.half_frames(self.launcher))

    def test_a_saved_scene_finds_the_first_and_last_exposure_of_each_cut(self):
        path = self.kit / "Hold this picture.json"
        for edition in ("", "passage"):
            for cut in watch.cuts():
                for camera in ("Moving", "Shore"):
                    folder = watch.HERE / "scenes" / edition
                    scene = folder / f"{cut['scene']}-{camera}.json"
                    data = json.loads(scene.read_bytes())
                    self.assertEqual(watch.locate(scene), (camera, cut["mark"]))
                    for n in (cut["start"], cut["start"] + 1, cut["end"] - 1):
                        frame = 60 * cut["first"] + n - cut["start"]
                        mark = f"{frame // 3600}:{frame // 60 % 60:02}:{frame // 2 % 30:02}"
                        if frame % 2:
                            mark += ".50"
                        path.write_text(json.dumps(dict(data, mark=mark)))
                        self.assertEqual(watch.locate(path), (camera, n))

    def test_a_different_flight_or_intermediate_exposure_never_rounds_into_a_cut(self):
        scene = watch.HERE / "scenes/passage/Dusk-Shore.json"
        data = json.loads(scene.read_bytes())
        path = self.kit / "Unknown.json"
        for change in (
            {"mark": "0:07:29.50"},
            {"mark": "0:17:00"},
            {"mark": "0:12:00.49"},
            {"mark": "0:12.017"},
            {"mark": "12"},
            {"mark": None},
            {"mark": "0:12:00.50", "locked": 1},
            {"seed": 123},
            {"flight": "0" * 64},
            {"pack": "0" * 64},
            {"extra": True},
        ):
            path.write_text(json.dumps(dict(data, **change)))
            with self.subTest(change=change), self.assertRaises(ValueError):
                watch.locate(path)
        path.write_text(" " * 8192 + scene.read_text())
        with self.assertRaises(ValueError):
            watch.locate(path)

    def test_a_reopened_scene_uses_only_the_checked_movies_and_local_studio(self):
        scene = watch.HERE / "scenes/Dusk-Shore.json"
        path = self.kit / "Frame #1.json"
        path.write_text(
            json.dumps(dict(json.loads(scene.read_bytes()), mark="0:12:00.50"))
        )
        self.rebuilt()
        args = ["watch.py", "--scene", str(path), "--studio", str(self.launcher)]
        with (
            patch.object(sys, "argv", args),
            patch.object(watch.os, "execvpe") as start,
        ):
            watch.main()
        _, command, env = start.call_args.args
        self.assertIn("--start=22.016667", command)
        self.assertEqual(Path(command[-1]), watch.HERE / "Shore.mp4")
        self.assertNotIn(str(path), " ".join(map(str, command)))
        plan = json.loads(env["MURMURATION_MINUTE"])
        self.assertEqual(Path(plan["scenes"]), watch.HERE / "scenes/passage")
        self.assertNotIn(str(path), env["MURMURATION_MINUTE"])

    def test_rebuilt_light_kit_keeps_both_original_flights(self):
        self.rebuilt("")
        self.assertEqual(self.select(None), watch.HERE / "scenes")

    def test_rebuilt_kit_cannot_mix_a_different_season_or_pack(self):
        openings = self.rebuilt()
        path = openings / "spring-thaw.json"
        original = json.loads(path.read_bytes())
        for key in ("flight", "pack"):
            with self.subTest(key=key):
                path.write_text(json.dumps({**original, key: "0" * 64}))
                with self.assertRaisesRegex(ValueError, "matching"):
                    watch.scenes_for(self.launcher)

    def test_link_to_studio_uses_the_directory_of_the_kit(self):
        # Studio looks up its own files relative to the invoked path.
        link = self.kit.parent / "Watch from here"
        link.symlink_to(self.launcher)
        (self.player / "edition.json").write_bytes(
            (PAIRS / "2026-12-29-passage.json").read_bytes()
        )
        with (
            patch.object(sys, "argv", ["watch.py", "--studio", str(link)]),
            patch.object(watch.os, "execvpe") as start,
        ):
            watch.main()
        plan = json.loads(start.call_args.args[2]["MURMURATION_MINUTE"])
        self.assertEqual(plan["studio"], str(self.launcher))
        self.assertEqual(Path(plan["scenes"]), watch.HERE / "scenes/passage")

    def test_unbundled_link_keeps_its_invoked_name(self):
        alias = self.kit.parent / "Custom launcher"
        alias.symlink_to(self.launcher)
        self.assertEqual(watch.studio_launcher(alias), alias)

    def test_player_manifest_and_scenes_must_use_one_pack(self):
        self.rebuilt()
        record = self.player / "edition.json"
        doc = json.loads(record.read_bytes())
        doc["Fjord.pack"] = "0" * 64
        record.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "matching"):
            watch.scenes_for(self.launcher)

    def select(self, build):
        if build:
            (self.player / "edition.json").write_bytes(
                (PAIRS / f"2026-12-29-{build}.json").read_bytes()
            )
        with (
            patch.object(sys, "argv", ["watch.py", "--studio", str(self.launcher)]),
            patch.object(watch.os, "execvpe") as start,
        ):
            watch.main()
        start.assert_called_once()
        plan = json.loads(start.call_args.args[2]["MURMURATION_MINUTE"])
        self.assertEqual(plan["studio"], str(self.launcher))
        self.assertEqual(plan["cuts"], list(watch.cuts()))
        return Path(plan["scenes"])

    def test_modified_passage_scene_is_rejected_before_playback(self):
        # Only the replays are different. The valid original must not mask damage.
        root = self.kit / "Study"
        (root / "scenes/passage").mkdir(parents=True)
        for file in ("Moving.mp4", "Shore.mp4"):
            (root / file).touch()
        pins = []
        for cut in watch.cuts():
            for camera in ("Moving", "Shore"):
                name = f"{cut['scene']}-{camera}.json"
                for folder in ("scenes", "scenes/passage"):
                    file = root / folder / name
                    file.write_bytes((watch.HERE / folder / name).read_bytes())
        for file in sorted(root.rglob("*")):
            if file.is_file():
                pins.append(
                    f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.relative_to(root)}\n"
                )
        (root / "SHA256SUMS").write_text("".join(pins))
        (root / "scenes/passage/Ridge-Shore.json").write_text("{}")
        with patch.object(watch, "HERE", root):
            watch.check_files(root / "scenes")
            with self.assertRaisesRegex(ValueError, "passage/Ridge-Shore"):
                watch.check_files(root / "scenes/passage")

    def test_both_passage_builds_use_the_verified_scenes(self):
        for target in ("passage", "passage-void"):
            with self.subTest(target=target):
                self.assertEqual(self.select(target), watch.HERE / "scenes/passage")

    def test_the_original_kit_and_external_launchers_still_use_the_recorded_scenes(
        self,
    ):
        for target in (None, "low-light", "low-light-void"):
            with self.subTest(target=target):
                self.assertEqual(self.select(target), watch.HERE / "scenes")


if __name__ == "__main__":
    unittest.main()
