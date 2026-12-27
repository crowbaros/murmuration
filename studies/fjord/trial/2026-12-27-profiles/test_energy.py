"""Exercise the power comparison with the archived flight settings and synthetic samples."""

import json
import tarfile
import unittest
from pathlib import Path
from unittest.mock import patch

import energy

BASE = Path(__file__).resolve().parent


class ProfileChecks(unittest.TestCase):
    def test_declared_frame_cap_flock_and_build(self):
        build = json.loads(
            (BASE / "../../native/evidence/pair/2026-12-27-screens.json").read_text()
        )
        with tarfile.open(BASE / "readings.tar.xz") as archive:
            meta = json.load(archive.extractfile("eco-1/visit.json"))
        energy.validate(meta, build, 1024, 30, 300)
        for key, value in [
            ("binary", "b" * 64),
            ("pack", "c" * 64),
            ("warmup", 2),
            ("seconds", 1200),
            ("baseline_samples", 59),
            ("has_sensors", False),
            ("captures_s", {"one": 10}),
            ("modes", []),
            ("flight", meta["flight"] + ["--natural"]),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                energy.validate({**meta, key: value}, build, 1024, 30, 300)
        for setting in ((1024, 60, 300), (2048, 30, 300), (1024, 30, 1200)):
            with self.subTest(setting=setting), self.assertRaises(ValueError):
                energy.validate(meta, build, *setting)

    def test_the_last_half_minute_can_change_the_estimate(self):
        def fixture(path):
            if path.name == "ambient.csv":
                return [{"watts": x} for x in [22] * 30 + [10] * 30]
            return [{"watts": x} for x in [83] * 60 + [47] * 300]

        with (
            patch.object(energy, "rows", fixture),
            patch.object(energy, "costs") as costs,
        ):
            result = energy.power(BASE, {})
            costs.assert_called_once_with(BASE, {})
        self.assertEqual(
            result,
            {
                "board_w": 47,
                "ambient_w": 16,
                "last30_w": 10,
                "extra_w": 31,
                "extra_last30_w": 37,
            },
        )

    def test_late_sample_keeps_its_slot_number(self):
        def rows(path):
            if path.name == "process.csv":
                return [{"elapsed_s": value} for value in (0.1, 2.2, 2.3)]
            return [{"seconds": value} for value in (0.1, 1.9)]

        with patch.object(energy, "rows", rows):
            result = energy.sampling(
                BASE, {"baseline_samples": 2, "warmup": 1, "seconds": 1}
            )
        self.assertEqual(result["process_out_of_slot"], 1)
        self.assertEqual(result["process_max_lag_s"], 1.2)
        self.assertEqual(result["sensors_out_of_slot"], 0)

    def test_length_of_a_delay_above_allowance_and_position_in_log(self):
        intervals = [(59, 10.0), (60, 30.0), (61, 1000.0)]
        delay = energy.delays(intervals, 50)
        self.assertAlmostEqual(delay["span_s"], 1.04)
        self.assertAlmostEqual(delay["excess_s"], 0.98)
        split = energy.flushes(intervals, 50)
        self.assertEqual(split["after_hitches"], 1)
        self.assertEqual(split["other_hitches"], 0)
        self.assertAlmostEqual(split["after_excess_s"], 0.975)

    def test_difference_is_relative_to_the_second_setting(self):
        rows = {
            name: {"board_w": w, "extra_w": w - 10, "extra_last30_w": w - 22}
            for name, w in [("a", 22), ("b", 40)]
        }
        result = energy.compare("effect", "a", "b", 1200, rows)
        self.assertEqual(
            (result["extra_w"], result["extra_wh"], result["extra_pct"]), (18, 6, 60)
        )
        self.assertIsNone(
            energy.compare("effect", "b", "a", 1200, rows)["extra_last30_pct"]
        )


if __name__ == "__main__":
    unittest.main()
