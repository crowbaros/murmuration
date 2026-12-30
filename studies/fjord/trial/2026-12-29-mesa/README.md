# The Fjord on Mesa at 1080p · 29 December 2026 UTC

**Integrated Ryzen graphics missed both targets even at Low detail.** The Radeon RX 9060 XT met the target in all four visits at Full detail, with one late interval in 215,996. These [hardware checks](https://github.com/crowbaros/murmuration/issues/30) measure rendering on real GPUs and presentation on a virtual Wayland output. Physical scanout and visual quality remain untested.

Keep the [idle defaults](../../../../engine/src/desktop.rs) provisional. Eco adds 1,024 steering birds at 30 fps and Balanced adds 2,048 at 60 fps. In all four sustained visits on integrated graphics, median GPU time alone exceeded the 33.33 ms Eco budget. Changing profiles changes both the cap and the count. These visits cannot tell us how much a smaller flock would save at a fixed rate.

## Twenty-minute visits

The [pacing target](../../../../PERFORMANCE.md#repeatable-run) allows 1.25 times the original frame budget for at least 99% of intervals. A late picture takes over 41.67 ms on Eco or 20.83 ms on Balanced. A hitch lasts more than two original budgets. A drop to 30 fps during Balanced still counts against the 60 fps request.

| GPU | Profile | Spectacles | Intervals | fps | Median ms | p95 ms | p99 ms | Longest ms | Late | Within 1.25× | Hitches |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Integrated | Eco | Scheduled | 22,401 | 18.67 | 52.26 | 69.69 | 121.96 | 207.69 | 20,222 | 9.7272% | 1,313 |
| Integrated | Eco | Off | 23,111 | 19.26 | 50.40 | 58.79 | 116.30 | 207.96 | 21,532 | 6.8322% | 641 |
| Integrated | Balanced | Scheduled | 22,051 | 18.38 | 52.98 | 69.26 | 150.71 | 209.01 | 22,051 | 0.0000% | 22,051 |
| Integrated | Balanced | Off | 22,949 | 19.13 | 51.22 | 60.22 | 118.57 | 207.29 | 22,949 | 0.0000% | 22,949 |
| Discrete | Eco | Scheduled | 35,999 | 30.00 | 33.34 | 33.95 | 34.41 | 39.08 | 0 | 100% | 0 |
| Discrete | Eco | Off | 35,999 | 30.00 | 33.38 | 33.90 | 34.44 | 36.96 | 0 | 100% | 0 |
| Discrete | Balanced | Scheduled | 71,999 | 60.00 | 16.69 | 17.35 | 17.63 | 22.17 | 1 | 99.9986% | 0 |
| Discrete | Balanced | Off | 71,999 | 60.00 | 16.68 | 17.37 | 17.62 | 19.17 | 0 | 100% | 0 |

The [measurement window](../windows.py) starts 60 seconds after the first submission and covers the next 1,200 seconds. A three-second tail allows for late feedback. Each interval runs between successive pictures submitted in that window and reported as presented by Wayland. All eight windows were complete. There were no discards during measurement. In both integrated Balanced visits every interval exceeded 33.33 ms, so every interval counts as a hitch against the original 60 fps request.

The [section table](sections.csv) compares the same six half minutes with spectacles scheduled and off. Each starts 15 seconds before a rounded [event time](../inlet.py). The later picture’s world time assigns each interval to a section. On integrated Eco, every interval in those six sections was late in both visits. Between them, 17,351 of 19,530 were late with spectacles scheduled and 18,100 of 19,679 with them off.

**Look at 02:24, between spectacles.** All four integrated visits saw their longest interval within a tenth of a second of one another on the world clock. At 02:23.75 in scheduled Balanced, the 209.01 ms interval ended on a picture with 200.80 ms of GPU scene work. At 02:23.83 with spectacles off, the corresponding figures were 207.29 and 199.86 ms. Across the four visits all 755 intervals ending from 02:00 up to 02:30 exceeded 100 ms. Times here are relative to world second 165900. The diagnostics identify the expensive pictures without isolating a single draw or shader.

## Scene cost and memory

| GPU | Profile | Spectacles | Detail | GPU median / p99 ms | CPU scene median / p99 ms | Process CPU s | Max sampled RSS MiB |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| Integrated | Eco | Scheduled | Low | 48.15 / 116.60 | 2.45 / 4.63 | 66.04 | 570.4 |
| Integrated | Eco | Off | Low | 46.44 / 110.11 | 2.47 / 4.74 | 68.57 | 367.6 |
| Integrated | Balanced | Scheduled | Low | 47.97 / 142.26 | 3.38 / 6.53 | 127.66 | 368.3 |
| Integrated | Balanced | Off | Low | 46.37 / 110.15 | 3.29 / 6.54 | 128.34 | 369.4 |
| Discrete | Eco | Scheduled | Full | 2.91 / 17.04 | 2.46 / 3.74 | 131.68 | 569.9 |
| Discrete | Eco | Off | Full | 2.93 / 17.69 | 2.58 / 3.72 | 134.95 | 366.5 |
| Discrete | Balanced | Scheduled | Full | 2.58 / 12.79 | 2.13 / 3.51 | 283.56 | 368.1 |
| Discrete | Balanced | Off | Full | 2.54 / 12.77 | 2.16 / 3.39 | 285.09 | 366.8 |

The [playback table](playback.csv) covers all submissions in each measured window. Its two separate cold Eco rows cover the entire twelve-second visits. GPU timestamps were available for every submission and span the first to last scene pass, before the final display copy. CPU-side `scene_ms` is elapsed time building the [scene and steering flock](../../../../engine/src/flight.rs). It excludes planning, encoding and submission. CPU and GPU work on successive pictures can overlap.

Process CPU includes all player threads. Linux reported 100 ticks per second and 4,096 bytes per page. The process sampler has its own clock starting at launch. CPU time uses the difference between samples 60 and 1,260 for a long visit, or 0 and 12 for cold Eco. RSS is the largest resident set seen at one-second intervals over the entire launch, including startup. A higher peak between samples could go unseen.

## Cold start and first light

Each GPU had one twelve-second Eco launch with a fresh Mesa shader-cache directory. The pack had already been read during setup. Filesystem caches were uncontrolled. **Cold Balanced and cold starts with spectacles off remain untested.**

| GPU | Decode ms | Prepare ms | First submit ms | Intervals in first light | Median ms | p95 ms | p99 ms | Longest ms | Over 41.67 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Integrated | 134.20 | 770.48 | 942.28 | 22 | 52.07 | 53.75 | 53.85 | 53.88 | 22 |
| Discrete | 136.67 | 754.70 | 934.81 | 36 | 33.28 | 34.11 | 34.35 | 34.38 | 0 |

The [startup log](starts.csv) records pack decoding and renderer preparation, including 38 pipelines. First submit is elapsed time on the player clock through the first call to present. The compositor discarded the first picture on all ten launches. Its relative timestamps cannot give launch-to-visible latency.

The [idle light](../../../../engine/src/blit.rs) rises from three eighths to the selected level over 1.2 seconds starting at the first presentation request. As in the [first-light study](../../native/evidence/flight/2026-12-27-light/README.md#the-first-12-seconds-at-4k), count intervals ending within 1.2 seconds of the first **presented** picture. The [opening table](openings.csv) also covers the longer visits with the ordinary cache. Across all five starts per GPU, all 113 integrated intervals exceeded their profile allowance and all 252 discrete intervals met it. No pixels were sampled to check the brightness change.

## Adaptive detail

On the cold integrated launch, the first Medium submission came 3.15 s after the first submission and Low began at 6.13 s. Median GPU scene times were 47.51 ms over 60 Full submissions, 45.28 ms over 60 Medium and 31.24 ms over 167 Low. The view was moving, so these are different parts of the flight. The discrete GPU stayed at Full for all 361 submissions, with a median of 3.36 ms.

The [quality settings](../../../../engine/README.md#background-detail) increase the cloud sampling stride at Medium and Low. Medium uses 75% of each reflection dimension. Low halves those dimensions, scales the distant buffer to 80% on each axis and uses one foreground sample in place of four. The output stays at 1920 × 1080. The [log](changes.csv) shows the detail tier on each change. The buffer scales and sample counts come from the [renderer](../../../../engine/src/quality.rs). The run did not measure individual passes.

Both integrated Balanced visits reached Medium and then Low during warmup. The controller counts frame budgets. Under this load, the first 120 budgets at 60 fps took over six seconds of wall time. The player logs the target at submissions 1, 60, 120 and so on, so the last two columns bound the switch to 30 fps. All times are seconds since the first submission. Eco starts at the 30 fps floor.

| Spectacles | First Medium | First Low | Last 60 fps sample | First 30 fps sample |
| --- | ---: | ---: | ---: | ---: |
| Scheduled | 6.28 | 12.39 | 17.08 | 19.51 |
| Off | 6.37 | 12.65 | 17.51 | 20.02 |

Both visits stayed at Low, with no later 60 fps sample. The discrete GPU kept Full detail and its requested cap throughout the recorded samples.

**Readability remains untested on both GPUs.** Neither the timing rows nor a successful detail change shows whether the Witness, distant birds or formation silhouettes remain distinct. A visual check needs moving and fixed views through the same bank, close pass and formation, especially as the foreground switches to a single sample.

## Conditions

Two Ryzen 9 desktops ran the native Void candidate on CrowbarOS with Mesa Vulkan (RADV, package `mesa-vulkan-radeon-26.2.8_2`). Adapter probes with the same driver selection identified integrated Ryzen graphics (`RAPHAEL_MENDOCINO`) and a desktop Radeon RX 9060 XT (`GFX1200`). The discrete driver warned that its implementation was non-conformant and for testing only. These results cover one example of each class.

Each silent visit used one private [headless Sway output](../../../../engine/tests/wayland.py), 1920 × 1080 at 60 Hz, scale 1, with the second output disabled and the player’s SDR path. The player used `watch --span --idle --adaptive`, a moving camera, world second 165840, seed 9801 and fresh weather state. The profile counts and caps were set explicitly. Authored flights remain in both. Visible birds were not counted. Scheduled uses ordinary event pacing. Off adds `--natural`.

Both desktops ran on AC. After the cold start and a static baseline, each ran the same sequence once. Scheduled Eco came first, then Balanced off, scheduled Balanced and Eco off. The runs included tracing and disk logging. Other desktop load was uncontrolled. The traces omit the Sway package version. Three five-minute repeats, battery use, physical displays and mixed HDR/SDR remain untested here.

The measured player was a release-mode working build from before [the Studio and diagnostics merge](https://github.com/crowbaros/murmuration/pull/49). The [verified Void v1 candidate](../../native/evidence/pair/2026-12-29-v1-void.json) has the same pack and a different executable. Its twenty-minute Mesa performance remains untested.

| Input | SHA-256 |
| --- | --- |
| Void player | `046ff7d3c196a97ac405f6a69616b2b12d6328548666154ffcf1bdcbc2e3de83` |
| Fjord.pack | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |

## Check the readings offline

The [frame rows](frames.csv.xz) join `--timings`, `--feedback`, deferred [diagnostics](../../../../engine/README.md#capture-and-measure) and periodic `--stats` by submission on the single panel. A blank target means the player did not report the period for that submission. The [process rows](process.csv.xz) keep elapsed seconds, CPU ticks and resident pages. Both files are XZ-compressed CSV. They contain no pictures or desktop logs.

From this directory, use Python 3.11+ and an existing temporary directory in `RUN`. The [analysis](summary.py) uses the trial’s [cadence and percentile calculations](../report.py). It also writes every interval over two original budgets to `hitches.csv`, with the submission number, world time, detail and scene timings of the later picture.

```sh
set -eu
sha256sum --check --strict SHA256SUMS
PYTHONPATH=.. python3 -BS summary.py "$RUN/rebuilt"
for name in openings playback changes sections
do
  cmp "$name.csv" "$RUN/rebuilt/$name.csv"
done
```
