import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import preview_times


class PreviewTiming(unittest.TestCase):
    def test_only_a_complete_ready_line_ends_a_request(self):
        def read(message):
            reader, writer = os.pipe()
            with os.fdopen(reader, "rb") as pipe:
                with os.fdopen(writer, "wb") as out:
                    out.write(message)
                return preview_times.ready(pipe, preview_times.monotonic())

        self.assertGreaterEqual(read(b"lead=30 total=30\nshot-ready\n"), 0)
        for message in (b"shot-ready", b"not-shot-ready\n", b"shot-forward\n"):
            with self.assertRaises(ValueError):
                read(message)

    def test_change_the_camera_without_changing_the_opening(self):
        finder, moving, fixed, again, back = preview_times.views("Winter")
        self.assertEqual((moving, finder), (again, back))
        self.assertEqual(len({s.shot_key(19.5) for s, _ in (finder, moving, fixed)}), 1)
        self.assertEqual(
            [s.fixed for s, _ in (finder, moving, fixed)], [True, False, True]
        )

    def test_compare_every_png_across_views_builds_and_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = [root / name for name in ("before", "after", "pack")]
            for path in paths:
                path.write_text(path.name)

            def compare(changed):
                order = []

                def take(player, pack, season, offset, folder):
                    order.append(player.name)
                    rows = []
                    for index, (scene, size) in enumerate(preview_times.views(season)):
                        digest = size if (len(order), index) != changed else "different"
                        rows.append(
                            {
                                "view": index,
                                "camera": scene.fixed,
                                "size": size,
                                "png_sha256": digest,
                            }
                        )
                    return rows

                with patch.object(preview_times, "take", take), patch("builtins.print"):
                    target = root / str(changed)
                    preview_times.compare(*paths, target, 2)
                self.assertEqual(
                    len((target / "previews.csv").read_text().splitlines()), 41
                )
                return order

            self.assertEqual(
                compare(None),
                [
                    "before",
                    "after",
                    "after",
                    "before",
                    "after",
                    "before",
                    "before",
                    "after",
                ],
            )
            for changed in ((1, 4), (2, 1), (5, 2)):
                with self.assertRaisesRegex(ValueError, "Picture changed"):
                    compare(changed)
