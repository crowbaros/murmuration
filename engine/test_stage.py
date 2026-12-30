import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import tomllib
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
            (
                stage.HERE.parent
                / "studies/fjord/native/evidence/pair/2026-12-18.json"
            ).read_text()
        )
        self.record["Cargo.lock"] = stage.digest(stage.HERE / "Cargo.lock")
        self.record["Fjord.pack"] = stage.digest(self.pack)
        self.mock_player()

    def mock_player(self, ready=stage.READY, version=2, status=0, hang=False):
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
    if not {ready!r}:
        sys.exit(0)
    assert os.read(0, 1) == b""
    if {hang}:
        import time
        time.sleep(30)
    sys.exit({status})
""")
        self.record["fjord"] = stage.digest(self.player)

    def build_pair(self):
        stage.stage(self.record, self.player, self.pack, self.output)

    def release(self, output):
        return stage.stage_void(self.record, self.player, self.pack, output, self.root)

    @patch.object(stage.void_runtime, "check")
    @patch.object(notices, "collect")
    def test_void_release_repeats_and_matches_both_base_pins(self, collect, check):
        def write_notices(_here, _record, pair):
            (pair / "THIRD-PARTY.txt").write_bytes(b"crates")
            (pair / "COPYRIGHT-library.html").write_bytes(b"Rust")

        collect.side_effect = write_notices
        pins = self.release(self.output)
        pair = self.output / "pair"
        check.assert_called_once_with(pair / "fjord", self.root, record=self.record)
        archive = self.output / "fjord-void-x86_64.tar.xz"
        hashes = {}
        with tarfile.open(archive, "r:xz") as tar:
            self.assertEqual(
                tar.getnames(), sorted(path.name for path in pair.iterdir())
            )
            self.assertEqual(len(tar.getnames()), 9)
            for member in tar:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.mtime), (0, 0, 0))
                self.assertEqual((member.uname, member.gname), ("", ""))
                self.assertEqual(
                    member.mode, 0o755 if member.name == "fjord" else 0o644
                )
                data = tar.extractfile(member).read()
                self.assertEqual(data, (pair / member.name).read_bytes())
                hashes[member.name] = hashlib.sha256(data).hexdigest()
        self.assertEqual(pins["murmuration_sha256"], stage.digest(archive))
        self.assertEqual(
            pins["murmuration_files_sha256"],
            hashlib.sha256(json.dumps(hashes).encode()).hexdigest(),
        )
        self.assertEqual(
            (self.output / "archive.sha256").read_text(),
            f"{stage.digest(archive)}  {archive.name}\n",
        )
        self.assertEqual(
            (self.output / "files.sha256").read_text(),
            "".join(f"{value}  {name}\n" for name, value in hashes.items()),
        )
        self.assertEqual(self.release(self.root / "repeat"), pins)
        with self.assertRaises(FileExistsError):
            self.release(self.output)
        self.assertEqual(stage.digest(archive), pins["murmuration_sha256"])

    @patch.object(stage, "check_player")
    def test_void_mismatch_precedes_execution(self, run):
        with self.assertRaisesRegex(ValueError, "VOID_SYSROOT"):
            stage.stage_void(self.record, self.player, self.pack, self.output, None)
        self.assertFalse(self.output.exists())
        with (
            patch.object(stage.void_runtime, "check", side_effect=ValueError("Void")),
            self.assertRaisesRegex(ValueError, "Void"),
        ):
            self.release(self.output)
        run.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_archive_failure_leaves_no_release(self):
        with (
            patch.object(stage.void_runtime, "check"),
            patch.object(notices, "collect"),
            patch.object(tarfile, "open", side_effect=OSError("disk full")),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            self.release(self.output)
        self.assertFalse(self.output.exists())

    @patch.object(notices, "collect")
    def test_exact_pins_adjacent_world_and_rollback(self, collect):
        self.build_pair()
        collect.assert_called_once()
        pins = (
            f"{self.record['fjord']}  fjord\n{self.record['Fjord.pack']}  Fjord.pack\n"
        )
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.output / "pair.sha256").read_text(), pins)
        self.assertEqual((self.output / "fjord").stat().st_mode & 0o777, 0o700)
        self.assertEqual(
            stage.digest(self.output / "Cargo.lock"), self.record["Cargo.lock"]
        )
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

    @patch.object(notices, "collect")
    def test_legacy_world_bad_handshakes_and_failed_cancellation(self, collect):
        for prefs, reason in (
            ({"version": 1}, "offline Fjord"),
            ({"ready": b"murmuration/2 ready\n"}, "v1 desktop greeting"),
            ({"ready": b""}, "v1 desktop greeting"),
            ({"ready": stage.READY + b"extra"}, "cancellation"),
            ({"status": 1}, "cancellation"),
        ):
            with self.subTest(**prefs):
                self.mock_player(**prefs)
                with self.assertRaisesRegex(ValueError, reason):
                    self.build_pair()
                self.assertFalse(self.output.exists())
        collect.assert_not_called()

    def test_stalled_child_is_reaped_without_pins(self):
        self.mock_player(hang=True)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.build_pair()
        self.assertFalse(self.output.exists())

    def test_wrong_build_field_types_are_rejected_up_front(self):
        for key, bad in [
            ("compiler", 1),
            ("target", ["host"]),
            ("registry_packages", -1),
            ("registry_packages", True),
            ("registry_packages", "100"),
        ]:
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                stage.check_record(self.record | {key: bad})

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
        local = self.root / "engine"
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
        for name in (
            "vendor/LICENSE",
            "AUTHORS",
            "NOTICE.md",
            "PATENTS",
            "license.rs",
            "COPYRIGHT",
        ):
            with (
                self.subTest(name=name),
                patch.object(
                    notices, "read_crate", return_value={f"example-1/{name}": b"nested"}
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

    def test_embedded_cantarell_has_its_own_licence(self):
        locked = tomllib.loads((stage.HERE / "Cargo.lock").read_text())["package"]
        dependency = next(p for p in locked if p["name"] == "sctk-adwaita")
        pkg = dependency | {
            "license": "MIT",
            "manifest_path": str(self.root / "src/index/sctk-adwaita/Cargo.toml"),
        }
        key = (pkg["name"], pkg["version"])
        package = "-".join(key)
        wrapper = f"{package}/LICENSE"
        with patch.object(notices, "read_crate", return_value={wrapper: b"MIT"}):
            texts = notices.inventory([pkg], {key: pkg["checksum"]}, self.root)
            self.assertEqual(texts[wrapper], b"MIT")
            font = texts[f"{package}/src/title/Cantarell-Regular.ttf (OFL-1.1)"]
            self.assertIn(b"Understanding Limited", font)
            self.assertIn(b"Jakub Steiner", font)
            self.assertIn(b"SIL OPEN FONT LICENSE Version 1.1", font)
            self.assertIn(b"OTHER DEALINGS IN THE FONT SOFTWARE.", font)
            with self.assertRaisesRegex(ValueError, "Cantarell"):
                notices.inventory([pkg], {key: "0" * 64}, self.root)

    @patch.object(notices, "read_crate", return_value={})
    def test_manifest_fallbacks_are_specific_to_the_reviewed_crates(self, read):
        def package(name, version, licence):
            return {
                "source": notices.REGISTRY,
                "license": licence,
                "name": name,
                "version": version,
                "authors": ["Example"],
                "manifest_path": str(self.root / "src/index" / name / "Cargo.toml"),
            }

        profiling = package("profiling", "1.0.18", "MIT OR Apache-2.0")
        system = package("rquickjs-sys", "0.15.0", "MIT")
        js = package("rquickjs", "0.15.0", "MIT")
        webp = package("libwebp-sys", "0.9.6", "MIT")
        pkgs = [system, js, webp, profiling]
        locked = {(p["name"], p["version"]): "0" * 64 for p in pkgs}
        for pkg in [
            profiling | {"license": "MIT AND Apache-2.0"},
            system,
            system | {"license": "ISC"},
            webp | {"authors": []},
            webp | {"source": None},
        ]:
            with self.subTest(pkg=pkg), self.assertRaises(ValueError):
                notices.inventory([pkg], locked, self.root)
        (self.root / "licenses").mkdir()
        (self.root / "licenses/Apache-2.0.txt").write_text("Apache-2.0")
        template = self.root / "licenses/MIT.txt"
        template.write_text(
            "MIT License\n\nCopyright (c) <year> <copyright holders>\n\n"
            "Permission is hereby granted, free of charge, to any person"
        )
        read.side_effect = lambda path, _: (
            {"rquickjs-0.15.0/LICENSE": b"terms"}
            if path.name == "rquickjs-0.15.0.crate"
            else {}
        )
        texts = notices.inventory(pkgs, locked, self.root)
        self.assertEqual(texts["rquickjs-sys-0.15.0/MIT"], b"terms")
        self.assertEqual(texts["profiling-1.0.18/Apache-2.0"], b"Apache-2.0")
        wrapper = texts["libwebp-sys-0.9.6/wrapper"]
        self.assertIn(b"Example", wrapper)
        self.assertIn(b"Permission is hereby granted", wrapper)
        self.assertNotIn(b"<copyright holders>", wrapper)
        self.assertNotIn(b"Confirm wrapper", wrapper)
        template.write_text("unrecognised licence")
        with self.assertRaisesRegex(ValueError, "MIT template"):
            notices.inventory(pkgs, locked, self.root)

    def test_collect_uses_the_locked_host_graph_without_its_root(self):
        rust = self.root / "share/doc/rust"
        rust.mkdir(parents=True)
        (rust / "COPYRIGHT-library.html").write_bytes(b"Rust")
        pkg = {
            "id": "example",
            "name": "example",
            "version": "1",
            "source": notices.REGISTRY,
            "license": "MIT",
            "manifest_path": str(self.root / "src/index/example-1/Cargo.toml"),
        }
        graph = json.dumps(
            {"packages": [{"id": "player"}, pkg], "resolve": {"root": "player"}}
        )
        compiler = self.record["compiler"] + "\nhost: " + self.record["target"]
        (self.root / "Cargo.lock").write_text(
            '[[package]]\nname="example"\nversion="1"\n'
            f'source="{notices.REGISTRY}"\nchecksum="abc"\n'
        )
        self.output.mkdir()
        record = self.record | {"registry_packages": 1}

        def collect(**updates):
            with patch.object(
                notices.subprocess,
                "check_output",
                side_effect=[compiler, str(self.root), graph],
            ):
                notices.collect(self.root, record | updates, self.output)

        for changes in (
            {"compiler": "other"},
            {"target": "other"},
            {"registry_packages": 2},
        ):
            with self.subTest(**changes), self.assertRaises(ValueError):
                collect(**changes)
        with patch.object(
            notices, "read_crate", return_value={"example-1/LICENSE": b"example terms"}
        ) as read:
            collect()
            read.assert_called_once_with(
                self.root / "cache/index/example-1.crate", "abc"
            )
        self.assertEqual((self.output / "COPYRIGHT-library.html").read_bytes(), b"Rust")
        self.assertIn(b"example terms", (self.output / "THIRD-PARTY.txt").read_bytes())

    def test_notice_bytes_from_verified_archives_including_nested_code(self):
        package = self.root / "example.crate"
        with tarfile.open(package, "w:gz") as archive:
            entries = {
                "example/LICENSE": b"text",
                "example/src/LICENSE-MIT": b"text",
                "example/nested/MIT-LICENSE": b"text",
                "example/nested/ThirdPartyNotices.txt": b"text",
                "example/nested/LEGAL": b"text",
                "example/LICENSES/MIT-CMU.txt": b"text",
                "example/src/protocols/example.xml": b"<copyright>credit</copyright>",
                "example/protocols/core.xml": b"<copyright>credit</copyright>",
                "example/wayland.xml": b"<copyright>credit</copyright>",
                "example/src/code": b"text",
            }
            for name, body in entries.items():
                info = tarfile.TarInfo(name)
                info.size = len(body)
                archive.addfile(info, io.BytesIO(body))
        checksum = hashlib.sha256(package.read_bytes()).hexdigest()
        self.assertEqual(
            notices.read_crate(package, checksum),
            {
                "example/LICENSE": b"text",
                "example/src/LICENSE-MIT": b"text",
                "example/nested/MIT-LICENSE": b"text",
                "example/nested/ThirdPartyNotices.txt": b"text",
                "example/nested/LEGAL": b"text",
                "example/LICENSES/MIT-CMU.txt": b"text",
                "example/src/protocols/example.xml": b"<copyright>credit</copyright>",
                "example/protocols/core.xml": b"<copyright>credit</copyright>",
                "example/wayland.xml": b"<copyright>credit</copyright>",
            },
        )
        package.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "registry digest"):
            notices.read_crate(package, checksum)
