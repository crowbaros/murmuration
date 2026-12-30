# Two evenings on the inlet · 27 December 2026 UTC

**One of two visits met the timing target.** On one virtual 4K screen, the scheduled flight held Full detail and presented 99.44% of intervals within 20.83 ms. With spectacles off, the same launch fell to Low detail and briefly requested 30 fps. It recovered to Full. Neither visit lost a measured picture to a compositor discard. The longest wait for a picture was 311 ms.

## Twenty minutes of playback

These are live Wayland presentation times. The player could move the camera in both visits. The [initial target](../../../../PERFORMANCE.md#repeatable-run) is 99% of intervals within 1.25 times the requested frame budget after warmup. Both visits use the original 60 fps request throughout the calculation, including the period of fallback.

| Flight | Presented | fps | Median ms | p95 ms | p99 ms | Longest ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Scheduled | 69,986 | 58.32 | 17.00 | 18.45 | 19.97 | 132.48 | 99.4385% | 31 |
| Spectacles off | 69,391 | 57.83 | 16.95 | 18.34 | 25.61 | 310.96 | 98.6770% | 358 |

[Presentation intervals](live.csv) count successive pictures within the measured window. There was one startup discard before each window. [Every interval longer than 33.33 ms](hitches.csv) is listed with its frame, world time, detail and active paths. During the scheduled visit, 393 of 69,985 intervals exceeded 20.83 ms. With spectacles off, 918 of 69,390 exceeded it.

A late picture can show a short step in the flight, followed by a jump as the flock catches up. In the [motion table](motion.csv), the 99th percentile of the absolute difference between world and presentation intervals was 3.00 ms with spectacles and 3.32 ms without. At 13:01.87 in the second visit the picture arrived 310.96 ms after its predecessor. The world time on those two pictures differed by only 84.88 ms.

## At the reveals and between them

Each row uses the same 30 seconds in both visits, starting 15 seconds before the nearest whole second to a [scheduled moment](../inlet.py). Assign each interval by the world time of its second picture. The event names describe only the scheduled visit. The [section table](sections.csv) includes the exact ranges and counts. Between covers the other seventeen minutes, including ordinary banks and close passes.

| Section | Centre | Scheduled within 1.25× | Hitches | Spectacles off within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: |
| The Passage | 00:57 | 99.94% | 1 | 99.18% | 1 |
| The Feather | 04:03 | 99.54% | 2 | 99.94% | 0 |
| The Stillness | 07:37 | 99.83% | 0 | 100% | 0 |
| The Great Crow | 11:22 | 100% | 0 | 100% | 0 |
| The Last Bird | 13:36 | 99.83% | 0 | 88.19% | 83 |
| The Inversion | 19:14 | 100% | 0 | 100% | 0 |
| Between | | 99.36% | 28 | 98.79% | 274 |

The slowest scheduled interval fell at 17:16, outside these six sections. In the second visit, 344 of 358 hitches came between 12:00 and 13:30. Between 13:00 and 13:30, Linux recorded CPU pressure for 9.01% of elapsed time on the system. In the same stretch of the scheduled visit the reading was 1.39%. These counters include other processes. The two visits cannot isolate the cost of a spectacle.

The second visit stepped to Medium at 12:57.39, Low at 13:02.70, Medium at 13:35.37 and Full at 13:43.60. It submitted 660 pictures at Medium and 1,320 at Low. The [periodic player reports](samples.csv) show five 33.33 ms requests from 13:19.09 through 13:27.09. The surrounding samples at 13:16.97 and 13:28.17 request 16.67 ms. Reports are at frame 1 and every 60 frames, so these are sample times.

## Load and power

| Flight | First submission ms | CPU cores | Peak RSS MiB | Before W | Playing W | Extra W | Extra Wh | Peak °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Scheduled | 1,124 | 0.269 | 732.2 | 12.76 | 58.44 | 45.69 | 15.23 | 55.45 |
| Spectacles off | 1,512 | 0.250 | 732.8 | 13.00 | 56.62 | 43.62 | 14.54 | 55.39 |

The [readings](resources.csv) cover process CPU time, peak resident memory, system pressure and GPU board sensors. The first submission includes startup. A minute of ambient samples preceded each launch. The remaining power figures use one sample per second during the twenty measured minutes. Extra energy subtracts the ambient mean and integrates the difference for one third of an hour. The board reported no software or hardware thermal slowdown in these samples. The display, CPU and rest of the machine are outside the power reading.

Both launches used the [same staged player and pack](../../native/evidence/pair/2026-12-27-shore.json), Vulkan, a GeForce RTX 4090 with driver 620.85.02 and a Ryzen 9 5950X. One private Sway 1.12 headless output used 3840 × 2160, 60 Hz, scale 1 and SDR. The desktop was active, with light development during the visits. There were no screenshot, recording or audio requests. No GPU frame-duration trace was collected. Virtual presentation feedback cannot establish physical scanout. Quiet-desktop, lower-power GPU, battery and HDR checks remain open.

The [adaptive player](../../../../engine/README.md#background-detail) kept the native output size and 2,048 steering birds, with the authored flocks in addition. Both launches started at world second 165840, seed 9801, with a fresh persistent weather clock. The flock flew for a minute before measurement began at 165900. The [offline films](../README.md#watch-twenty-minutes-from-either-camera) start a fresh flock at 165900 with weather driven by the flight clock. They illustrate the schedule and cannot reproduce the live stalls or the exact steering and weather history.

## Repeat

From the [trial directory](../README.md), set `PLAYER` and `PACK` to the two checked files and `RUN` to a fresh private directory. Use Bash, Python 3.11+, the [Wayland test tools](../README.md#prepare), Linux pressure counters and NVIDIA board sensors.

```bash
set -euo pipefail
mkdir -p "$RUN"
for visit in scheduled natural; do
  flags=()
  if [[ "$visit" == natural ]]; then flags=(--natural); fi
  python3 -BSu inlet.py "$PLAYER" "$PACK" "$RUN/$visit" --layout uhd \
    --warmup 60 --seconds 1200 --baseline 60 --cap 60 --moment 165900 \
    --flock 2048 --pressure --sensors "${flags[@]}"
done
python3 -BS inlet_report.py "$RUN/timing" "$RUN/scheduled" "$RUN/natural" --archive
```

To check the [archived readings](readings.tar.xz), use another empty `RUN`. The archive contains the visit description and five tables per flight. The periodic reports are retained separately from the player logs. The measured frame ranges, presentation, motion, costs and hitches were recomputed from the archive. The four regenerated tables matched byte for byte. The [section calculation](sections.py) uses the same frame and feedback pairs.

```bash
set -euo pipefail
record=2026-12-27-shore
(cd "$record" && sha256sum --check --strict SHA256SUMS)
mkdir -p "$RUN/raw"
tar -xf "$record/readings.tar.xz" -C "$RUN/raw"
python3 -BS inlet_report.py "$RUN/rebuilt" "$RUN/raw/scheduled" "$RUN/raw/natural"
PYTHONPATH=. python3 -BS "$record/sections.py" "$RUN/raw" "$RUN/rebuilt/sections.csv"
for name in live motion resources hitches sections; do
  cmp "$record/$name.csv" "$RUN/rebuilt/$name.csv"
done
```
