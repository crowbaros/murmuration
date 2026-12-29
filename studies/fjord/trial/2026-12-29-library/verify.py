"""Reconstruct the film lookups and compare the recorded clocks, cuts and light."""

import csv
import hashlib
import lzma
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
VIEWS = ("open-shore", "open-moving", "evening-shore", "evening-moving")
CAMERAS = ("Shore", "Moving")
FPS = 30


def read(name):
    path = HERE / name
    opener = lzma.open if path.suffix == ".xz" else open
    with opener(path, "rt", newline="") as table:
        rows = list(csv.DictReader(table))
    for row in rows:
        for key, value in row.items():
            if key.endswith("sha256") and (key != "png_sha256" or value):
                assert re.fullmatch("[a-f0-9]{64}", value)
    return rows


def group(rows, *keys):
    result = defaultdict(list)
    for row in rows:
        result[tuple(row[k] for k in keys)].append(row)
    return dict(result)


def clock(mark):
    m, s, f = map(int, mark.split(":"))
    assert m >= 0 and 0 <= s < 60 and 0 <= f < FPS
    return (m * 60 + s) * FPS + f


def check_edits():
    films = read("films.csv")
    by_name = {(r["programme"], r["film"]): r for r in films}
    assert len(films) == len(by_name) == 34
    assert sum(int(r["frames"]) for r in films) == 238920
    assert sum(int(r["bytes"]) for r in films) == 10774005901
    programmes = group(films, "programme")
    assert len(programmes) == 13
    for entries in programmes.values():
        assert [int(r["track"]) for r in entries] == list(range(1, len(entries) + 1))

    edits = read("edits.csv")
    cuts = group(edits, "programme", "film")
    assert len(edits) == 130 and set(cuts) == set(by_name)
    assert [r["film"] for r in edits[:4]] == list(VIEWS)
    assert list(cuts)[4:] == [k for k in by_name if k[0] != "evening"]
    pictures = {}
    for key, rows in cuts.items():
        offset = 0
        for r in rows:
            assert int(r["start"]) == offset and int(r["frames"]) > 0
            assert bool(r["png_sha256"]) == (key[0] not in ("evening", "last"))
            end = offset + int(r["frames"])
            if key[0] == "evening":
                assert not r["picture"] and end == 36000 and not offset
            else:
                assert offset <= int(r["picture"]) < end
                pictures[f"{key[0]}/{r['shot']}"] = r
            offset = end
        assert offset == int(by_name[key]["frames"])
    assert len(pictures) == 126

    routes = read("routes.csv")
    assert Counter(r["source"] for r in routes) == {"studio": 104, "saved": 126}
    assert len(group(routes, "source", "file")) == len(routes)
    for r in routes:
        mark = clock(r["mark"])
        if r["source"] == "saved":
            cut = pictures[r["file"]]
            assert r["direction_sha256"] == cut["direction_sha256"]
            assert mark == int(cut["launch"]) + int(cut["picture"]) - int(cut["start"])
        # Uncut views have priority. Each matching cut ends just before the next frame.
        for edit in edits:
            if edit["direction_sha256"] != r["direction_sha256"]:
                continue
            position = mark - int(edit["launch"])
            if 0 <= position < int(edit["frames"]):
                assert (r["programme"], r["film"]) == (edit["programme"], edit["film"])
                assert int(r["frame"]) == int(edit["start"]) + position
                break
        else:
            raise AssertionError(r["file"])
    for source in ("studio", "saved"):
        hits = [
            r for r in routes if r["source"] == source and r["programme"] == "evening"
        ]
        print(source, "uncut matches", len(hits))
        assert len(hits) == (26 if source == "studio" else 19)
    direct = group(read("first.csv"), "view")
    assert set(direct) == {(v,) for v in VIEWS}
    for v in VIEWS:
        entries = direct[v,]
        assert [int(r["frame"]) for r in entries] == [
            0,
            1,
            8,
            9,
            29,
            30,
            5850,
            24490,
            24491,
            35999,
        ]
        for r in entries:
            assert r["first_sha256"] == r["direct_sha256"]
    return {v: by_name["evening", v]["sha256"] for v in VIEWS}


