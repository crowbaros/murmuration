"""Review repeat screen visits in order, without starting the player."""

import argparse
import csv
from collections import Counter
from itertools import pairwise
from pathlib import Path

from builds import sha
from inlet import VIEWS
from report import cadence
from screen_compare import (
    PRESSURE,
    Mismatch,
    gap_option,
    gap_table,
    measure,
    read_visit,
)
from screen_visit import LENGTHS, OPENING


def at_target(row):
    # There is one fewer interval than presented pictures. The percentage
    # in the table is rounded and can land on 99 from either side.
    return 100 * row["over_125"] <= row["presented"] - 1


def table(headings, rows):
    data = [headings, *rows]
    widths = [max(len(str(cell)) for cell in col) for col in zip(*data, strict=True)]
    for row in data:
        yield "  ".join(
            f"{cell!s:>{width}}" for cell, width in zip(row, widths, strict=True)
        )


def measurements(results, *fields):
    rows = []
    for number, result in enumerate(results, 1):
        cells = [
            f"{result[key]:.{digits}f}" if key in result else "unavailable"
            for _, key, digits in fields
        ]
        rows.append([number, *cells])
    return table(["Visit", *(f[0] for f in fields)], rows)


def screen_lines(index, rows):
    s = rows[0]
    yield (
        f"\nScreen {index} · {s['width']} × {s['height']} · {s['hz']:g} Hz · "
        f"scale {s['scale']:g} · allowance {s['allowance_ms']:.2f} ms"
    )
    pacing = []
    for number, row in enumerate(rows, 1):
        mark = "yes" if at_target(row) else "no"
        pacing.append(
            [
                number,
                row["duration_s"],
                f"{row['fps']:.3f}",
                f"{row['median_ms']:.2f}",
                f"{row['p95_ms']:.2f}",
                f"{row['p99_ms']:.2f}",
                f"{row['maximum_ms']:.2f}",
                f"{row['within_125_pct']:.4f}",
                f"{row['over_125']}/{row['presented'] - 1}",
                "check" if row["duration_s"] == LENGTHS["check"][1] else mark,
            ]
        )
    yield from table(
        [
            "Visit",
            "Sec",
            "fps",
            "Median",
            "p95",
            "p99",
            "Max",
            "Within%",
            "Outside/all",
            "≥99%",
        ],
        pacing,
    )
    yield from measurements(
        rows,
        ("Hitches", "hitches", 0),
        ("Discards", "discarded", 0),
        ("Medium", "medium", 0),
        ("Low", "low", 0),
        ("Max target", "target_max_ms", 2),
    )
    yield from measurements(
        rows,
        ("Beyond 1.25×", "over_125_ms", 2),
        ("Beyond 2×", "excess_ms", 2),
        ("World s/s", "world_s_per_s", 5),
        ("Uneven", "uneven_steps", 0),
        ("p99 error", "error_p99_ms", 3),
    )


# Match the six half-minute windows in the fixed-camera trial. Keep the
# same reference times when a camera misses a turn or spectacles are off.
MOMENTS = (
    ("Passage", "passage"),
    ("Feather", "feather"),
    ("Stillness", "stillness"),
    ("Great Crow", "great"),
    ("Last Bird", "departure"),
    ("Inversion", "inversion"),
)


def clock(second):
    return f"{second // 60:02}:{second % 60:02}"


