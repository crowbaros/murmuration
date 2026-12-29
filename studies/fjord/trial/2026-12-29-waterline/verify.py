"""Recount the inspected stretches and recover the high-frequency water measurements."""

import csv
import lzma
import re
from collections import Counter
from itertools import groupby
from math import sqrt
from pathlib import Path
from statistics import fmean, median

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1] / "native/evidence/pair/2026-12-29-studio"
TAKES = ("earlier", "revised")


def table(name):
    with lzma.open(HERE / "tables" / f"{name}.csv.xz", "rt") as f:
        yield from csv.DictReader(f)


def reading(row, i):
    n, y, width, y4, step, band, left, support = (
        int(row[k])
        for k in (
            "frame",
            "row",
            "columns",
            "step_row",
            "step_count",
            "band_row",
            "left",
            "support",
        )
    )
    assert n == i and all(378 <= k < 1008 for k in (y, y4, band))
    assert 0 <= left <= 1728
    assert 0 <= support <= 192 and support <= width <= step <= 1920
    return i, width, support


def inlet():
    totals = Counter()
    checked = set()
    for (camera, take), group in groupby(
        table("inlet"), lambda r: (r["camera"], r["take"])
    ):
        assert camera in ("Moving", "Shore") and take in TAKES
        assert (camera, take) not in checked
        checked.add((camera, take))
        scores = [reading(row, i) for i, row in enumerate(group)]
        assert len(scores) == 1080
        for name, span in (
            ("Dark water", scores[:540]),
            ("White ribbon", scores[540:]),
        ):
            measures = [k for _, _, k in span]
            print(
                name,
                camera,
                take,
                "local median and peak",
                median(measures),
                max(measures),
            )
        totals[take, "row"] += sum(w >= 192 for _, w, _ in scores)
        totals[take, "local"] += sum(s >= 96 for _, _, s in scores)
        totals[take, "frames"] += len(scores)
    assert len(checked) == 4
    assert [totals[t, k] for t in TAKES for k in ("frames", "row", "local")] == [
        2160,
        1413,
        1710,
        2160,
        0,
        0,
    ]


def sections(scores, column, threshold):
    runs = []
    for r in scores:
        if r[column] >= threshold:
            if not runs or r[0] - runs[-1][-1][0] > 30:
                runs.append([])
            runs[-1].append(r)
    return runs


def library():
    with (KIT / "films.csv").open() as f:
        films = list(csv.DictReader(f))
    with (KIT / "edits.csv").open() as f:
        cuts = list(csv.DictReader(f))
    assert len(films) == 34 and len(cuts) == 130
    # The programme-local track numbers start at one again for each viewer.
    assert len({(r["programme"], r["film"]) for r in films}) == len(films)
    inspected = []
    total = Counter()
    tracks = groupby(table("films"), lambda r: int(r["track"]))
    for i, (record, (track, rows)) in enumerate(zip(films, tracks, strict=True), 1):
        assert i == track
        data = [reading(row, n) for n, row in enumerate(rows)]
        assert len(data) == int(record["frames"])
        high = max(data, key=lambda r: r[1])
        offset = 0
        for cut in cuts:
            if (cut["programme"], cut["film"]) != (record["programme"], record["film"]):
                continue
            assert int(cut["start"]) == offset
            end = offset + int(cut["frames"])
            seq = data[offset:end]
            total["cuts"] += 1
            total["frames"] += len(seq)
            total["both"] += sum(w >= 192 and s >= 96 for _, w, s in seq)
            for label, column, threshold in (("row", 1, 192), ("local", 2, 96)):
                runs = sections(seq, column, threshold)
                total[label] += sum(map(len, runs))
                total[label + " runs"] += len(runs)
                if label == "row" and high[1] < 192 and offset <= high[0] < end:
                    runs = [[high]]
                for run in runs:
                    # Keep a picture from every occupied five-second bin in this run.
                    for _, block in groupby(
                        run, lambda r, anchor=run[0][0]: (r[0] - anchor) // 150
                    ):
                        best = max(block, key=lambda r, c=column: r[c])
                        inspected.append((label, track, cut["shot"], best[0]))
            offset = end
        assert offset == len(data)
    checked = [
        (r["test"], int(r["track"]), r["shot"], int(r["frame"]))
        for r in table("inspected")
    ]
    assert sorted(inspected) == sorted(checked)
    assert len({(track, frame) for _, track, _, frame in checked}) == 169
    assert Counter(c[0] for c in checked) == {"row": 93, "local": 83}
    assert [
        total[k]
        for k in ("frames", "cuts", "row", "local", "both", "row runs", "local runs")
    ] == [238920, 130, 3996, 2259, 499, 57, 73]
    print("Film readings", dict(total))


def water():
    samples = {}
    for row, bins in zip(table("samples"), table("power"), strict=True):
        key = tuple(row[k] for k in ("take", "frame", "camera", "width"))
        assert key == tuple(bins[k] for k in ("take", "frame", "camera", "width"))
        assert key not in samples
        w, h = int(row["width"]), int(row["height"])
        assert (w, h) in ((1920, 1080), (3840, 2160))
        assert int(row["pitch"]) == round(w / 34)
        assert int(row["rows"]) == 112 * (w // 1920)
        assert 0 <= int(row["x"]) <= w - 4 * round(w / 34)
        assert 0 <= int(row["y"]) <= h - int(row["rows"])
        assert re.fullmatch("[a-f0-9]{64}", row["rgba"])
        power = [float(bins[str(i)]) for i in range(121)]
        assert min(power) >= 0
        for freq in (3, 15, 30):
            assert (
                abs(sqrt(sum(power[freq + 1 :])) - float(row[f"above{freq}"]))
                < 0.000001
            )
        samples[key] = row
    assert len(samples) == 88
    anchors = {k[1] for k in samples}
    assert len(anchors) == 11
    for camera in ("Moving", "Shore"):
        pairs = []
        for anchor in sorted(anchors, key=int):
            for w in ("1920", "3840"):
                a, b = (samples[k, anchor, camera, w] for k in TAKES)
                for field in ("x", "y", "rows", "pitch", "view", "second"):
                    assert a[field] == b[field]
                pairs.append((a, b))
        for metric in ("above30", "above15", "step30", "step60", "detail"):
            left, right = zip(
                *[(float(a[metric]), float(b[metric])) for a, b in pairs], strict=True
            )
            count = sum(x > y for x, y in zip(left, right, strict=True))
            print(camera, metric, count, round(fmean(left), 5), round(fmean(right), 5))
            if camera == "Moving" and metric == "above30":
                assert count == 20 and all(
                    a["view"] == "Crosswind" and int(a["second"]) == 56
                    for a, b in pairs
                    if float(a[metric]) <= float(b[metric])
                )
            if camera == "Moving" and metric == "above15":
                assert count == 22


if __name__ == "__main__":
    inlet()
    library()
    water()
