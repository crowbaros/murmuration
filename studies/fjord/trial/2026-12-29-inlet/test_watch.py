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
