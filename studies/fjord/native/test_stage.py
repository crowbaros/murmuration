import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import notices
import stage


class Pair(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.pack = self.root / "world"
        self.pack.write_bytes(b"example pack")
        self.player = self.root / "player"
        self.output = self.root / "candidate"
        self.record = json.loads(
            (stage.HERE / "evidence/pair/2026-12-18.json").read_text()
        )
        self.record["Cargo.lock"] = stage.digest(stage.HERE / "Cargo.lock")
        self.record["Fjord.pack"] = stage.digest(self.pack)
        self.mock_player()

    def mock_player(self, ready=stage.READY, version=2, status=0):
        self.player.write_text(f"""#!{sys.executable}
import json
import os
import sys
from pathlib import Path

if sys.argv[1:] == ["inspect"]:
    assert Path(__file__).with_name("Fjord.pack").read_bytes() == b"example pack"
    print(json.dumps({{"version": {version}, "id": "murmuration.fjord", "pack_version": 1}}))
else:
    assert sys.argv[1:] == ["watch", "--desktop-v1"]
    os.write(1, {ready!r}[:3])
    os.write(1, {ready!r}[3:])
    assert os.read(0, 1) == b""
    sys.exit({status})
""")
        self.record["fjord"] = stage.digest(self.player)

    def build_pair(self):
        stage.stage(self.record, self.player, self.pack, self.output)

    @patch.object(notices, "collect")
    def test_exact_pins_adjacent_world_and_rollback(self, collect):
        self.build_pair()
        collect.assert_called_once()
        pins = (
            f"{self.record['fjord']}  fjord\n{self.record['Fjord.pack']}  Fjord.pack\n"
        )
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.output / "pair.sha256").read_text(), pins)
        self.assertEqual(
            json.loads((self.output / "Fjord.json").read_text())["version"], 2
        )
        self.assertEqual(
            json.loads((self.output / "edition.json").read_text()), self.record
        )
        self.assertTrue((self.output / "LICENSE").is_file())
        with self.assertRaises(FileExistsError):
            self.build_pair()
        self.assertEqual((self.output / "pair.sha256").read_text(), pins)

    @patch.object(stage, "check_player")
    def test_both_digests_and_lock_checked_before_execution(self, check):
        for name in ("fjord", "Fjord.pack", "Cargo.lock"):
            with self.subTest(name=name), patch.dict(self.record, {name: "0" * 64}):
                with self.assertRaises(ValueError):
                    self.build_pair()
                self.assertFalse(self.output.exists())
        self.pack.rename(self.root / "original")
        self.pack.symlink_to("original")
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.build_pair()
        check.assert_not_called()

    def test_legacy_world_bad_handshakes_and_failed_cancellation(self):
        for prefs in (
            {"version": 1},
            {"ready": b"murmuration/2 ready\n"},
            {"ready": b""},
            {"ready": stage.READY + b"extra"},
            {"status": 1},
        ):
            with self.subTest(**prefs):
                self.mock_player(**prefs)
                with self.assertRaises(ValueError):
                    self.build_pair()
                self.assertFalse(self.output.exists())

    @patch.object(stage.select, "select", return_value=([], [], []))
    def test_ignored_greeting_fails_closed(self, _select):
        with self.assertRaisesRegex(ValueError, "timed out"):
            self.build_pair()
        self.assertFalse(self.output.exists())

    def test_no_partial_pins_on_failed_notices(self):
        def fail(_here, _record, dest):
            self.assertFalse((dest / "pair.sha256").exists())
            raise OSError("archive missing")

        with patch.object(notices, "collect", fail), self.assertRaises(OSError):
            self.build_pair()
        self.assertFalse(self.output.exists())

    def test_a_changed_lockfile_cannot_be_published_with_old_pins(self):
        local = self.root / "studies/fjord/native"
        local.mkdir(parents=True)
        (self.root / "LICENSE").write_text("test licence")
        lock = local / "Cargo.lock"
        lock.write_bytes((stage.HERE / "Cargo.lock").read_bytes())

        def change(_here, _record, _dest):
            lock.write_bytes(b"new checkout")

        with (
            patch.object(stage, "HERE", local),
            patch.object(notices, "collect", change),
            self.assertRaisesRegex(ValueError, "lockfile"),
        ):
            self.build_pair()
        self.assertFalse(self.output.exists())

    def test_missing_dependency_notices_block_completion(self):
        pkg = {
            "source": notices.REGISTRY,
            "license": "MIT",
            "name": "example",
            "version": "1",
            "manifest_path": str(self.root / "src/index/example-1/Cargo.toml"),
        }
        locked = {("example", "1"): "0" * 64}
        with (
            patch.object(
                notices,
                "read_crate",
                return_value={"example-1/vendor/LICENSE": b"nested"},
            ),
            self.assertRaisesRegex(ValueError, "missing notice"),
        ):
            notices.inventory([pkg], locked, self.root)
        with patch.object(
            notices, "read_crate", return_value={"example-1/LICENSE": b"here"}
        ):
            texts = notices.inventory([pkg], locked, self.root)
            self.assertIn(b"https://crates.io/crates/example/1", texts["example-1"])
            self.assertIn(locked["example", "1"].encode(), texts["example-1"])
            self.assertEqual(texts["example-1/LICENSE"], b"here")

    def test_notice_bytes_from_verified_archives_including_nested_code(self):
        package = self.root / "example.crate"
        with tarfile.open(package, "w:gz") as archive:
            for name in (
                "example/LICENSE",
                "example/src/LICENSE-MIT",
                "example/src/code",
            ):
                info = tarfile.TarInfo(name)
                info.size = 4
                archive.addfile(info, io.BytesIO(b"text"))
        checksum = hashlib.sha256(package.read_bytes()).hexdigest()
        self.assertEqual(
            notices.read_crate(package, checksum),
            {"example/LICENSE": b"text", "example/src/LICENSE-MIT": b"text"},
        )
        package.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "registry digest"):
            notices.read_crate(package, checksum)