def replay():
    keep = group(read("retained.csv.xz"), "film")
    assert set(keep) == {(v,) for v in VIEWS}
    raw = group(read("marked.csv.xz"), "camera")
    encoded = group(read("decoded.csv.xz"), "camera")
    guides = group(read("guide.csv"), "camera")
    assert set(raw) == set(encoded) == set(guides) == {(c,) for c in CAMERAS}
    for camera in CAMERAS:
        for name, length in (("open", 99), ("evening", 996)):
            view = f"{name}-{camera.lower()}"
            held = keep[view,]
            hashes = {int(r["frame"]): r["sha256"] for r in held}
            assert len(hashes) == len(held) == length
            assert list(hashes) == sorted(hashes)
            assert {0, 31809, 35999, *range(0, 36000, 450)} <= set(hashes)
        # The following checks use the retained scheduled frames.
        scores = []
        for n, r, e in zip(
            range(24310, 25210), raw[camera,], encoded[camera,], strict=True
        ):
            assert n == int(r["index"]) + 24310 == int(r["frame"])
            assert n == int(e["reference_frame"])
            assert {v for k, v in r.items() if k.endswith("sha256")} == {hashes[n]}
            assert all(
                v == "0"
                for k, v in r.items()
                if k.endswith(("_pixels", "_peak", "_alpha"))
            )
            mse = float(e["mse"])
            assert 0 < mse < min(float(e["mse_earlier"]), float(e["mse_later"]))
            assert e["match"] == "nearer"
            psnr = float(e["psnr_db"])
            assert math.isclose(psnr, 10 * math.log10(255**2 / mse))
            scores.append(psnr)
        assert len({r["clip_y_sha256"] for r in encoded[camera,]}) == 900
        print(
            camera,
            "decoded PSNR minimum and median",
            round(min(scores), 2),
            round(median(scores), 2),
        )
        stops = [1709, 7304, 13707, 20472, 34634]
        if camera == "Moving":
            stops.insert(-1, 24490)
        for n, row in zip(stops, guides[camera,], strict=True):
            assert int(row["frame"]) == n
            assert (
                row["first_sha256"]
                == row["sampled_sha256"]
                == row["uncut_sha256"]
                == hashes[n]
            )


def light(digests):
    periods = read("quiet/passages.csv")
    assert [int(r["start_s"]) for r in periods] == list(range(0, 1200, 30))
    blocks = group(read("quiet/changes.csv"), "film")
    for view in VIEWS:
        for r, b in zip(periods, blocks[view,], strict=True):
            assert int(r["start_s"]) * FPS == int(b["start_frame"])
            assert r[view] == b["mean_step"]
            assert 0 <= float(b["mean_step"]) <= float(b["peak_step"]) <= 255
    for r in periods:
        # The four individual scores and the joint score were rounded separately.
        assert abs(mean(float(r[v]) for v in VIEWS) - float(r["joint"])) <= 1.01e-6
    quiet = [r for r in periods if int(r["selected"])]
    assert quiet == [
        min(periods[i : i + 8], key=lambda r: float(r["joint"]))
        for i in range(0, 40, 8)
    ]
    assert [int(r["start_s"]) for r in quiet] == [180, 360, 540, 780, 960]
    assert max(periods, key=lambda r: float(r["joint"]))["start_s"] == "30"
    print("Quiet starts", *(r["start_s"] for r in quiet))
    for view, b, c in zip(
        VIEWS, read("quiet/light.csv"), read("light/changes.csv"), strict=True
    ):
        assert b["film"] == c["film"] == view
        assert b["sha256"] == c["sha256"] == digests[view]
        assert int(c["pictures"]) == 36000
        assert 0 <= int(b["first_frame"]) < 36000
        assert 0 < int(b["bright_frames"]) <= 36000 - int(b["first_frame"])
        print(
            view,
            "longest bright run",
            b["bright_frames"],
            "peak step",
            c["mean_step"],
            "repeated cells",
            c["repeated_cells"],
        )
    areas = read("light/areas.csv")
    assert len(areas) == 16
    assert {(r["film"], int(r["radius"])) for r in areas} == {
        (v, d) for v in VIEWS for d in (1, 3, 6, 12)
    }
    assert all(int(r["centres"]) == 36000 - 2 * int(r["radius"]) for r in areas)


