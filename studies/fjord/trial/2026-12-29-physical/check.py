"""Check the six saved visits offline without accessing a display."""

import csv
import json
import tarfile
from itertools import groupby, pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
VISITS = ("wide-span", "wide-mirror", "uhd-span", "uhd-mirror", "wide-rate", "uhd-resolution")


def runs(values):
    return [value for value, _ in groupby(values)]


def check(archive, visit, layout):
    def lines(name):
        return archive.extractfile(f"{visit}/{name}").read().decode().splitlines()

    def require(ok, message):
        if not ok:
            raise ValueError(f"{visit}: {message}")

    original = tuple(
        int(layout[k]) for k in ("width_px", "height_px", "refresh_mhz", "scale_percent")
    )
    changing = visit.endswith(("-rate", "-resolution"))
    expected = ["before", "trial", "restored", "after"] if changing else ["before", "after"]
    stages = [json.loads(line) for line in lines("events.jsonl")]
    require([s["stage"] for s in stages] == expected, "missing display observation")
    for s in stages:
        require(s["drm_connected"] == s["drm_enabled"] == 2, "connector count")
        require(s["fulcrum"] == s["wl_outputs"] == s["player_screens"] == 1, "output count")
        require(s["transform"] == "normal", "unexpected rotation")
        for axis in ("width", "height"):
            logical = s[axis] * 100 / s["scale_percent"]
            require(abs(logical - s["logical_" + axis]) <= 0.5, "logical size")
        mode = (s["width"], s["height"], s["refresh"], s["scale_percent"])
        require((mode != original) == (s["stage"] == "trial"), "mode or restore")
        if s["stage"] != "trial":
            for key in (
                "logical_width",
                "logical_height",
                "transform",
                "drm_connected",
                "drm_enabled",
                "player_screens",
            ):
                require(str(s[key]) == layout[key], "layout mismatch")
            require(str(s["fulcrum"]) == layout["fulcrum_displays"], "Fulcrum count")
            require(str(s["wl_outputs"]) == layout["wayland_outputs"], "Wayland count")

    log = lines("stats.txt")
    require([x for x in log if x.startswith("outputs=")] == ["outputs=1"], "output set")
    require("visit timer elapsed" in log, "visit ended early")
    ticks = [int(x.split("tick=")[1]) for x in log if x.startswith("panel=0 ")]
    require(len(ticks) > 2 and all(b > a for a, b in pairwise(ticks)), "steering ticks")

    # The first reported surface used the logical size at scale one.
    first = stages[0]
    opening = dict(
        first, width=first["logical_width"], height=first["logical_height"], scale_percent=100
    )
    modes = [opening, *stages]
    reports = runs(x for x in log if x.startswith("display="))
    require(
        reports
        == runs(
            f"display=0 pixels={s['width']}x{s['height']} "
            f"scale={s['scale_percent'] / 100:.5f} refresh_mhz={s['refresh']}"
            for s in modes
        ),
        "player modes",
    )
    frames = list(csv.DictReader(lines("windows.csv")))
    sizes = [(int(r["width"]), int(r["height"])) for r in frames]
    require(runs(sizes) == runs((s["width"], s["height"]) for s in modes), "buffer sizes")
    require(sizes[1] == original[:2], "second frame size")
    require(all(r["detail"] == "Full" for r in frames), "detail")
    require(log[-1].startswith(f"exit submissions={len(frames)} "), "submission count")
    films = [(1920, 1080)] if visit.endswith("-mirror") else runs(sizes)
    require(
        runs(x for x in log if x.startswith("viewport="))
        == [f"viewport=0 film={w}x{h} crop={w}x{h}+0+0" for w, h in films],
        "film or crop",
    )
    require(
        all(float(a["world_s"]) < float(b["world_s"]) for a, b in pairwise(frames)), "world clock"
    )

    # Every returned callback in these logs was presented. Count the missing tail separately.
    feedback = list(csv.DictReader(lines("feedback.csv")))
    for rows in frames, feedback:
        for i, row in enumerate(rows, 1):
            require(
                row["panel"] == "0" and row["frame"] == row["submission"] == str(i), "frame order"
            )
    require(0 <= len(frames) - len(feedback) <= 1, "missing callbacks")
    require(all(r["status"] == "presented" for r in feedback), "feedback status")
    periods = runs(int(r["refresh_ns"]) for r in feedback)
    require(periods == runs(10**12 // s["refresh"] for s in stages), "refresh periods")
    print(visit, len(frames), len(feedback), len(frames) - len(feedback))
    for a, b in pairwise(feedback):
        gap = int(b["relative_ns"]) - int(a["relative_ns"])
        require(gap > 0, "presentation clock")
        if b["refresh_ns"] != a["refresh_ns"]:
            if visit == "uhd-resolution":
                i = int(b["frame"]) - 1
                require(sizes[i - 1] == sizes[i] != sizes[i + 1], "buffer change after refresh")
            print(f"  frame {b['frame']}, interval {gap / 1e6:.3f} ms")


def main():
    with (HERE / "layouts.csv").open() as stream:
        layouts = {r["layout"]: r for r in csv.DictReader(stream)}
    print("visit submitted presented no-feedback")
    with tarfile.open(HERE / "readings.tar.xz", "r:xz") as archive:
        for visit in VISITS:
            check(archive, visit, layouts[visit.split("-")[0]])


if __name__ == "__main__":
    main()
