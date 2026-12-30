# Open Sky under desktop load · 29 December 2026 UTC

**All eight visits met the [99% target](../../../../PERFORMANCE.md#repeatable-run) at Full detail.** Adding a software video encode increased the number of late pictures in each five-minute pair. The twenty-minute pair went the other way. The quieter visit had more hitches, but the busy visit had the longest pause at **119.11 ms**. Neither reproduced the 182 ms pause in [issue #16](https://github.com/crowbaros/murmuration/issues/16). The cause of that pause remains open.

## After the first minute

Each row is a separate live visit, in run order. Quiet means no added job on an active desktop. Busy adds the same lower-priority encode. Host CPU use covers the whole command. CPU pressure measures the share of playback time when at least one task on the system was waiting for CPU. Both can include other desktop work.

| Visit | Host CPU use | CPU pressure | Intervals | Over 20.83 ms | Within 20.83 ms | p99 ms | Longest ms | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quiet 1 | 11.88% | 0.33% | 17,707 | 9 | 99.9492% | 19.74 | 95.00 | 1 |
| Busy 1 | 56.25% | 1.94% | 17,361 | 16 | 99.9078% | 20.05 | 26.94 | 0 |
| Busy 2 | 62.62% | 2.02% | 17,790 | 27 | 99.8482% | 19.80 | 29.36 | 0 |
| Quiet 2 | 5.50% | 0.24% | 17,790 | 2 | 99.9888% | 19.69 | 24.70 | 0 |
| Quiet 3 | 18.72% | 0.22% | 17,688 | 5 | 99.9717% | 19.83 | 23.25 | 0 |
| Busy 3 | 52.58% | 1.50% | 17,522 | 18 | 99.8973% | 20.03 | 24.61 | 0 |
| Busy 20 min | 55.60% | 1.99% | 70,698 | 61 | 99.9137% | 19.89 | 119.11 | 5 |
| Quiet 20 min | 5.66% | 0.33% | 71,150 | 73 | 99.8974% | 19.71 | 44.94 | 21 |

[Intervals](tables/periods.csv) are gaps between consecutive pictures reported as presented by Wayland. The table uses the issue’s literal 20.83 ms. The guide allows 1.25 × 1000 / 60 ms. At that exact threshold the busy twenty-minute visit had two fewer late intervals, giving **99.9165%**. All other steady scores agree at both cutoffs. A [hitch](tables/hitches.csv) exceeds twice the original frame budget, or 33.333… ms.

The [presentation report](tables/live.csv) includes median and p95 intervals, frame rates and path counts. There were no measured discards, [detail changes](tables/detail.csv) or sampled reductions in the 60 fps cap. Over twenty minutes the quiet and busy visits averaged 59.29 and 58.92 fps. Summing just the time beyond the guide’s allowance gives 644 ms quiet and 385 ms busy.

## Where the flight paused

The long visits stalled at different places. All five busy hitches ended between 8:38.99 and 8:40.56 after warmup. All 21 quiet hitches ended between 14:32.21 and 14:38.35. Compare the [same ten seconds](tables/pressure.csv) across visits. Each interval belongs to the window of the later submission. Steering and GPU columns give p99 times for those later pictures.

| Time after warmup | Visit | CPU pressure | Steering ms | GPU ms | Over 20.83 ms | Hitches | Longest ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8:30–8:40 | Quiet | 0.18% | 1.57 | 9.04 | 1 | 0 | 22.45 |
| | Busy | 17.46% | 11.24 | 5.56 | 10 | 4 | 119.11 |
| 8:40–8:50 | Quiet | 0.24% | 1.39 | 9.01 | 0 | 0 | 19.75 |
| | Busy | 15.56% | 6.66 | 5.63 | 7 | 1 | 36.21 |
| 14:30–14:40 | Quiet | 2.71% | 13.28 | 12.58 | 63 | 21 | 44.94 |
| | Busy | 1.94% | 2.88 | 7.41 | 0 | 0 | 20.81 |

The [pause trace](tables/pauses.csv) shows why a slow picture and catching up on the following draw need separate measurements.

- **Busy, frame 33,907.** Across the 119.11 ms gap, [world time](tables/motion.csv) advanced just 18.27 ms. The client spent 101.41 ms building the scene, including 51.11 ms preparing the flock with one steering step. It spent 10.10 ms encoding render commands and 0.34 ms polling earlier work. The GPU measured 4.28 ms for this scene. The following picture advanced 118.70 ms and took seven steering steps. The nearby one-second CPU pressure reading was 40.26%.
- **Quiet, frame 55,625.** At the 44.94 ms maximum the scene took 24.50 ms, including 16.04 ms for two steering steps and instance preparation. GPU time was 13.79 ms. CPU pressure in the corresponding second was 3.77%.
- **Quiet 1, frame 18,357.** The 95.00 ms gap included 82.84 ms preparing the bank with one step. The GPU took 6.46 ms. Six steering steps followed. CPU pressure reached 16.84% in that second despite averaging 0.33% over the visit. The other seven visits had no hitch in the same ten seconds.

Across the [eight visits](tables/phases.csv), median steering time rose in every busy partner, from 1.02–1.08 ms quiet to 1.34–1.37 ms busy. On the long visits median render-command encoding took 0.09 and 0.23 ms respectively. The p99 GPU times were 7.02 and 7.01 ms. For pictures arriving outside the guide’s allowance, median steering times were 7.04 ms quiet and 2.82 ms busy. The grouping uses the later picture, so a long gap can already have increased its steering work.

The client timings include any time the thread spent off CPU. Steering includes wind, roll, interpolation and instance packing within scene time. GPU timestamps cover the first through last scene passes, excluding the final blit and compositor. These clocks overlap. A long steering measurement cannot by itself distinguish computation from a scheduling delay. This is a diagnostic comparison of one build. No pacing change was tested.

## Startup and first minute

Each launch started a new process with the existing filesystem and driver caches. [Decode, preparation and first submission](tables/resources.csv) are separate from the playback score. The first submission took 984–1,047 ms quiet and 1,269–1,400 ms busy, including 189–201 and 246–289 ms respectively to decode the pack. One picture was discarded during each warmup. Busy 2 had 11.87% CPU pressure and five hitches in its first minute, with 96.9385% of intervals within 20.83 ms. Its next five minutes had no hitch.

For comparison with the original launch, the first twenty minutes **including** warmup scored 99.8975% quiet and 99.9108% busy within 20.83 ms. These two `from-launch` rows overlap the scored visits. They add no repeats.

## Conditions and limits

The [standalone build and pack](../../native/evidence/pair/2026-12-29-pressure.json) ran on Linux with a Ryzen 9 5950X, performance CPU governor, GeForce RTX 4090 and Vulkan driver 620.85.02. A private Sway 1.12 compositor provided one 3840 × 2160 virtual SDR output at 60 Hz and scale 1. Balanced requested 60 fps and adaptive detail. [Full detail](../../../../engine/src/quality.rs) kept the distant buffer at native dimensions and used four foreground samples. All launches used 2,048 simulated steering birds plus the authored flocks. Path counts measure drawing work. Visible birds were not counted.

The [Open Sky take](../shots.py) starts at world second 165900, seed 9801, with the moving camera, normal speed, changing weather, no saved clock and spectacles off. Steering continues during the first minute, so the score begins near 165960. The [18 December comparison](../2026-12-18/README.md#twenty-minute-visit) launched a minute earlier with private stills. Here the player ran without stills, recording or sound. Every run used the same optional diagnostics and memory-backed logs. Logging overhead was not isolated.

The [driver](visit.py) loops [the inlet film](../2026-12-29-inlet/Moving.mp4) through FFmpeg 9.1 and libx264 at 1080p with 24 encoder threads and nice increment 10. It discards the encoded output. Busy runs keep that job alive from before the board baseline through player exit. [Host CPU use](activity.csv) takes differences of the first eight counters in `/proc/stat`, excluding idle and I/O wait from busy time. The [Linux pressure](https://docs.kernel.org/accounting/psi.html) percentages use the change in system-wide `some` wait time divided by elapsed sample time. These counters cannot identify which task waited. Process sampling starts when the harness sees the first frame report. The one-second samples in the pause table count from that report, including warmup. Alignment with submission times is approximate.

The harness took a minute of board readings before each launch and sampled once per second during playback. On the long visits the graphics board averaged 63.81 W quiet and 71.63 W busy, or 33.25 and 45.22 W above their respective baselines. The extra energy was 11.08 and 15.07 Wh. These readings include other GPU clients and exclude the CPU and display. Peak process RSS, including startup, ranged from 694 to 726 MiB. No sampled board thermal slowdown was active. This active desktop cannot establish idle power, battery performance, physical scanout, behaviour on lower-power GPUs or the cost of another kind of background work.

## Repeat

From the [trial directory](../README.md#prepare), set `PLAYER` and `PACK` to the checked files and use Python 3.11+, Sway, swaymsg, wtype, the Linux pressure counters, NVIDIA board readings, FFmpeg with libx264 and GNU coreutils. Run one visit at a time with logs in private memory-backed storage. The [driver](visit.py) uses the ordinary `inlet.py` launch and changes the measurement window. Allow about an hour and a half.

```bash
set -euo pipefail
record=2026-12-29-pressure
pair=../native/evidence/pair/$record.json
RUN=$(mktemp -d /dev/shm/open-sky.XXXXXXXX)
export PYTHONPATH=.
for name in quiet-1 busy-1 busy-2 quiet-2 quiet-3 busy-3 busy-long quiet-long; do
  python3 -BSu "$record/visit.py" "$PLAYER" "$PACK" "$RUN" "$name"
done
python3 -BS "$record/summary.py" "$RUN" "$pair" "$RUN/tables" --archive
```

For another build, supply the corresponding build record. For an offline check of the [original archive](readings.tar.xz) use a fresh directory. The [analysis](summary.py) verifies the flight, build, mode and diagnostic joins, rejects repeated logs and checks the scored intervals against [the standard visit report](../inlet_report.py). It joins GPU results by submission number and checks the summed steering steps against the reported tick plus the initial look-ahead. Each period includes submissions from its start up to but excluding its end, measured from the first submission. The gap across the warmup cut and the shutdown tail are excluded.

```bash
set -euo pipefail
record=2026-12-29-pressure
pair=../native/evidence/pair/$record.json
(cd "$record" && sha256sum --check --strict SHA256SUMS)
RUN=$(mktemp -d)
mkdir "$RUN/raw"
tar -xJf "$record/readings.tar.xz" -C "$RUN/raw"
PYTHONPATH=. python3 -BS "$record/summary.py" "$RUN/raw" "$pair" "$RUN/tables"
diff -qr "$record/tables" "$RUN/tables"
```