def changes():
    films = {(r["programme"], r["film"]): r for r in read("films.csv")}
    edits = read("edits.csv")
    copies = read("copies.csv")
    blocks = group(read("luma.csv.xz"), "programme", "film")
    assert len(copies) == len(group(copies, "programme", "film")) == 26
    assert set(blocks) == {
        (r["programme"], r["film"])
        for r in copies
        if r["earlier_sha256"] != r["revised_sha256"]
    }
    assert len(blocks) == 9
    assert sum(int(r["identical_pngs"]) for r in copies) == 78
    differing = set()
    for r in copies:
        key = r["programme"], r["film"]
        assert r["frames"] == films[key]["frames"]
        assert r["revised_sha256"] == films[key]["sha256"]
        cuts = [e for e in edits if (e["programme"], e["film"]) == key]
        assert int(r["identical_pngs"]) == sum(bool(e["png_sha256"]) for e in cuts)
        if r["earlier_sha256"] == r["revised_sha256"]:
            assert key not in blocks
            continue
        periods = blocks[key]
        for n, b in zip(range(0, int(r["frames"]), FPS), periods, strict=True):
            assert int(b["first"]) == n and int(b["frames"]) == FPS
            changed = int(b["changed"])
            assert 0 <= changed <= FPS
            pixels, total, peak = (int(b[k]) for k in ("pixels", "sum_abs", "peak"))
            assert changed <= pixels <= changed * 1920 * 1080
            assert 0 <= peak <= 255 and pixels <= total <= pixels * peak
            assert (pixels == 0) == (peak == 0)
            if changed and key[0] != "evening":
                (cut,) = [
                    e
                    for e in cuts
                    if int(e["start"]) <= n < int(e["start"]) + int(e["frames"])
                ]
                differing.add(cut["shot"])
        total = sum(int(p["sum_abs"]) for p in periods)
        print(
            *key,
            "decoded frames changed",
            sum(int(p["changed"]) for p in periods),
            "mean error",
            round(total / (1920 * 1080 * int(r["frames"])), 6),
            "peak",
            max(int(p["peak"]) for p in periods),
        )
    tests = group(read("redraw.csv"), "view")
    assert {(s,) for s in differing} == set(tests)
    assert len(tests) == 6
    assert sum(int(r["frames"]) for records in tests.values() for r in records) == 3480
    for (name,), rows in tests.items():
        (cut,) = [e for e in edits if e["shot"] == name]
        for n, r in zip(range(0, int(cut["frames"]), FPS), rows, strict=True):
            assert (r["width"], r["height"], r["fps"]) == ("1920", "1080", "30")
            assert n == int(r["first_frame"]) and int(r["frames"]) == FPS
            assert r["reference_sha256"] == r["player_sha256"]
            assert all(
                r[k] == "0"
                for k in (
                    "changed_frames",
                    "changed_pixels",
                    "changed_alpha",
                    "peak_rgb",
                )
            )
            assert r["earlier_png_match"] == r["revised_png_match"] == "1"
        print(
            name,
            "raw frames changed",
            sum(int(r["changed_frames"]) for r in rows),
            "pixels",
            sum(int(r["changed_pixels"]) for r in rows),
            "peak RGB",
            max(int(r["peak_rgb"]) for r in rows),
        )


def inputs():
    cases = read("inputs.csv.xz")
    retained = read("retained.csv.xz")
    assert len(cases) == len(retained) == 2190
    for v in VIEWS:
        moments = [r for r in cases if r["film"] == v]
        other = [r for r in retained if r["film"] == v]
        for r, kept in zip(moments, other, strict=True):
            assert r["frame"] == kept["frame"]
            assert r["revised_sha256"] == kept["sha256"]
            equal = r["earlier_sha256"] == r["revised_sha256"]
            changed, peak, total = (
                int(r[k]) for k in ("changed_pixels", "peak_rgb", "abs_rgb")
            )
            assert (changed == 0) == (peak == 0) == (total == 0) == equal
            assert int(r["changed_alpha"]) == 0
            assert 0 <= changed <= 1920 * 1080 and 0 <= peak <= 255
            assert changed <= total <= 3 * changed * peak
        larger = [int(r["frame"]) for r in moments if int(r["peak_rgb"]) > 1]
        assert larger == ([4050, 4500, 4950] if v.endswith("moving") else [])
        changed = [
            int(r["changed_pixels"]) for r in moments if int(r["changed_pixels"])
        ]
        print(
            v,
            "original inputs differing",
            len(changed),
            "pixels",
            sum(changed),
            "peak RGB",
            max(int(r["peak_rgb"]) for r in moments),
        )


def main():
    if not __debug__:
        raise RuntimeError("Run the check without -O")
    files = {
        p.relative_to(HERE).as_posix() for p in HERE.rglob("*.csv*") if p.is_file()
    }
    sums = (HERE / "SHA256SUMS").read_text().splitlines()
    for line in sums:
        digest, name = line.split("  ", 1)
        files.remove(name)
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
    assert not files and len(sums) == 17
    digests = check_edits()
    replay()
    light(digests)
    changes()
    inputs()


if __name__ == "__main__":
    main()
