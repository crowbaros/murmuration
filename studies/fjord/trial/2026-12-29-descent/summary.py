"""Rebuild the descent tables from the numerical archive, without a GPU."""

import argparse
import json
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

from inlet_report import process_usage, table
from report import cadence, distribution, rows
from windows import measured_panels, presented_frames

HERE = Path(__file__).resolve().parent
BEGIN, END = 166050, 166080
PASSES = [
    "uPeaks",
    "uShelf",
    "uFlock",
    "uPenumbra",
    "uMirrors",
    "uDeck",
    "uHaze",
    "uOverscan",
    "output",
]
PHASES = [
    "callback",
    "redraw_wait",
    "acquire",
    "poll",
    "scene",
    "plan",
    "encode",
    "blit",
    "submit",
    "present",
    "gpu",
]


def require(condition, label):
    if not condition:
        raise ValueError(f"Inconsistent readings for {label}")


def window(row):
    return BEGIN <= float(row["world_s"]) < END


def live(folder, label, pins, build, width, natural, lead, traced):
    meta = json.loads((folder / "meta.json").read_text())
    height = 1080 if width == 1920 else 2160
    modes = [
        {
            "current_mode": {"width": width, "height": height, "refresh": hz * 1000},
            "scale": 1,
        }
        for hz in (60, 120)
    ]
    flight = (
        f"--span --idle --stats --adaptive --flock 2048 --fps 60 "
        f"--moment {BEGIN - lead} --seed 9801 --stop-after {lead + 33}"
    ).split()
    if natural:
        flight.append("--natural")
    require(
        meta["pack"] == pins["Fjord.pack"]
        and meta["binary"] == pins[build]
        and meta["modes"] == modes
        and meta["flight"] == flight
        and meta["diagnostics"] == traced,
        label,
    )
    resources = process_usage(folder / "process.csv", lead, 30)
    # Keep a second on either side. The first interval in the slice starts
    # with the preceding presentation, even when a callback was discarded.
    panels, _, feedback = measured_panels(
        folder / "windows.csv", modes, lead - 1, 32, folder / "feedback.csv"
    )
    records, hitches, submissions = [], [], {}
    late = Counter()
    for panel, hz in zip(panels, (60, 120), strict=True):
        delivered = list(presented_frames(panel, feedback))
        require(
            float(delivered[0][0]["world_s"]) < BEGIN
            and float(delivered[-1][0]["world_s"]) >= END,
            label,
        )
        intervals = [
            (row, (end - start) / 1e6)
            for (_, start, *_), (row, end, *_) in pairwise(delivered)
            if window(row)
        ]
        stats = cadence([(r["frame"], ms) for r, ms in intervals], 60)
        detail = Counter(r["detail"] for r, _ in intervals)
        require(not detail.keys() - {"Full", "Medium", "Low"}, label)
        discarded = sum(map(window, panel)) - len(intervals)
        records.append(
            dict(
                run=label,
                hz=hz,
                intervals=len(intervals),
                late=stats["over_125"],
                hitches=len(stats["hitches"]),
                within_pct=round(stats["within_125_pct"], 4),
                **{k + "_ms": v for k, v in stats["interval_ms"].items()},
                discarded=discarded,
                full=detail["Full"],
                medium=detail["Medium"],
                low=detail["Low"],
                max_target_ms=max(meta["target_ms"]),
                **resources,
            )
        )
        for r, ms in intervals:
            if ms > 1250 / 60:
                late[r["submission"]] += 1
            if ms > 2000 / 60:
                hitches.append(
                    {
                        "run": label,
                        "hz": hz,
                        "frame": r["frame"],
                        "submission": r["submission"],
                        "world_s": r["world_s"],
                        "interval_ms": round(ms, 6),
                        "detail": r["detail"],
                    }
                )
        for r in filter(window, panel):
            submissions.setdefault(r["submission"], []).append(r)
    phases = []
    if traced:
        phases = profile(folder, label, submissions, late, hitches)
        require(
            sum(r["late"] for r in records) == sum(r["late"] for r in phases), label
        )
    return records, hitches, phases


def indexed(path, key):
    data = {}
    for row in rows(path):
        k = row[key]
        require(k not in data, path.name)
        data[k] = row
    return data


def medians(group, fields):
    return {
        field: distribution([float(r[field]) for r in group])["median"]
        for field in fields
    }


