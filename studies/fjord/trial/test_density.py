import copy
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from density import BANDS, projection
from measure import take


def sample(index, layers):
    return {
        "frame": index,
        "time": 628 + index / 4,
        "bands": [
            {
                "shape": 8,
                "count": count,
                "centres": count - index,
                "seed": [n],
                "samples": [[0, n, index, n + 1]],
            }
            for n, count in enumerate(BANDS * layers)
        ]
        + [{"shape": 6, "count": 8}],
    }


class Density(unittest.TestCase):
    def test_timeout_keeps_the_failed_attempt_outside_the_measurement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            opts = SimpleNamespace(output=root)
            calls = []

            def attempt(_, job, engine, env):
                calls.append((job.name, engine, env["FJORD_BANKS"]))
                (root / engine / job.name).mkdir(parents=True, exist_ok=True)
                if len(calls) == 1:
                    (root / engine / job.name / "log").write_text("timeout")
                    raise TimeoutError

            with (
                patch("measure.wayland.desktop", return_value=nullcontext({})),
                patch("measure.measure", side_effect=attempt),
                patch("builtins.print"),
            ):
                take(opts, SimpleNamespace(name="take"), "godot", {"FJORD_BANKS": "4"})
            self.assertEqual(calls, [("take", "godot", "4")] * 2)
            self.assertEqual(
                (root / "incomplete/godot/take/log").read_text(), "timeout"
            )
            self.assertFalse((root / "godot/take/log").exists())

    def test_sampled_paths_and_centres_exclude_scouts(self):
        original = [sample(i, 1) for i in range(25)]
        trial = [sample(i, 2) for i in range(25)]
        result = projection(original, trial, 2)
        self.assertEqual(
            result,
            {
                "min_centres": 200000 - 6 * 24,
                "max_centres": 200000,
                "identities": 6,
            },
        )
        for index, update in (
            (0, {"centres": 1}),
            (3, {"count": 10}),
            (3, {"seed": [0]}),
            (3, {"seed": [110]}),
            (4, {"samples": [[0, 1, 7, 2]]}),
            (4, {"samples": [[0, 4, 7, 9]]}),
            (6, {"count": 9}),
        ):
            with self.subTest(index=index, update=update):
                changed = copy.deepcopy(trial)
                changed[7]["bands"][index].update(update)
                with self.assertRaises(ValueError):
                    projection(original, changed, 2)
        with self.assertRaises(ValueError):
            projection(original, trial[:-1], 2)
        with self.assertRaises(ValueError):
            projection(original, trial, 3)


if __name__ == "__main__":
    unittest.main()
