import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import assets


class Packer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.destination = self.root / "Fjord.pack"
        self.destination.write_bytes(b"last good edition")
        for name in assets.ASSETS:
            (self.root / name).write_bytes(name.encode())
        self.first = self.root / assets.ASSETS[0]

    def refused(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            assets.build(self.root, self.destination)
        self.assertEqual(self.destination.read_bytes(), b"last good edition")

    def test_missing_empty_and_linked_sources(self):
        self.first.write_bytes(b"")
        self.refused("invalid size")
        self.first.unlink()
        self.refused("expected a local file")
        self.first.symlink_to(assets.ASSETS[-1])
        self.refused("expected a local file")

    @patch.object(assets, "MIB", 64)
    def test_entry_and_decoded_budgets_before_compression(self):
        self.first.write_bytes(bytes(32 * assets.MIB + 1))
        self.refused("invalid size")
        for name in assets.ASSETS[:5]:
            (self.root / name).write_bytes(bytes(32 * assets.MIB))
        self.refused(f"invalid size for {assets.ASSETS[5]}")

    @patch.object(assets, "MIB", 64)
    def test_container_includes_the_manifest(self):
        self.refused("pack exceeds the player budget")
