"""Verify the public tables for the matched Fjord Studio edition."""

import csv
import hashlib
import lzma
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEX = re.compile(r"^[0-9a-f]{64}$")


def rows(name):
    path = HERE / name
    opener = lzma.open if path.suffix == ".xz" else open
    with opener(path, "rt", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    sums = (HERE / "SHA256SUMS").read_text().splitlines()
    listed = set()
    for line in sums:
        value, name = line.split("  ", 1)
        assert HEX.fullmatch(value) and name not in listed
        listed.add(name)
        assert digest(HERE / name) == value, name
    actual = {
        p.relative_to(HERE).as_posix()
        for p in HERE.rglob("*")
        if p.is_file() and p.name != "SHA256SUMS"
    }
    assert actual == listed, (actual - listed, listed - actual)

    films = rows("films.csv")
    assert len(films) == 34
    assert sum(int(r["frames"]) for r in films) == 238920
    assert len({(r["programme"], r["film"]) for r in films}) == 34
    for r in films:
        assert HEX.fullmatch(r["sha256"])
        assert int(r["frames"]) > 0 and int(r["bytes"]) > 0

    edits = rows("edits.csv")
    assert len(edits) == 130
    assert len({(r["programme"], r["film"], r["shot"]) for r in edits}) == 130
    assert sum(bool(r["png_sha256"]) for r in edits) == 124
    assert all(HEX.fullmatch(r["scene_sha256"]) for r in edits)
    assert all(HEX.fullmatch(r["direction_sha256"]) for r in edits)

    openings = rows("openings.csv")
    assert len(openings) == 104
    assert len({r["opening"] for r in openings}) == 104
    assert len({r["features"] for r in openings}) == 8
    for r in openings:
        assert HEX.fullmatch(r["previous"])
        for key in ("revised", "player", "void"):
            assert r[key] == r["revised"] and HEX.fullmatch(r[key])

    routes = rows("routes.csv")
    assert len(routes) == 230
    assert Counter(r["source"] for r in routes) == {"studio": 104, "saved": 126}
    assert len({(r["source"], r["file"]) for r in routes}) == 230
    assert all(HEX.fullmatch(r["direction_sha256"]) for r in routes)

    gallery = rows("gallery.csv")
    assert len(gallery) == 83
    assert sum(r["jpeg"] != r["current"] for r in gallery) == 55
    assert sum(r["jpeg"] == r["current"] for r in gallery) == 28
    assert all(HEX.fullmatch(r[k]) for r in gallery for k in ("jpeg", "current"))

    marked = rows("marked.csv.xz")
    decoded = rows("decoded.csv.xz")
    guide = rows("guide.csv")
    retained = rows("retained.csv.xz")
    assert len(marked) == 1800
    assert len(decoded) == 1800
    assert len(guide) == 11
    assert len(retained) == 2190
    assert all(r["match"] == "nearer" for r in decoded)
    assert all(r[k] == "0" for r in guide for k in ("first_sampled_pixels", "first_uncut_pixels", "sampled_uncut_pixels"))
    assert all(HEX.fullmatch(r["sha256"]) for r in retained)

    quiet = rows("quiet/passages.csv")
    light = rows("quiet/light.csv")
    changes = rows("quiet/changes.csv")
    areas = rows("light/areas.csv")
    assert len(quiet) == 40 and [int(r["selected"]) for r in quiet].count(1) == 5
    assert len(light) == 4 and len(changes) == 160 and len(areas) == 16
    assert {r["film"] for r in light} == {
        "open-shore", "open-moving", "evening-shore", "evening-moving"
    }
    print("Verified", len(films), "films,", len(openings), "Studio openings,",
          len(routes), "routes and", len(gallery), "illustrations")


if __name__ == "__main__":
    main()
