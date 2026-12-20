# Flight on a busy desktop · 20 December 2026 UTC

How could a flock that held 60 fps on three virtual 4K outputs struggle on one 1080p output? We repeated 23 [short live visits](../2026-12-20/README.md#from-the-filmed-launch) in a different order and measured pressure on the whole system. Every launch used the same flight, player, pack, camera, display modes and 60 fps cap as its first visit.

**A small screen did not guarantee smooth movement.** On one 1080p output the moving Headland flight went from 27.4 to 59.0 fps. On three 4K outputs the slowest panel went from 59.7 to 55.1 fps. A single run at either size would give a misleading impression of the limit.

## The same flight twice

The table gives the share of intervals within 20.833 ms on the panel with the lowest share in each visit. A flight meets the [initial target](../../../../PERFORMANCE.md#repeatable-run) if every panel reaches 99%. Pair means two adjacent 4K views. Shore means a fixed camera. The last three columns give system pressure during the repeat only. The first series did not measure pressure.

| Flight | First | Repeat | CPU | Memory | I/O |
| --- | ---: | ---: | ---: | ---: | ---: |
| Headland · 5120 × 1440 | 0.00% | 99.94% | 0.46% | 1.82% | 6.70% |
| Headland · 8K | 99.04% | 99.94% | 1.40% | 1.63% | 2.77% |
| Headland · 5K at 1.25× | 0.28% | 97.15% | 1.68% | 1.42% | 2.21% |
| Headland · 1080p | 22.85% | 99.82% | 1.27% | 1.22% | 1.72% |
| Headland · 7680 × 2160 | 94.29% | 94.57% | 2.16% | 0.82% | 1.50% |
| Headland · 3440 × 1440 | 56.94% | 99.88% | 0.36% | 0.77% | 2.23% |
| Headland · 2560 × 1440 | 65.93% | 86.42% | 7.81% | 0.03% | 0.90% |
| Headland · HD + portrait | 58.61% | 34.83% | 24.57% | 0.14% | 0.98% |
| Headland · Triple 4K | 99.22% | 88.38% | 15.32% | 0.05% | 0.40% |
| Headland · 4K + portrait | 90.50% | 82.31% | 1.56% | 0.64% | 1.02% |
| Headland · Stacked 4K | 99.22% | 53.65% | 7.04% | 0.27% | 0.60% |
| Headland · 4K · shore | 70.41% | 58.60% | 11.49% | 0.02% | 0.60% |
| Headland · Pair · shore | 9.15% | 20.85% | 15.42% | 0.07% | 0.72% |
| The split · Pair | 77.13% | 93.83% | 5.50% | 0.76% | 0.54% |
| The split · 4K | 79.76% | 99.26% | 2.13% | 1.11% | 1.14% |
| The Great Crow · 4K | 97.22% | 98.21% | 3.24% | 1.21% | 2.31% |
| The Great Crow · Pair | 89.40% | 96.17% | 4.73% | 0.63% | 0.69% |
| Headland · Pair | 0.77% | 19.76% | 17.68% | 0.11% | 0.67% |
| Headland · 4K | 98.32% | 0.00% | 28.25% | 0.24% | 0.76% |
| The split · 4K · shore | 93.15% | 90.08% | 14.86% | 0.69% | 1.49% |
| The split · Pair · shore | 84.76% | 97.02% | 4.45% | 0.38% | 1.58% |
| The Great Crow · Pair · shore | 99.56% | 99.61% | 1.93% | 0.62% | 0.62% |
| The Great Crow · 4K · shore | 87.60% | 96.27% | 7.80% | 0.04% | 1.36% |

Four visits met the target in the first series and six in the repeat. The 8K Headland flight and the fixed view of The Great Crow on a pair met it both times. The moving view of Headland at 4K went from 98.32% to zero. The repeat averaged 21.4 fps and had the highest CPU pressure of the series.

Five of seven visits below 2% CPU pressure met the target. One of five between 2% and 5% did. None of the eleven at 5% or more met it. Those groups include different scenes, flock sizes and layouts. The 4K and portrait pair missed at only 1.56% CPU pressure. Use these readings to put a run in context. They cannot predict a safe pressure threshold or attribute a hitch to the flock, compositor or other work.

## What was measured

[Headland](../../native/evidence/flight/2026-12-20-span/README.md) uses 8,192 steering birds. [The split and The Great Crow](../../native/evidence/flight/2026-12-19-return/README.md) use 2,048. The measured windows are 28, 28 and 72 seconds after their respective lead-ins of 13, four and zero seconds. All visits used the [same build and conditions](../2026-12-20/README.md#conditions-and-limits) on an active desktop with an RTX 4090 and virtual Sway outputs in SDR. The tests added no artificial load. Each visit ended before the next started. There were no image captures or power samples during these flights.

We took the change in each Linux [pressure stall](https://docs.kernel.org/accounting/psi.html) `some` counter in microseconds and divided it by elapsed monotonic time. The pressure interval spans the whole trial command, including compositor startup, warmup, measured flight and shutdown. The percentages describe time with work waiting for CPU, memory or I/O. They can overlap. A long wait in the lead-in can affect the pressure figure without affecting the timing table.

Across 34 panel measurements the compositor presented 62,669 pictures and discarded four. The longest interval was 471.11 ms on the mixed landscape and portrait desk. These results cannot establish timing on a physical display.

## Readings

- [Matched visits](paired.csv) in running order, with the minimum fps, lowest share within target, longest interval, total hitches across panels and mean process CPU in cores for each run
- [System pressure](pressure.csv), [per-panel intervals](live.csv), [motion](motion.csv), [hitches](hitches.csv), [time between views](separation.csv) and [process costs](resources.csv)
- [Repeat settings and readings](readings.tar.xz), [first series](../2026-12-20/README.md#build-and-readings) and [checksums](SHA256SUMS)

The visit names match the first series. Each statistic in the matched table is computed separately, so the slowest panel can differ from the panel with the longest pause. The [review clips are offline renders](../../native/evidence/flight/2026-12-20-span/README.md#at-the-join). All the intervals here come from live playback.

## Repeat

From the [trial directory](../README.md#prepare), set `RUN` to a new output directory. To rebuild the five playback tables from the archived readings, run the following commands.

```bash
set -euo pipefail
data=2026-12-20-load
(cd "$data" && sha256sum --strict -c SHA256SUMS)
mkdir -p "$RUN/again/visits"
tar -xf "$data/readings.tar.xz" -C "$RUN/again/visits"
python3 inlet_report.py "$RUN/again/live" "$RUN/again/visits/"*
for table in live hitches resources motion separation; do
  cmp "$data/$table.csv" "$RUN/again/live/$table.csv"
done
```

For a new series on Linux, use another empty `RUN` directory and set `PLAYER` and `PACK` to the native executable and pack. The example requires readable CPU, memory and I/O pressure counters. The pressure file records only elapsed time, counter differences, percentages and visit labels.

```bash
set -euo pipefail
python3 - "$PLAYER" "$PACK" "$RUN" <<'PY'
import csv
from pathlib import Path
import re
import subprocess
import sys
import time

player, pack, root = map(Path, sys.argv[1:])
visits = root / "visits"
visits.mkdir(parents=True)
schedule = """headland-ultrawide headland-8k headland-5k headland-hd
headland-doublewide headland-wide headland-qhd headland-desk headland-triple
headland-portrait headland-stacked headland-shore headland-pair-shore
split-pair split crow crow-pair headland-pair headland split-shore
split-pair-shore crow-pair-shore crow-shore""".split()

def counters():
    now = time.monotonic_ns()
    samples = {}
    for resource in ("cpu", "memory", "io"):
        data = (Path("/proc/pressure") / resource).read_text()
        samples[resource] = int(re.search(r"^some .*total=(\d+)$", data, re.M)[1])
    return now, samples

with (root / "pressure.csv").open("x", newline="") as f:
    for order, take in enumerate(schedule, 1):
        shot, *suffix = take.split("-")
        fixed = suffix and suffix[-1] == "shore"
        layout = suffix[0] if suffix and suffix[0] != "shore" else "uhd"
        name = "take-" + take
        cmd = [sys.executable, "-B", "inlet.py", player, pack, visits / name,
               "--take", shot, "--layout", layout, "--cap", "60"]
        if fixed:
            cmd.append("--locked")
        with (root / (name + ".log")).open("x") as log:
            start, first = counters()
            subprocess.run(cmd, stdout=log, stderr=log, check=True)
            end, last = counters()
        row = {"visit": name, "order": order, "elapsed_ns": end - start}
        for key in first:
            row[key + "_us"] = last[key] - first[key]
        for key in first:
            row[key + "_pct"] = round(row[key + "_us"] * 1e5 / row["elapsed_ns"], 5)
        if order == 1:
            writer = csv.DictWriter(f, fieldnames=list(row), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        f.flush()
PY
python3 inlet_report.py "$RUN/results" "$RUN/visits/"* --archive
```