def profile(folder, label, submissions, late, hitches):
    # A submission may serve both panels. The asynchronous queries can
    # finish out of order. Never zip diagnostics with the presentation log.
    trace = indexed(folder / "trace.csv", "submission")
    columns = [p + "_ms" for p in PHASES]
    probe = label.startswith("probes/")
    if probe:
        passes = indexed(folder / "passes.csv", "submission")
        steering = indexed(folder / "steering.csv", "world_s")
        columns.extend(["steering_ms", *PASSES])
    require({k for k, v in trace.items() if window(v)} == submissions.keys(), label)
    for key, pictures in submissions.items():
        row = trace[key]
        require(
            int(row["views"]) == len(pictures)
            and all(
                p["detail"] == row["detail"]
                and float(p["world_s"]) == float(row["world_s"])
                for p in pictures
            ),
            label,
        )
        if probe:
            require(passes[key]["gpu_ms"] == row["gpu_ms"], label)
            row.update(passes[key])
            row["steering_ms"] = steering[f"{float(row['world_s']):.9f}"]["steering_ms"]
    for hitch in hitches:
        row = trace[hitch["submission"]]
        for field in ("views", "poll_ms", "scene_ms", "submit_ms", "gpu_ms"):
            hitch[field] = row[field]
        if probe:
            hitch["uShelf"] = row["uShelf"]
    data = []
    for a, b in pairwise([150, 155, 160, 165, 167, 172, 175, 180]):
        group = [
            r for r in trace.values() if 165900 + a <= float(r["world_s"]) < 165900 + b
        ]
        one = [r for r in group if r["views"] == "1"]
        single_gpu = distribution([float(r["gpu_ms"]) for r in one])
        # A shared submission can end two late intervals. The reference
        # here is half the 60 fps budget, independent of the number of views.
        costs = medians(group, columns)
        if probe:
            costs["late_shelf_over_half"] = sum(
                late[r["submission"]] for r in group if float(r["uShelf"]) > 500 / 60
            )
        data.append(
            dict(
                run=label,
                start_s=a,
                end_s=b,
                submissions=len(group),
                late=sum(late[r["submission"]] for r in group),
                peak_poll_ms=max(float(r["poll_ms"]) for r in group),
                single_view=len(one),
                single_gpu_ms=single_gpu["median"] if single_gpu else None,
                low=sum(r["detail"] == "Low" for r in group),
                **costs,
            )
        )
    return data


def bench(folder, pins):
    meta = json.loads((folder / "meta.json").read_text())
    require(meta["pack"] == pins["Fjord.pack"], "bench pack")
    visits = meta["visits"]
    for width, height in [(1920, 1080), (3840, 2160)]:
        for t in (166060, 166068, 166074):
            for tier in ("full", "low") if t == 166060 else ("full",):
                signature = None
                builds = (
                    ("retakes-probe", "shelf-probe", "main-probe")
                    if tier == "full"
                    else ("main-low4", "main")
                )
                for build in builds:
                    pooled = []
                    samples = 1 if build == "main" else 4
                    for take in (1, 2):
                        key = f"{width}-{t}-{tier}-{take}-{build}"
                        info = visits.pop(key)
                        args = (
                            f"--size {2 * width}x{height} --panels "
                            f"{width}x{height}+0+0,{width}x{height}+{width}+0 "
                            f"--moment {t} --seed 9801 --weather changing --natural --flock 2048 "
                            f"--fps 60 --uncapped --detail {tier} --frames 60 --warmup 30"
                        ).split()
                        require(
                            info
                            == {
                                "binary": pins[build],
                                "flight": args,
                                "samples": samples,
                            },
                            key,
                        )
                        frames = list(rows(folder / (key + ".csv")))
                        require(
                            len(frames) == 60
                            and all(
                                int(r["frame"]) == i
                                and r["detail"].lower() == tier
                                and math.isclose(
                                    float(r["world_s"]),
                                    t + i / 60,
                                    abs_tol=1e-6,
                                    rel_tol=0,
                                )
                                for i, r in enumerate(frames)
                            ),
                            key,
                        )
                        plan = [
                            tuple(
                                r[k] for k in ("paths", "draws", "buffer_w", "buffer_h")
                            )
                            for r in frames
                        ]
                        if signature is None:
                            signature = plan
                        require(signature == plan, key)
                        pooled.extend(frames)
                    gpu = distribution([float(r["gpu_ms"]) for r in pooled])
                    yield dict(
                        width=width,
                        world_s=t,
                        detail=tier,
                        build=build,
                        samples=samples,
                        frames=len(pooled),
                        gpu_ms=gpu["median"],
                        gpu_p95_ms=gpu["p95"],
                        **medians(pooled, ["work_ms", "plan_ms", "submit_ms"]),
                        **(medians(pooled, PASSES) if tier == "full" else {}),
                    )
    require(not visits, "unexpected benchmark")


def report(root, output):
    pins = json.loads((HERE / "builds.json").read_text())
    editions = ("old-shelf", "main")
    runs = []
    for mode, width, natural, order in [
        ("hd", 1920, False, editions),
        ("hd", 1920, True, editions[::-1]),
        ("uhd", 3840, True, editions),
        ("uhd", 3840, False, editions[::-1]),
    ]:
        for binary in order:
            runs.append(
                (
                    f"stock/{mode}-{'off' if natural else 'on'}-{binary}",
                    binary,
                    width,
                    natural,
                    10,
                    False,
                )
            )
    for binary in ("shelf-probe", "main-probe"):
        runs.append((f"probes/{binary}", binary, 1920, True, 10, True))
    for policy in ("on", "off"):
        runs.append((f"long/{policy}", "main", 1920, policy == "off", 210, True))
    tables = {"panels": [], "hitches": [], "phases": []}
    for label, build, width, natural, lead, traced in runs:
        results = live(root / label, label, pins, build, width, natural, lead, traced)
        for target, data in zip(tables.values(), results, strict=True):
            target.extend(data)
    tables["bench"] = list(bench(root / "bench", pins))
    output.mkdir()
    for name, data in tables.items():
        table(output / (name + ".csv"), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("readings", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report(args.readings, args.output)