def section_rows(track, panel, mode):
    seconds = panel["duration_s"]
    if mode == "minutes":
        minutes = [clock(t) for t in range(0, seconds, 60)]
        groups = {start: [] for start in minutes}
    else:
        windows = {}
        for title, key in MOMENTS:
            centre = round(VIEWS[key])
            if centre - 15 < seconds:
                windows[f"{clock(centre)} {title}"] = centre
        groups = {name: [] for name in (*windows, "Between")}

    for (start, _), (end, world) in pairwise(track):
        # Use the later visible picture, just as the hitch list does.
        stamp = world - OPENING
        if mode == "minutes":
            bounded = max(0, min(int(stamp), seconds - 1))
            group = minutes[bounded // 60]
        else:
            group = "Between"
            for name, at in windows.items():
                if at - 15 <= stamp < at + 15:
                    group = name
                    break
        groups[group].append((stamp, (end - start) / 1e6))

    for title, samples in groups.items():
        if not samples:
            yield [title, "—/0", "—", "—", "—", "—"]
            continue
        stats = cadence(samples, min(panel["hz"], panel["cap"]))
        stamp, longest = max(samples, key=lambda item: item[1])
        yield [
            title,
            f"{stats['over_125']}/{stats['intervals']}",
            f"{stats['within_125_pct']:.4f}",
            len(stats["hitches"]),
            f"{longest:.2f}",
            f"{stamp:.3f}",
        ]


def report(
    player, pack, visits, *, hitches=False, gap_ms=None, sections=None, between=None
):
    pair = sha(player), sha(pack)
    seen = set()
    lengths = Counter()
    screens, gaps, costs, batteries, late = [], [], [], [], []
    detail = []
    if not visits:
        raise Mismatch("Choose one or more screen visits.")
    for number, path in enumerate(visits, 1):
        folder, meta, settings = read_visit(path, pair)
        labels = meta["declared"]
        setup = labels["display"], labels["gpu"], meta["modes"], settings
        if number == 1:
            original = setup
        elif setup != original:
            raise Mismatch(
                "Match the display, GPU class, screen modes and flight settings."
            )
        identity = sha(folder / "windows.csv"), sha(folder / "feedback.csv")
        if identity in seen:
            raise Mismatch("Choose separate visits. A recording was supplied twice.")
        seen.add(identity)
        lengths[labels["length"]] += 1
        log, tracks = [], []
        panels, gap, cost, battery = measure(
            folder,
            meta,
            hitches=log,
            gap_ms=gap_ms,
            timelines=tracks if sections else None,
            between=between,
        )
        if sections:
            for screen, (track, panel) in enumerate(
                zip(tracks, panels, strict=True), 1
            ):
                for row in section_rows(track, panel, sections):
                    detail.append([number, screen, *row])
        screens.append(panels)
        gaps.extend(gap)
        costs.append(cost)
        batteries.append(battery)
        if hitches:
            for hit in log:
                late.append(
                    [
                        number,
                        hit["panel"] + 1,
                        hit["frame"],
                        f"{float(hit['world_s']) - OPENING:.3f}",
                        f"{hit['interval_ms']:.3f}",
                        f"{hit['step_ms']:.3f}",
                        "—" if hit["next_ms"] is None else f"{hit['next_ms']:.3f}",
                    ]
                )

    display, gpu, _, settings = original
    first = screens[0][0]
    lines = [
        f"{settings['Profile']} · {display} · {gpu} GPU · {settings['Power']} power",
        (
            f"{first['steering']} birds · {first['cap']} fps cap · "
            f"{settings['Camera']} camera · spectacles {settings['Spectacles']}"
        ),
        (
            f"Setup checks {lengths['check']} · Five minutes {lengths['five']} (plan 3) · "
            f"Twenty minutes {lengths['twenty']} (plan 1)"
        ),
    ]
    check_seconds = LENGTHS["check"][1]
    sustained = [s for s in screens if s[0]["duration_s"] != check_seconds]
    if sustained:
        count = sum(all(map(at_target, s)) for s in sustained)
        lines.append(
            f"Every screen reached 99% in {count} of {len(sustained)} sustained "
            + ("visits." if len(sustained) > 1 else "visit.")
        )
    lines.append("Visit numbers follow input order. Setup checks are unscored.")

    for i, rows in enumerate(zip(*screens, strict=True), 1):
        lines.extend(screen_lines(i, rows))
    if sections:
        lines.append("\nSections · time from the measured opening on the world clock")
        if sections == "minutes":
            lines.append("Minute starts. The first and last include any overrun.")
        else:
            lines.append(
                "Reference times ±15 s, even if a turn is absent. Between covers the rest."
            )
        lines.append(
            "End (s) gives the end of the longest wait. Ties use the earliest."
        )
        lines.extend(
            table(
                [
                    "Visit",
                    "Screen",
                    "Section",
                    "Outside/all",
                    "Within%",
                    "Hitches",
                    "Max (ms)",
                    "End (s)",
                ],
                detail,
            )
        )
    if gaps:
        scope = "across screens"
        leads = []
        if between is not None:
            a, b = between
            scope = f"between screens {a} and {b}"
            leads = [
                (f"{a} ahead %", "first_ahead_pct", 3),
                (f"{b} ahead %", "second_ahead_pct", 3),
                ("Common s", "duration_s", 3),
            ]
        lines.append(f"\nWorld gap {scope} (ms, weighted by time on display)")
        lines.extend(
            measurements(
                gaps,
                ("Same time %", "same_pct", 3),
                *leads,
                ("Mean", "mean_ms", 3),
                ("p99", "p99_ms", 3),
                ("Max", "maximum_ms", 3),
            )
        )
        if gap_ms is not None:
            title, note, rows = gap_table(gaps)
            lines.extend(["\n" + title, note])
            lines.extend(
                table(
                    [
                        "Visit",
                        "Apart %",
                        "Holds",
                        ">16 ms",
                        "Longest hold (ms)",
                        "Starts at (s)",
                        "Unchanged (ms)",
                    ],
                    [[i, *row] for i, row in enumerate(rows, 1)],
                )
            )
    lines.append("\nPlayer")
    lines.extend(
        measurements(
            costs,
            ("Mean CPU cores", "average_cores", 4),
            ("Peak RSS (MiB)", "peak_mib", 2),
        )
    )
    if any("cpu_some_pct" in r for r in costs):
        lines.append("\nSystem pressure · at least one task waiting")
        lines.extend(measurements(costs, *PRESSURE))
    methods = {b["methods"] for b in batteries if b}
    if len(methods) > 1:
        lines.append("Battery estimates omitted because sensor methods differ.")
    elif methods:
        lines.append(f"\nSystem battery · {methods.pop()}")
        lines.extend(
            measurements(
                batteries,
                ("Desktop W", "baseline_w", 4),
                ("Flight W", "flight_w", 4),
                ("Extra W", "extra_w", 4),
                ("Flight Wh", "flight_wh", 5),
                ("Extra Wh", "extra_wh", 5),
            )
        )
    else:
        lines.append("System battery readings unavailable.")
    if hitches:
        lines.append(
            "\nHitches · end time from the measured opening on the world clock"
        )
        lines.append(
            "Step and Next give the world time advanced at that picture and the next."
        )
        lines.extend(
            table(
                [
                    "Visit",
                    "Screen",
                    "Frame",
                    "End (s)",
                    "Gap (ms)",
                    "Step (ms)",
                    "Next (ms)",
                ],
                late,
            )
            if late
            else ["None"]
        )
    lines.extend(
        [
            "\nIntervals, targets and step errors in ms. Allowance is 1.25× the frame budget.",
            "Beyond sums the time past each threshold. Hitches exceed 2×.",
            "Uneven steps advance less than 0.5 or more than 1.5 frames.",
            "Inspect the picture, detail changes and hitches even when pacing reaches 99%.",
        ]
    )
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("visits", metavar="VISIT", type=Path, nargs="+")
    parser.add_argument(
        "--hitches", action="store_true", help="list each gap over two budgets"
    )
    parser.add_argument(
        "--sections",
        choices=("minutes", "moments"),
        help="group intervals by flight minute or around the six reference turns",
    )
    gap_option(parser)
    args = parser.parse_args()
    try:
        print(
            report(
                args.player,
                args.pack,
                args.visits,
                hitches=args.hitches,
                gap_ms=args.gap_ms,
                sections=args.sections,
                between=args.between,
            )
        )
    except Mismatch as problem:
        raise SystemExit(str(problem)) from None
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        IndexError,
        ArithmeticError,
        csv.Error,
    ):
        raise SystemExit(
            "Check the visit folders for incomplete or inconsistent readings."
        ) from None
