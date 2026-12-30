# Five minutes at the inlet · 27 December 2026 UTC

**Six hitches in 17,627 pictures.** The longest interval was 53.77 ms. The last three hitches fell on consecutive frames. On two screens the largest split at the middle of one steering bird was less than a pixel, even though the screens sometimes held different poses for an entire frame.

These were five silent live visits on an active Linux desktop using private Sway 1.12 headless outputs, SDR, Vulkan, GeForce RTX 4090, driver 620.85.02 and Ryzen 9 5950X. The trials used the outputs as configured. Their modes stayed unchanged. The compositor reported zero refresh predictions and presentation flags. It discarded the first submission on each output during warmup and none during measurement. No physical scanout, HDR, battery, graphics power, thermal or quiet-desktop result was collected.

## One 4K screen

[Balanced](../README.md#measure-playback-on-the-current-desktop) used a moving camera, scheduled spectacles, 2,048 steering birds, seed 9801, adaptive detail and a 60 fps cap. The 3840 × 2160 output ran at 60 Hz and scale one. The player started at world second 165840, warmed for a minute, measured five minutes and allowed three more seconds for feedback. Detail stayed at Full.

| Measure | Observed |
| --- | ---: |
| [Presentation rate](live.csv) | 58.7561 fps |
| Median / p95 / p99 interval | 16.83 / 18.95 / 19.93 ms |
| Intervals within 1.25 frame budgets | 99.7617% |
| Intervals over 20.83 ms | 42 |
| [Hitches](hitches.csv) over two budgets | 6 |
| [Median advance in world time](motion.csv) | 16.78 ms |
| [Mean CPU use](resources.csv) | 0.2955 cores |
| Sampled resident high-water mark | 872.13 MiB |

The first submission came 2.49 seconds after player timing began. Compare the [longer profile trials](../2026-12-27-profiles/README.md) before drawing a conclusion from this one five-minute run. A good percentage can hide a run of late pictures.

## Two 1080p screens

The [return flight](../README.md#try-the-join-on-an-existing-desktop) followed bird 1026 out over the water and back above the trees. The two 1920 × 1080 outputs met along the middle of the panorama at scale one with level top edges. Each visit used Clearing, world second 383600, seed 9801, a fixed camera, 2,048 steering birds and no spectacles. Each warmed for three seconds and measured 24 seconds with three seconds for feedback. Both panels held Full detail at a 60 fps cap. No measured interval exceeded two budgets.

| Left / right Hz | Within 1.25 budgets, left / right | Same world time | Out · centre, ms, px | Back · centre, ms, px |
| --- | ---: | ---: | --- | --- |
| 60 / 120 | 99.930% / 99.236% | 77.55% | Both, 0.1175, 0.8817 | Neither, 0.3232, 0.7089 |
| 120 / 60 | 99.722% / 99.790% | 75.33% | Neither, 0.9161, 0.8777 | Both, 0.4114, 0.7128 |
| 60 / 60 | 100% / 100% | 74.57% | Both, 16.3783, 0.1763 | Both, 0.2241, 0.7076 |
| 59.94 / 119.88 | 100% / 99.375% | 0.06% | Both, 8.6407, 0.4837 | Neither, 4.3155, 0.4615 |

“Same world time” is the share of the common presentation span for which both panels held the same instant. On the fractional pair, the median difference was 5.47 ms and the 99th percentile was 22.09 ms. One run per layout cannot establish a refresh-rate effect.

Each crossing gives the time the projected centre lay on both panels or neither, then the greatest distance between the two projected centres during that interval. The longest disagreement happened on the matched pair. The two poses then differed by just 3.33 ms of world time. Wings can extend across the join even when the centre is absent. Compare [the earlier illustrated crossings](../2026-12-27-join/README.md#watch-the-join).

Offline, the renderer redrew each side at each of those two instants. Across all 16 checks the central 128 columns of the two synchronised crops matched the whole picture in RGB. This checks the crop geometry. The live compositor can still present the two halves at different times.

## Repeat

The player sources match `7c6d68e871e72b6a22482c52daab8f86f88b810b`. The [review build](../../../../engine/README.md#waterfall-review-builds) used Rust 1.99.1 for x86_64-unknown-linux-gnu and locked dependencies. The measurements identify the following files by SHA-256.

- Player `1988e27d8c9bb39164b6b0507f869ed32da6f2ca9b1b5c94685d2f3b21a5f63e`
- Pack `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a`

From this directory, use Python 3.11 or later to rebuild the four tables from the [numerical readings](visits.tar.xz). For offline image comparisons, set `PLAYER` and `PACK` to the matching files and use Python with NumPy and Pillow. The [checksums](SHA256SUMS) cover the readings and tables.

```bash
set -euo pipefail
sha256sum --check SHA256SUMS
RUN=$(mktemp -d)
tar -xJf visits.tar.xz -C "$RUN"
python3 -BS ../inlet_report.py "$RUN/tables" "$RUN/readings"
for name in live motion hitches resources; do
  cmp "$name.csv" "$RUN/tables/$name.csv"
done
for hz in 60-120 120-60 60-60 59.94-119.88; do
  mv "$RUN/$hz/crossing.json" "$RUN/$hz/original.json"
  python3 ../return_crossing.py "$PLAYER" "$PACK" "$RUN/$hz" --replay --strips
  cmp "$RUN/$hz/crossing.json" "$RUN/$hz/original.json"
done
```

All four tables and all four crossing reports reproduced byte for byte on the measured system. To take new readings, use a fresh output directory for each visit and the [screen visit](../screen_visit.py) and [crossing](../return_crossing.py) tools on a private virtual desktop with the modes above. The single-screen visit used `--display virtual --gpu discrete --profile balanced --length five`. Each paired visit used `--current virtual --measure-only`. Complete the measurements before rendering the strips.
