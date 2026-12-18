import math
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

import choreography as motion
import plumage
import relief
from check_motion import check


class Lens(unittest.TestCase):
    def test_on_the_shore(self):
        initial = motion.framing(0, "fixed")
        seconds = motion.SECONDS
        self.assertEqual(initial, motion.framing(seconds, "fixed"))
        self.assertEqual(initial, motion.framing(0, "moving"))
        self.assertEqual(initial, motion.framing(0.26, "moving"))
        self.assertEqual(
            motion.framing(10.48, "moving"), motion.framing(seconds, "moving")
        )
        self.assertNotEqual(initial, motion.framing(6, "moving"))
        self.assertEqual(motion.framing(0, "detail"), motion.framing(8, "detail"))

    def test_exposures(self):
        size = motion.SECONDS * motion.FPS
        rows = list(motion.samples("moving", 0, 60, size, 2))
        self.assertEqual(len(rows), 1439)
        self.assertEqual(rows[0][0], 0)
        self.assertEqual(rows[-1][0], 719 / 60)
        self.assertTrue(all(len(row) == 11 for row in rows))
        for i, (t, *rest) in enumerate(rows[::2]):
            self.assertAlmostEqual(t, i / 60)
            self.assertAlmostEqual(rest[-1], motion.membrane(t))
        self.assertEqual(
            [x[0] for x in motion.samples("fixed", 1.65, 0.25, 2, 240)][::240],
            [1.65, 5.65],
        )

    def test_blinks(self):
        shutter = np.array([motion.membrane(i / 60) for i in range(720)])
        self.assertTrue((shutter >= 0).all() and (shutter <= 1).all())
        close = np.flatnonzero(np.diff((shutter > 0.95).astype(int)) > 0) + 1
        self.assertEqual(len(close), 2)
        np.testing.assert_allclose(close, [190, 515], atol=2)
        self.assertEqual(motion.membrane(0), 0.0)
        self.assertEqual(motion.membrane(12), 0.0)

    def test_bad_interval(self):
        cases = [
            (-1, 60, 1, 1),
            (12, 60, 2, 1),
            (0, math.nan, 2, 1),
            (0, 60, 0, 2),
            (0, 60, 1, 0),
            (0, 0, 1, 2),
            (0, math.inf, 1, 1),
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                list(motion.samples("fixed", *args))
        with self.assertRaises(ValueError):
            motion.framing(0, "shore")

    def test_protect_prior_samples(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "exposure.txt"
            motion.shot(file, "moving", 0, 60, 720, 2)
            with self.assertRaises(FileExistsError):
                motion.shot(file, "fixed", 0, 60, 1, 1)
            self.assertEqual(len(file.read_text().splitlines()), 1439)

    def test_picture_check_catches_frozen_mesh(self):
        with TemporaryDirectory() as tmp:

            def crow(x):
                image = Image.new("RGB", (1200, 500), "#b9ccdb")
                ImageDraw.Draw(image).polygon(
                    [(500, 48), (x, 90), (502, 170)], fill="#121924"
                )
                file = Path(tmp) / f"{x}.png"
                image.save(file)
                return file

            a, b = crow(818), crow(789)
            self.assertEqual(check(a, b), ((819, 90), (790, 90)))
            with self.assertRaisesRegex(ValueError, "moved 0 pixels"):
                check(a, a)
            with self.assertRaisesRegex(ValueError, "head turn"):
                check(b, a)


class PackedBird(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.vertices = np.zeros(3, dtype=plumage.POINT)
        self.vertices["where"] = [[460, -100, 200], [550, -100, 200], [550, -45, 200]]
        self.vertices["normal"] = (0, 0, -127)
        self.vertices["type"] = 3 * 1024 + 21
        self.vertices["flex"][:, 1] = 127
        self.vertices["tone"] = 79
        self.vertices["attribute"] = [[-800, 20], [800, 20], [800, -100]]
        self.prepare()

    def prepare(self, indices=(0, 2, 1), shade=63):
        content = (
            struct.pack("<2I", 3, len(indices))
            + self.vertices.tobytes()
            + np.array(indices, "<u4").tobytes()
        )
        (self.root / "roost.bin").write_bytes(content)
        (self.root / "roost.ao").write_bytes(bytes([shade, 10] * 3))

    def mesh(self):
        return plumage.read_mesh(self.root, "roost")

    def test_one_mark_and_outward_normals(self):
        points, faces, normals, materials, uv, finish, paint, data = self.mesh()
        self.assertEqual(plumage.TITLES[materials.item()], "Ice")
        self.assertTrue((normals[:, 2] == 1).all())
        a, b, c = points[faces[0]]
        self.assertGreater(np.dot(np.cross(b - a, c - a), normals[0]), 0)
        np.testing.assert_allclose(uv, data["attribute"] / 16384)
        np.testing.assert_allclose(paint[:, 3], 1)
        np.testing.assert_allclose(finish[:, 0], 21)
        self.assertEqual(data.dtype.itemsize, 24)

    def test_corruption(self):
        for indices in [(0, 1), (2, 3, 4), ()]:
            with self.subTest(indices=indices), self.assertRaises(ValueError):
                self.prepare(indices)
                self.mesh()
        self.prepare(shade=64)
        with self.assertRaises(ValueError):
            self.mesh()
        self.prepare()
        (self.root / "roost.ao").write_bytes(b"")
        with self.assertRaises(ValueError):
            self.mesh()
        (self.root / "roost.bin").write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.mesh()

    def test_invalid_materials(self):
        for kind in [-1024, 31, 6 * 1024 + 21, 26, 3 * 1024 + 20]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.vertices["type"][0] = kind
                self.prepare()
                self.mesh()

    def test_all_degenerate(self):
        self.prepare((0, 0, 0))
        with self.assertRaises(ValueError):
            self.mesh()

    def test_weight_partition(self):
        points = np.resize(self.vertices, 7)
        points["where"][2, 1] = 70
        points["type"] = [
            1,
            3 * 1024 + 18,
            3 * 1024 + 18,
            2 * 1024 + 25,
            4 * 1024 + 29,
            2,
            3,
        ]
        points["flex"][:, 1] = [0, 127, 127, 127, 0, 127, 73]
        points["flex"][:, 0] = [0, 0, 0, 0, 0, 127, 91]
        groups = plumage.weights(points)
        self.assertEqual(set(groups), set(plumage.BONES))
        np.testing.assert_allclose(sum(groups.values()), 1)
        for i, key in enumerate(["Anchor", "Near", "Far", "Fan", "Anchor", "Gaze"]):
            self.assertEqual(groups[key][i], 1.0)
        self.assertEqual(set(plumage.pose(5.65)), set(groups) - {"Anchor"})

    def test_valid_charts(self):
        v = np.array([[0, 0, 0], [1, 0, 0], [0, 2, 0], [4, 0, 0]])
        mask, uv = plumage.tangent_charts(
            v, np.array([[0, 1, 2], [0, 1, 3], [0, 0, 1]])
        )
        np.testing.assert_array_equal(mask, [True, False, False])
        np.testing.assert_allclose(uv, [[[0, 0], [0.5, 0], [0, 1]]])


class Channel(unittest.TestCase):
    def test_reflection_groups_have_different_depths(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i, name in enumerate(relief.NAMES):
                np.savez(
                    root / (name + ".npz"),
                    P=np.array([[[0, 97.79, i], [-5, 97.79, -1]]]),
                )
            ridge = relief.skyline(root, 128)
            np.testing.assert_allclose(
                ridge[0, 64, :], np.array([5.32, 9.32, 15.32]) * 0.03, rtol=1e-6
            )
            np.testing.assert_allclose(ridge[0, 40, :], 0)
            np.testing.assert_array_equal(ridge[0], ridge[-1])


if __name__ == "__main__":
    unittest.main()
