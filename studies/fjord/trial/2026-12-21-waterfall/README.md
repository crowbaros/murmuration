# Flight at the waterfall · 20–21 December 2026 UTC

**Two of five twenty-minute visits met the pacing target after warmup.** They were the fixed view at 1080p60 and the moving view at 4K60. Both kept full detail. The moving views at 1080p60 and 1080p120 missed the target. A pair of 4K screens ran as one panorama and fell as low as the 30 fps setting.

From 10:31 to 10:47, [the arch above the inlet](../../native/evidence/flight/2026-12-20-waterfall/gathering.mp4) brought 100,000 distant birds into the pass. All six virtual outputs held full detail with no hitches during this passage. Between 99.37% and 100% of presentation intervals fell within 20.833 ms.

## Twenty minutes from the same launch

The flock takes the low route across the waterfall and settles into a longer circuit. The moving camera visits the [Witness](../../native/evidence/flight/2026-12-20-waterfall/ledge.mp4) and returns to the valley before the distant flock fills the pass. The [shore view](../../native/evidence/flight/2026-12-20-waterfall/ledge-shore.mp4) stays with the valley. These links are offline recordings. The measurements below come from the live player in a private Wayland session.

The [initial target](../../../../PERFORMANCE.md#repeatable-run) is at least 99% of presentation intervals within 1.25 times the requested frame budget on every panel after warmup. At 60 fps that is 20.833 ms on both 60 Hz and 120 Hz screens. The table starts one minute into each flight and covers the remaining nineteen minutes. A hitch is an interval over 33.333 ms. The last two rows belong to a single visit across two 4K60 screens.

| Screen and camera | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1080p120 · moving | 68,281 | 0 | 59.90 | 16.64 | 19.11 | 21.47 | 185.40 | 98.5296% | 35 |
| 1080p60 · moving | 66,564 | 0 | 58.39 | 16.72 | 19.03 | 24.50 | 181.06 | 98.1356% | 237 |
| 1080p60 · shore | 67,595 | 0 | 59.29 | 16.67 | 18.03 | 19.79 | 107.29 | 99.4985% | 51 |
| 4K60 · moving | 66,665 | 0 | 58.48 | 16.85 | 19.16 | 20.23 | 108.91 | 99.2515% | 79 |
| Pair · left · moving | 65,865 | 0 | 57.78 | 16.50 | 19.37 | 33.69 | 524.97 | 96.2863% | 742 |
| Pair · right · moving | 65,651 | 0 | 57.59 | 16.53 | 19.63 | 34.13 | 371.98 | 95.9421% | 791 |

All four single-screen visits held full detail throughout. The 4K visit illustrates the effect of warmup. Including the first minute, 98.9984% of intervals met the threshold, just below the target. The 120 Hz visit came closest to averaging 60 fps after warmup, yet 1,004 of its 68,280 intervals exceeded 20.833 ms.

Each side of the 4K pair changed detail ten times. Both used medium and low detail and reached a 33.333 ms target. The table keeps the original 60 fps request as the reference throughout.

## Shorter visits

The same calculation starts one minute in and continues through the end of each shorter flight. For **Waterfall** this gives 92 seconds. **Climb** has 168, **Overlook** 112 and **Squall** 90. The two views of each panorama share a single launch. Climb places a 1440 × 2560 portrait screen beside a 3840 × 2160 screen, both at 60 Hz.

| Flight | Screen and camera | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Waterfall | 1080p60 · moving | 5,390 | 0 | 58.59 | 16.71 | 19.26 | 22.89 | 81.82 | 98.4042% | 13 |
| Waterfall | 1080p120 · moving | 5,516 | 0 | 59.95 | 16.65 | 19.20 | 22.01 | 40.19 | 98.0054% | 1 |
| Waterfall | 1080p120 · shore | 5,519 | 0 | 59.99 | 16.65 | 18.72 | 20.69 | 31.82 | 99.0758% | 0 |
| Waterfall | 1080p60 · shore | 5,039 | 0 | 54.77 | 16.86 | 21.89 | 41.81 | 211.62 | 93.8865% | 75 |
| Waterfall | Pair · left · moving | 5,294 | 0 | 57.54 | 16.53 | 21.58 | 31.24 | 69.02 | 94.5022% | 36 |
| Waterfall | Pair · right · moving | 5,242 | 0 | 56.98 | 16.56 | 22.92 | 34.20 | 68.00 | 93.2646% | 62 |
| Waterfall | Pair · left · shore | 5,507 | 0 | 59.86 | 16.48 | 17.79 | 19.50 | 37.50 | 99.5278% | 2 |
| Waterfall | Pair · right · shore | 5,505 | 0 | 59.84 | 16.52 | 17.67 | 19.98 | 41.95 | 99.5276% | 2 |
| Climb | 4K at 1.5× · moving | 9,757 | 0 | 58.08 | 16.55 | 19.13 | 34.26 | 88.59 | 97.0377% | 162 |
| Climb | Portrait at 1.25× · moving | 9,401 | 0 | 55.96 | 16.55 | 33.12 | 37.00 | 105.21 | 93.5532% | 434 |
| Climb | 4K at 1.5× · shore | 9,895 | 0 | 58.89 | 16.58 | 18.57 | 23.95 | 53.49 | 98.4738% | 56 |
| Climb | Portrait at 1.25× · shore | 9,585 | 0 | 57.05 | 16.58 | 19.90 | 36.82 | 57.00 | 95.5968% | 358 |
| Overlook | 4K60 · moving | 6,588 | 0 | 58.82 | 16.73 | 18.78 | 21.49 | 50.13 | 98.6185% | 5 |
| Overlook | 4K60 · shore | 6,597 | 0 | 58.91 | 16.57 | 18.63 | 23.57 | 81.99 | 98.2717% | 19 |
| Squall | 1080p60 · moving | 5,055 | 0 | 56.16 | 16.90 | 20.94 | 32.63 | 93.08 | 94.9149% | 50 |
| Squall | 1080p60 · shore | 4,839 | 0 | 53.76 | 16.91 | 24.12 | 48.91 | 249.62 | 91.7735% | 112 |

Only two of these twelve visits met the target on every panel. Both showed Waterfall from shore. One used a 120 Hz screen and the other a matched 4K pair. The pair used medium detail in the opening minute and full detail throughout the measured 92 seconds. The fixed 1080p60 views of Waterfall and Squall also used medium detail.

All 17 launches together recorded 582,227 presentations, 17 discards and [3,907 hitches](hitches.csv). All the discards occurred in the first minute of playback.

## Across two screens

The [separation table](separation.csv) uses the full visits from launch. The percentage measures how long the two panels show exactly the same world time. The other columns measure the gap between those world times, weighted by duration. A frame stays on screen until another picture replaces it, including when the compositor discards a submission.

| Flight | Same world time | p95 ms | p99 ms | Max ms |
| --- | ---: | ---: | ---: | ---: |
| Clearing · moving | 84.0543% | 11.85 | 17.96 | 534.70 |
| Climb · moving | 56.6039% | 16.39 | 19.66 | 87.34 |
| Climb · shore | 57.1985% | 16.62 | 23.12 | 69.98 |
| Waterfall · moving | 87.0163% | 10.90 | 16.87 | 59.00 |
| Waterfall · shore | 89.2823% | 10.41 | 17.78 | 149.73 |

On the matched 4K pair, the two screens showed the same moment for 84.05% of the long visit. Their largest gap was 535 ms. On the mixed-size layout the two screens showed the same moment for about 57% of either visit. The [offline panel checks](../../native/evidence/flight/2026-12-20-waterfall/README.md#across-displays) compare pictures at identical times. They cannot detect this difference in live timing.

## CPU, memory and board power

The table covers all twenty minutes of the five long visits. One CPU core is one second of process CPU time per elapsed second. Peak resident memory includes startup. GPU board readings were sampled once a second, starting with 60 seconds of desktop activity immediately before each launch. The extra watts are the playing average minus the preceding average. Multiplying that difference by one third of an hour gives the extra watt-hours. This excludes CPU and display energy.

| Screen and camera | CPU cores | Peak MiB | Ambient W | Playing W | Extra W | Extra Wh | Peak °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1080p120 · moving | 0.294 | 734.1 | 36.81 | 47.70 | 10.89 | 3.63 | 50.8 |
| 1080p60 · moving | 0.311 | 731.4 | 27.59 | 54.97 | 27.38 | 9.13 | 56.6 |
| 1080p60 · shore | 0.236 | 731.5 | 27.95 | 40.46 | 12.51 | 4.17 | 50.6 |
| 4K60 · moving | 0.282 | 726.9 | 27.44 | 73.76 | 46.32 | 15.44 | 56.2 |
| Both 4K screens · moving | 0.354 | 739.2 | 29.30 | 117.61 | 88.32 | 29.44 | 61.7 |

The board reported no hardware or software thermal slowdown in 6,000 active samples. Its mean draw before playback varied from 27.44 to 36.81 W. Desktop activity also varied during the runs, so differences between rows cannot isolate the cost of a camera, resolution or refresh rate. The shorter visits have no power readings.

## Rendering the filmed sections at 4K

A separate, uncapped trial drew the same flights at full detail on a single 3840 × 2160 canvas. It advances the world by 1/60 second per frame and waits for the GPU to finish each picture. Each row covers the time window in the corresponding short recording. The 4K trial includes every frame at 60 Hz even when the review copy has 30.

The CPU and GPU columns give p95 milliseconds. CPU time covers planning and submission. GPU timestamps span the first to last scene pass. The work columns give p99 milliseconds through completion and timing readback. The two processors can overlap. This experiment excludes the compositor.

| Section | Frames per view | CPU moving | CPU shore | GPU moving | GPU shore | Work moving | Work shore |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Waterfall | 1,440 | 3.47 | 4.12 | 2.21 | 2.33 | 6.77 | 7.43 |
| Ledge | 1,680 | 4.02 | 3.48 | 3.10 | 2.31 | 8.79 | 6.87 |
| Gathering | 960 | 3.47 | 3.94 | 2.52 | 2.64 | 6.43 | 7.25 |
| Climb | 1,620 | 16.70 | 5.78 | 5.29 | 2.70 | 39.60 | 9.56 |
| Overlook | 4,500 | 6.30 | 6.65 | 2.74 | 2.89 | 11.77 | 12.55 |
| Squall | 3,240 | 10.18 | 3.97 | 4.16 | 2.53 | 20.21 | 7.43 |
| High pass | 1,680 | 5.42 | 3.63 | 2.41 | 2.53 | 9.70 | 6.86 |

The player drew 118,920 frames from launch, including 30,240 in these excerpts. In both views of Waterfall, the ledge and Gathering, every frame finished within 16.67 ms. In the moving view of [Climb](../../native/evidence/flight/2026-12-20-waterfall/climb.mp4), 263 of 1,620 frames took longer. In the moving view of [Squall](../../native/evidence/flight/2026-12-20-squall/squall.mp4), 99 of 3,240 did. Overlook had eight such frames in the moving view and fourteen from shore. These timings describe one run of each view on an active desktop.

## Conditions

The [staged player and pack](../../native/evidence/pair/2026-12-20-waterfall.json) came from a clean build of `4352f7bb6284104edd6aba74585cd8bda9f17abf` with Rust 1.99.1. See the [build record](../../../../engine/README.md#waterfall-review-builds) for checksums and the host comparison. Each visit launched a fresh player. No timing run requested a still or recorded a movie.

The system ran Linux x86-64 on a 16-core Ryzen 9 5950X with an RTX 4090, driver 620.85.02, Vulkan and headless Sway 1.12. All outputs used SDR. The desktop was active throughout the trial.

All flights use 2,048 steering birds and turn spectacles off. Individual close birds and distant flocks have separate paths. The arch at 10:38 includes 100,000 distant birds on authored paths. The [framing and spacing surveys](../../native/evidence/flight/2026-12-20-waterfall/README.md#what-stays-in-frame) distinguish simulated birds, projected centres and occlusion.

| Flight | Inlet time | Seed | Weather | Duration |
| --- | ---: | ---: | --- | ---: |
| Waterfall | 383600 | 9801 | Clearing | 152 s |
| Clearing | 383600 | 9801 | Clearing | 1,200 s |
| Climb | 165540 | 9801 | No override | 228 s |
| Overlook | 165900 | 9801 | No override | 172 s |
| Squall | 91280 | 11322 | No override | 150 s |

These are directed launches. They use the [filmed settings](../shots.py) without a saved weather clock. Each live visit uses one shared flock, adaptive detail, four foreground samples and a 60 fps cap. Both cameras start the birds steering at launch. The live player can skip steering steps after a stall, so the birds in the two visits can drift apart.

Each panel presents at its native output size. [Medium detail](../../../../engine/src/quality.rs) reduces cloud sampling and scales each dimension of the reflection buffer to 75%. Low detail reduces cloud sampling again, scales reflections to 50% and scales the scene buffer to 80%. The percentages are relative to the [full buffers for that view](../../../../worlds/fjord/source/river/currents.mjs).

The [live table](live.csv) covers each complete visit. The [interval table](intervals.csv) repeats the calculation from one minute in to the end of each visit and for the windows in the [Waterfall](../../native/evidence/flight/2026-12-20-waterfall/README.md) and [Squall](../../native/evidence/flight/2026-12-20-squall/README.md) excerpts. Windows start at the first submission on the last panel to start, plus the stated offset. The ending boundary is excluded. A submission belongs to its window even when presentation happens later. The time between submissions can differ from the time between presentations.

The [motion table](motion.csv) compares each step in world time with the elapsed time between the two presented frames. In the interval table, `motion_pct` counts the percentage of these steps within 20.833 ms. The pacing target uses presentation intervals. [Hitches](hitches.csv) are presentation intervals longer than two frame budgets. [Resources](resources.csv) include process CPU, peak resident memory, initialisation time and [system pressure](../README.md#measure-the-filmed-flights). CPU, memory and I/O pressure count time when at least one task anywhere on the system waited for that resource. The intervals can overlap.

An independent calculation from the archived readings matched all 22 panel records, 66 timing windows and five comparisons across screens. Rebuilding the five full-visit tables from the archive reproduced them byte for byte. A separate calculation from the uncapped frame timings matched all 14 rows of [render.csv](render.csv). The raw timing logs remain outside Git.

The virtual compositor provides timestamps. Physical scanout, panel colour and bezels, mixed HDR and SDR, quiet-desktop and battery baselines, and lower-power GPUs remain untested. The recordings and measurements leave [owner review](../../../../ROADMAP.md#iii--create) open.

## Repeat the live visits

Set `PLAYER` and `PACK` to the absolute paths of the staged pair. From the [trial directory](../README.md#measure-the-filmed-flights), use Bash, the private Sway dependencies and a new output directory in `RUN`. The last five visits require NVIDIA board telemetry.

```bash
set -euo pipefail
: "${PLAYER:?}" "${PACK:?}" "${RUN:?}"
mkdir -p "$RUN/visits"
visit_fjord() {
  local name=$1
  shift
  python3 -B inlet.py "$PLAYER" "$PACK" "$RUN/visits/$name" --cap 60 --pressure "$@"
}
visit_fjord waterfall-hd --take waterfall --layout hd
visit_fjord waterfall-fast --take waterfall --layout fast
visit_fjord waterfall-fast-shore --take waterfall --layout fast --locked
visit_fjord waterfall-hd-shore --take waterfall --layout hd --locked
visit_fjord waterfall-pair --take waterfall --layout pair
visit_fjord waterfall-pair-shore --take waterfall --layout pair --locked
visit_fjord climb-portrait --take climb --layout portrait
visit_fjord climb-portrait-shore --take climb --layout portrait --locked
visit_fjord overlook-uhd --take overlook --layout uhd
visit_fjord overlook-uhd-shore --take overlook --layout uhd --locked
visit_fjord squall-hd --take squall --layout hd
visit_fjord squall-hd-shore --take squall --layout hd --locked
visit_fjord clearing-fast --take clearing --layout fast --sensors --baseline 60
visit_fjord clearing-hd --take clearing --layout hd --sensors --baseline 60
visit_fjord clearing-hd-shore --take clearing --layout hd --locked --sensors --baseline 60
visit_fjord clearing-uhd --take clearing --layout uhd --sensors --baseline 60
visit_fjord clearing-pair --take clearing --layout pair --sensors --baseline 60
python3 -B inlet_report.py "$RUN/report" "$RUN/visits/"* --archive
```

Use [the same report code](../inlet_report.py) for shorter intervals. This example measures the fixed view of the waterfall from 01:12 to 01:36.

```bash
python3 -B - "$RUN/visits/waterfall-hd-shore" <<'PY'
from pathlib import Path
import sys
from inlet_report import describe, panels

path = Path(sys.argv[1])
window = dict(describe(path), warmup=72, seconds=96 - 72)
motion = []
for result in panels(path, window, [], motion, []):
    print(result)
print(motion)
PY
```

## Repeat the serial rendering

Use the same player and pack. For each of the [four launches](../shots.py), start at the beginning and render through the final excerpt. The warmup draws the opening 120 frames before restarting the flock. Keep every frame from launch to preserve the route.

```bash
render_fjord() {
  local name=$1 seconds=$2 camera
  local -a fixed
  shift 2
  for camera in moving shore; do
    fixed=()
    if [[ $camera == shore ]]; then fixed=(--locked); fi
    "$PLAYER" bench --pack "$PACK" --size 3840x2160 --uncapped --warmup 120 \
      --fps 60 --frames "$((seconds*60))" --natural --flock 2048 "$@" "${fixed[@]}" \
      > "$RUN/$name-$camera.csv"
  done
}
render_fjord clearing 647 --moment 383600 --seed 9801 --weather clearing
render_fjord climb 79 --moment 165540 --seed 9801
render_fjord overlook 122 --moment 165900 --seed 9801
render_fjord squall 143 --moment 91280 --seed 11322
```

The Clearing launch covers Waterfall, the ledge and Gathering. Squall covers the rain and High pass. For each row of [render.csv](render.csv), take frames from `60 × start_s` up to but excluding `60 × stop_s`. Compute CPU time by adding `plan_ms` and `submit_ms` for each frame. Use [linear interpolation](../report.py) for percentiles of the CPU, GPU and work times. Divide 1,000 by the mean `interval_ms` to obtain serial frames per second.

[Checksums](SHA256SUMS) cover the measurement tables.
