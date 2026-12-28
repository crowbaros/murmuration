# Twenty minutes from shore · 27–28 December 2026 UTC

**All four visits met the timing target on one virtual 1080p60 screen.** With the camera fixed, Balanced presented 59.77–59.79 pictures a second and Eco 29.97–30.00. Each visit stayed at Full detail and its original cap for the measured twenty minutes. The compositor discarded one picture at startup in each visit and none during measurement.

The longest pause came between reveals on scheduled Eco. The two Eco visits had nearly the same average frame rate, yet one had 19 hitches and the other had none.

## When the pictures arrived

The [initial target](../../../../PERFORMANCE.md#repeatable-run) is 99% of [presentation intervals](live.csv) within 1.25 times the requested frame budget. That gives Balanced 20.83 ms per interval and Eco 41.67 ms. A [hitch](hitches.csv) lasts longer than two budgets, over 33.33 ms for Balanced or 66.67 ms for Eco. A delay that stands out in one profile can fall below the hitch threshold in the other.

| Flight | Pictures | fps | Median ms | p95 ms | p99 ms | Longest ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced · scheduled | 71,746 | 59.79 | 16.64 | 17.30 | 19.14 | 64.75 | 99.9052% | 2 |
| Balanced · off | 71,721 | 59.77 | 16.63 | 17.31 | 19.23 | 158.30 | 99.9080% | 12 |
| Eco · off | 36,000 | 30.00 | 33.32 | 35.21 | 37.52 | 64.95 | 99.8361% | 0 |
| Eco · scheduled | 35,968 | 29.97 | 33.32 | 34.54 | 37.02 | 186.34 | 99.6330% | 19 |

Each pair of successive presentations gives one interval. The two **Beyond** columns sum only the time above each threshold. For example, a 50 ms wait on Balanced contributes 29.17 ms beyond 1.25× and 16.67 ms beyond 2×. [Step error](motion.csv) is the absolute difference between the advance of the world clock and the interval between those presentations.

| Flight | Intervals | Over 1.25× | Beyond 1.25× ms | Beyond 2× ms | p99 step error ms | Largest step error ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced · scheduled | 71,745 | 68 | 249.34 | 47.25 | 2.66 | 47.97 |
| Balanced · off | 71,720 | 66 | 588.62 | 251.73 | 2.71 | 141.23 |
| Eco · off | 35,999 | 59 | 259.78 | 0.00 | 4.97 | 31.62 |
| Eco · scheduled | 35,967 | 132 | 1,708.55 | 500.09 | 6.09 | 153.84 |

At 04:56.15 on scheduled Eco, the picture took 186.34 ms to arrive. The world had advanced only 32.50 ms since the preceding picture. In the next 70.78 ms of presentation time the world jumped ahead 170.89 ms. A similar pattern appeared with spectacles off on Balanced at 03:44.96. The picture took 158.30 ms and showed a step of 17.07 ms. The next step was 158.36 ms.

## Around the six scheduled events

Compare six half minutes with spectacles scheduled and switched off. The centres are The Passage at 00:57, The Feather at 04:03, The Stillness at 07:37, The Great Crow at 11:22, The Last Bird at 13:36 and The Inversion at 19:14. The [breakdown](sections.csv) assigns each interval by the world time of its second picture. Each section includes the 15 seconds before its centre and the 15 seconds starting there. **Between** covers the other seventeen minutes, including ordinary banks and close passes.

| Flight | Six sections | Within 1.25× | Hitches | Between | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced · scheduled | 10,745 | 99.8697% | 1 | 61,000 | 99.9115% | 1 |
| Balanced · off | 10,751 | 99.8977% | 0 | 60,969 | 99.9098% | 12 |
| Eco · off | 5,400 | 99.8704% | 0 | 30,599 | 99.8301% | 0 |
| Eco · scheduled | 5,400 | 99.9815% | 0 | 30,567 | 99.5714% | 19 |

Of the 33 hitches, one fell in the six sections, at 11:11.75 during the approach to The Great Crow. On scheduled Eco, eleven came in under fifteen seconds, from 06:04.99 to 06:19.49, between The Feather and The Stillness. With spectacles off on Balanced, eight came in just over a second around 03:45. There was only one visit per setting on an active desktop. We can locate these delays without knowing what caused them.

## Process readings

| Flight | First submit ms | CPU cores | Peak RSS MiB | Last reported steering tick | Weather steps |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balanced · scheduled | 2,089 | 0.2128 | 863.9 | 75,735 | 151,592 |
| Balanced · off | 2,090 | 0.2280 | 840.2 | 75,764 | 151,591 |
| Eco · off | 2,119 | 0.1000 | 858.1 | 75,716 | 151,592 |
| Eco · scheduled | 2,154 | 0.1045 | 853.3 | 75,658 | 151,591 |

The [resource readings](resources.csv) include CPU time for the player and its threads. One full core for the whole measured period would give 1.0. The last reported tick is a progress marker over the whole launch, including warmup and the tail. The trial does not measure every steering step or estimate skipped ticks from that marker.

## Conditions

These were **live, silent Wayland visits** with a fixed camera. A private Sway 1.12 compositor had a single active 1920 × 1080 headless output at 60 Hz, scale 1, SDR. The [standalone player and pack](../../native/evidence/pair/2026-12-27-clock.json) ran on a GeForce RTX 4090 with Vulkan driver 620.85.02 and a Ryzen 9 5950X. The desktop remained active. Light development and serial CPU checks continued. No other Murmuration captures or graphics checks ran during the four visits.

Each visit started with a fresh private weather clock at world second 165840, seed 9801, adaptive detail and the authored flights. Balanced added 2,048 steering birds at a 60 fps cap. Eco added 1,024 at a 30 fps cap. Changing the profile changes both numbers. The [4K study](../2026-12-27-profiles/README.md) varies them separately. Spectacles off uses `--natural` at the same speed. Neither setting requests Gentle.

The first minute let the birds steer into the inlet. The measurement covers the next 1,200 seconds, starting near world second 165900. A further three seconds allowed late presentation reports to arrive. The [offline films](../README.md#watch-twenty-minutes-from-either-camera) start their steering at 165900 with Changing weather. They show the schedule and the camera choices. The live visits have their own steering and weather history.

The [screen kit](../README.md#measure-playback-on-the-current-desktop) wrote its logs in memory. There were no capture or audio requests. Process readings came from Linux once a second. CPU use averages the measured window. Peak RSS takes the largest reported process high-water mark, including startup. First submit includes loading. Virtual presentation feedback does not establish physical scanout. We took no measurements of graphics board power, battery discharge, thermals, GPU frame durations or system pressure. This run cannot establish the cause of a pause, quiet-desktop performance, a power ceiling or behaviour on integrated graphics, physical displays or HDR.

## Repeat the measurements

Use the [screen kit](../screen_kit.py) from `2694106` with the [recorded pair](../../native/evidence/pair/2026-12-27-clock.json). Set `KIT` to the absolute path of the kit and `RUN` to an empty directory. Run only in a disposable Wayland session with the single virtual screen described above. The player opens on every active output. Give each visit a fresh private home and state directory, and use temporary storage in memory.

```bash
set -euo pipefail
cd "$RUN"
for name in balanced-scheduled balanced-natural eco-natural eco-scheduled; do
  flags=()
  if [[ "$name" == *-natural ]]; then flags=(--natural); fi
  "$KIT/Check" visit virtual "$name" --gpu discrete --power unknown \
    --length twenty --profile "${name%-*}" --locked "${flags[@]}"
done
```

To check the [original readings](readings.tar.xz) offline, use an empty `RUN` and start in the [trial directory](../README.md). The archive contains only the visit descriptions and numerical submission, feedback and process tables. No desktop, GPU or player is needed to rebuild the tables.

```bash
set -euo pipefail
record=2026-12-28-fixed
(cd "$record" && sha256sum --check --strict SHA256SUMS)
mkdir "$RUN/raw"
tar -xf "$record/readings.tar.xz" -C "$RUN/raw"
python3 -BS inlet_report.py "$RUN/rebuilt" "$RUN/raw/"* --archive
PYTHONPATH=. python3 -BS "$record/sections.py" "$RUN/raw" "$RUN/rebuilt/sections.csv"
for table in live motion resources hitches sections; do
  cmp "$record/$table.csv" "$RUN/rebuilt/$table.csv"
done
```

With the same kit, [compare](../screen_compare.py) one setting at a time. These commands run without a display. Changing both the profile and the spectacles at once makes the comparison ambiguous.

```bash
cd "$RUN/raw"
"$KIT/Check" compare balanced-scheduled balanced-natural
"$KIT/Check" compare eco-scheduled eco-natural
"$KIT/Check" compare balanced-scheduled eco-scheduled
"$KIT/Check" compare balanced-natural eco-natural
```
