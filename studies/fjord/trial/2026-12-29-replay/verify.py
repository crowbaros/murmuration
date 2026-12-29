"""Recompute the replay counts and lighting summaries from the saved tables."""

import csv
import hashlib
import lzma
import math
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
VIEWS = ("open-shore", "open-moving", "evening-shore", "evening-moving")
CAMERAS = ("Shore", "Moving")


def read(name):
    path = HERE / name
    opener = lzma.open if path.suffix == ".xz" else open
    with opener(path, "rt", newline="") as table:
        rows = list(csv.DictReader(table))
    for row in rows:
        for k, v in row.items():
            if k.endswith("sha256"):
                assert re.fullmatch("[a-f0-9]{64}", v)
    return rows


def group(rows, *keys):
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    return dict(groups)


def light():
    films = {r["film"]: r for r in read("films.csv")}
    assert set(films) == set(VIEWS) | {"last-shore", "last-moving"}
    scores = read("quiet/passages.csv")
    assert [int(r["start_s"]) for r in scores] == list(range(0, 1200, 30))
    blocks = group(read("quiet/changes.csv"), "film")
    for view in VIEWS:
        assert films[view]["frames"] == "36000"
        for r, b in zip(scores, blocks[view,], strict=True):
            assert 30 * int(r["start_s"]) == int(b["start_frame"])
            assert r[view] == b["mean_step"]
    for r in scores:
        # Both the individual and joint means were rounded to six places.
        assert abs(mean(float(r[v]) for v in VIEWS) - float(r["joint"])) <= 1.01e-6
    chosen = [r for r in scores if r["selected"] == "1"]
    assert chosen == [
        min(scores[i : i + 8], key=lambda r: float(r["joint"])) for i in range(0, 40, 8)
    ]
    print("Quiet starts in seconds", *(r["start_s"] for r in chosen))
    bright = read("quiet/light.csv")
    changes = read("light/changes.csv")
    for v, b, c in zip(VIEWS, bright, changes, strict=True):
        assert v == b["film"] == c["film"] and c["pictures"] == films[v]["frames"]
        assert b["sha256"] == c["sha256"] == films[v]["file_sha256"]
        print(
            v,
            "bright frames",
            b["bright_frames"],
            "peak step",
            c["mean_step"],
            "repeated cells",
            c["repeated_cells"],
        )


def last():
    marked = group(read("last.csv.xz"), "camera")
    decoded = group(read("decoded.csv.xz"), "camera")
    for c in CAMERAS:
        raw, encoded = marked[c,], decoded[c,]
        for n, r, e in zip(range(24310, 25210), raw, encoded, strict=True):
            assert n == int(r["frame"]) == int(e["reference_frame"])
            assert n == int(r["index"]) + 24310
            assert (r["first_sha256"] == r["uncut_sha256"]) == (
                int(r["first_pixels"]) == 0
            )
            assert (
                r["host_marked_sha256"]
                == r["void_marked_sha256"]
                == r["void_sampled_sha256"]
                == r["uncut_sha256"]
            )
            assert all(
                r[k] == "0" for k in ("uncut_pixels", "uncut_peak", "uncut_alpha")
            )
            mse = float(e["mse"])
            assert mse < min(float(e["mse_earlier"]), float(e["mse_later"]))
            assert e["match"] == "nearer"
            assert math.isclose(float(e["psnr_db"]), 10 * math.log10(255**2 / mse))
        counts = [int(r["first_pixels"]) for r in raw]
        psnr = [float(e["psnr_db"]) for e in encoded]
        print(
            c,
            "changed frames, pixels, most in a frame",
            sum(n > 0 for n in counts),
            sum(counts),
            max(counts),
            "peak RGB",
            max(int(r["first_peak"]) for r in raw),
            "alpha",
            sum(int(r["first_alpha"]) for r in raw),
        )
        print(
            c,
            "decoded PSNR minimum and median",
            round(min(psnr), 2),
            round(median(psnr), 2),
        )
    for r in read("guide.csv"):
        assert r["sampled_sha256"] == r["uncut_sha256"]
        if r["name"] == "last":
            assert (
                r["uncut_sha256"]
                == marked[r["camera"],][int(r["frame"]) - 24310]["uncut_sha256"]
            )


def ordinary():
    draws = group(read("held.csv"), "series", "player", "camera", "samples")
    assert len(draws) == 7
    for key, rows in draws.items():
        length = changed = 0
        for r in rows:
            assert int(r["first_draw"]) == length and int(r["draws"]) > 0
            length += int(r["draws"])
            differs = r["rgba_sha256"] != rows[0]["rgba_sha256"]
            assert (int(r["changed_pixels"]) > 0) == differs
            if differs:
                changed += int(r["draws"])
                assert (r["changed_pixels"], r["peak_rgb"], r["changed_alpha"]) == (
                    "6",
                    "1",
                    "0",
                )
        assert length == 4096
        print(*key, "draws different from first", changed, "of", length)
    samples = group(read("ordinary.csv"), "camera")
    for c in CAMERAS:
        rows = samples[c,]
        assert [int(r["frame"]) for r in rows] == sorted(
            [*range(0, 36000, 450), 31809, 35999]
        )
        for r in rows:
            same = r["sampled_sha256"] == r["uncut_sha256"]
            assert int(r["equal"]) == same
            if r["changed_pixels"]:
                assert same == (r["changed_pixels"] == "0")
            else:
                assert not r["peak_rgb"] and not r["changed_alpha"]
        changed = [r["frame"] for r in rows if r["equal"] == "0"]
        retained = [r for r in rows if r["changed_pixels"]]
        print(
            c,
            "different hashes",
            len(changed),
            "first at",
            changed[0],
            "retained",
            len(retained),
            "peak RGB there",
            max(int(r["peak_rgb"]) for r in retained),
        )
    shore = {r["frame"]: r for r in samples["Shore",]}
    for r in read("after.csv"):
        ref = shore[r["frame"]]
        assert r["after_hold_sha256"] == r["uncut_sha256"] == ref["uncut_sha256"]
        assert r["changed_pixels"] == ref["changed_pixels"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run Python with assertions enabled")
    files = {p.relative_to(HERE).as_posix() for p in HERE.rglob("*.csv*")}
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        files.remove(name)
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
    assert not files
    light()
    last()
    ordinary()
