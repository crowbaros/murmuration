"""Recompute the clip medians and check every sample against The Last Bird."""

import csv
import json
import lzma
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[1] / "native/evidence"
GUIDE = EVIDENCE / "flight/2026-12-28-guide"
STEPS = "clip", "later", "earlier", "other"
VIEWS = "Moving", "Shore"
METHODS = "fresh", "held"


def pictures(view):
    with (
        lzma.open(GUIDE / f"{view}.csv.xz", "rt") as original,
        lzma.open(HERE / f"{view}.csv.xz", "rt") as clip,
    ):
        source = list(csv.DictReader(original))
        rows = list(csv.DictReader(clip))
    assert len(rows) == 360 and len(source) == 900
    for i, row in enumerate(rows):
        assert row["reference_frame"] == source[i]["frame"] == str(i)
        assert row["flight_frame"] == source[i]["flight_frame"] == str(i + 24310)
        assert row["rgba_sha256"] == source[i]["flight_sha256"]
        assert bool(row["mse_earlier"]) == (i != 0)
        assert row["match"] == "nearer"
        assert float(row["mse"]) < float(row["mse_earlier"] or "inf")
        assert float(row["mse"]) < float(row["mse_later"])
    assert len({r["clip_y_sha256"] for r in rows}) == 360
    identical = sum(float(r["mse"]) == 0 for r in rows)
    lowest = min(float(r["psnr_db"]) for r in rows)
    print(
        f"{view} · 360 matched inputs · {identical} identical Y · minimum {lowest:.2f} dB"
    )


def timings():
    build = json.loads((EVIDENCE / "pair/2026-12-28-playback.json").read_text())
    with (HERE / "timings.csv").open() as source:
        rows = list(csv.DictReader(source))
    pairs = [(n, camera) for n in (1, 2, 3) for camera in VIEWS]
    order = (
        (n, v, m, s)
        for n, v in pairs
        for m in (METHODS if (n + VIEWS.index(v)) % 2 else METHODS[::-1])
        for s in STEPS
    )
    results = {}
    for key, row in zip(order, rows, strict=True):
        assert row["pack_sha256"] == build["Fjord.pack"]
        assert row["player_sha256"] == build["fjord"]
        assert key == (int(row["repeat"]), row["camera"], row["method"], row["step"])
        results[key] = row
    for view in VIEWS:
        for step in STEPS:
            hashes = {
                results[n, view, m, step]["sha256"] for n in (1, 2, 3) for m in METHODS
            }
            assert len(hashes) == 1

    for steps in [*((s,) for s in STEPS), STEPS]:
        waits = [
            [
                sum(float(results[n, v, m, s]["ready_ms"]) for s in steps) / 1000
                for n, v in pairs
            ]
            for m in METHODS
        ]
        savings = [fresh - held for fresh, held in zip(*waits, strict=True)]
        print(
            "+".join(steps),
            *(f"{median(values):.3f} s" for values in waits),
            f"· held faster in {sum(delta > 0 for delta in savings)}/6",
        )
    for step in STEPS:
        rss = [
            median(int(results[n, v, m, step]["waiting_kib"]) for n, v in pairs) / 1024
            for m in METHODS
        ]
        print(step, *(f"{value:.3f} MiB" for value in rss))


if __name__ == "__main__":
    for camera in VIEWS:
        pictures(camera)
    timings()
