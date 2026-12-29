# Display and power targets

These are the display, quality and power targets for Murmuration, updated with the [Phase II baseline](studies/fjord/trial/2026-12-15/README.md) and [follow-up measurements](studies/fjord/trial/2026-12-16/README.md). Report actual resolution, internal render scale, bird count and sustained frame pacing together.

## Phase II baseline and Phase III defaults

Phase II measured the native Rust + `wgpu` trial player on one GeForce RTX 4090-class GPU on an active desktop with virtual Sway 1.12 Wayland outputs in SDR. At 4K60 over twenty minutes it presented `59.92 fps` with `0` discards, `414 MiB` peak RSS and `44.55 W` mean GPU board draw above idle; across two 4K outputs for twenty minutes it held full detail at `59.99 / 59.98 fps` (`28.47 Wh` above idle at 60 fps vs. `13.30 Wh` at 30 fps). Dropping a 4K bank from 60 to 30 fps cut mean incremental GPU board draw from `54.30 W` to `24.07 W`.

Phase III starts with these provisional defaults:

- **Cadence:** `Balanced` targets **60 fps on AC**; `Eco` targets **30 fps on battery** (and is available on AC for quiet, low-power playback).
- **Idle flock** — The [desktop player](studies/fjord/native/README.md#a-steering-flock) adds 1,024 steering birds in Eco and 2,048 in Balanced. These are provisional counts for full playback trials. The [CPU measurements](studies/fjord/native/evidence/steering/2026-12-18/README.md) exclude drawing and presentation. Catching up after a stall can cost up to eight steering steps before the next picture.
- **Adaptive fallback:** Medium increases the cloud sampling stride and reduces reflection dimensions to 75%. Low increases the stride again, halves reflection dimensions, scales the distant buffer to 80% and uses one foreground sample. Reduce cadence only after Low. Check that the Witness and formation silhouettes remain readable.
- **Mountain exit:** when the ridge altitude blend is at most 0.0001 and mountain opacity is at most 5%, the stratus tail clears before its volumetric work. A [follow-up motion check](studies/fjord/native/evidence/performance/2026-12-29-veil/README.md) caught a one-frame change here. The player now fades the cloud from 11% to 5% mountain opacity on either side of a flight. In a [6,144 × 2,560 Vulkan trial](studies/fjord/native/evidence/performance/2026-12-27-mountain-exit/README.md) at Low detail with 2,048 steering birds, median GPU time at the cutoff fell from 4.80 ms to 2.99 ms. The frame at 11% opacity stayed byte-identical. This is a measured optimization on the RTX 4090-class test adapter and is not a Phase III exit result.
- **Wayland pacing** — When both views of a pair are visible and the capped periods differ by at most 0.2%, use the longer period for both. Keep independent compositor callbacks. The [sustained comparison](studies/fjord/trial/2026-12-28-sustained/README.md) covers 59.94 and 119.88 Hz at a 60 fps cap. At [60 and 120 Hz](studies/fjord/trial/2026-12-29-join/README.md) the capped periods already match, but callbacks can arrive on opposite sides of a request deadline. The [27 December experiments](studies/fjord/trial/2026-12-27-join/README.md) remain separate.
- **Cloud below the ridge** — On a drop to Low detail, the high pass uses at most the Full cloud dimensions on each axis. The [Low detail comparison](studies/fjord/trial/2026-12-28-shelf/README.md) covers 1920 × 1200 and 3840 × 2160, where scaling the terrain alone would increase the number of cloud samples. When the coast returns, the cloud renderer shortens each ray to the visible shore or water. This changes the distance sampled along a ray and keeps the same number of rays across the picture.
- **Mesa Vulkan at 1080p** — Across [eight twenty-minute visits](studies/fjord/trial/2026-12-29-mesa/README.md) on a virtual 1080p60 output, a Radeon RX 9060 XT met the pacing target at Full detail in Eco and Balanced with spectacles scheduled and off. Integrated Ryzen graphics averaged 18.38–19.26 fps at Low detail and missed the target in all four visits. Changing the cap and flock together leaves the cost of the extra birds unresolved.
- **Still to check for Phase III exit** — Witness and formation readability through [adaptive changes on Mesa](studies/fjord/trial/2026-12-29-mesa/README.md#adaptive-detail), an integrated-GPU setting that meets the pacing target plus the remaining Mesa checks, battery vs. AC per-device power ceilings, quiet-desktop power baselines and panel draw, physical multi-display scanout/bezels/mixed refresh, and mixed HDR/SDR presentation.

The [27 December startup comparison](studies/fjord/trial/2026-12-27-startup/README.md) withdrew idle visits during loading on two virtual screens. At 50 ms after the pack report, median time to exit fell from 990 to 57 ms. Once both panels had a first submission, it increased from 94 to 100 ms. The desktop still needs to return or lock independently of cleanup.

In the [first-light trial](studies/fjord/native/evidence/flight/2026-12-27-light/README.md) on a virtual 4K output, the revised player’s p99 presentation interval during the opening 1.2 seconds was 34.72 ms at a 30 fps cap and 17.31 ms at 60. Two mirrored virtual screens reached the same highlight limit at quarter speed. The trial also covers dismissal while the light rises.

The [18 December CPU trial](studies/fjord/native/evidence/steering/2026-12-18/README.md) isolates the cost of steering up to 100,000 birds. The [19 December trial](studies/fjord/native/evidence/steering/2026-12-19/README.md) measures the rising bank at 1,024 to 8,192 birds, with every bird steering every tick. Scanning adjacent cells in rows reduced median tick time by 20–29% in that comparison. Compare tick times with full rendering and presentation measurements before choosing a flock size.

The [20 December steering comparison](studies/fjord/native/evidence/steering/2026-12-20/README.md) kept predicted positions alongside those rows. At 2,048 birds the median saving across six pairs was 12.4% in elapsed time per tick and 12.7% in process CPU time per step. The twelve flight replays matched through every wingbeat. One step at 8,192 birds still took longer than a 60 fps frame.

The [18 December playback record](studies/fjord/trial/2026-12-18/README.md) is the first full-rendering check of the provisional Balanced count. One virtual 4K SDR output held 2,048 steering birds at full detail with no discarded frames over twenty minutes, but 97.65% of ordinary and 97.58% of natural presentation intervals were within the 1.25× budget. Those visits used an active desktop and included private event stills, so they do not establish quiet-machine power or the 99% goal.

The [19 December trials](studies/fjord/trial/2026-12-19/README.md) follow the [travelling turn](studies/fjord/native/evidence/flight/2026-12-19-return/README.md) and a change to single-window pacing. At 2,048 steering birds the revised player kept 99.994% of scheduled and 99.993% of natural presentation intervals within the 1.25× budget over twenty minutes. All five twenty-minute visits on one virtual 4K SDR output kept full detail with no discards. These visits used an active desktop without capture requests.

The [shorter repeats](studies/fjord/trial/2026-12-19/README.md#five-minute-repeats) found stalls at all four counts across different desktop loads. The [mixed-rate checks](studies/fjord/trial/2026-12-19/README.md#across-two-screens) also showed uneven presentation on the faster panel. The defaults remain provisional. On the long natural visit, 8,192 birds used 3.2 times as much process CPU as 2,048.

The [20 December trials](studies/fjord/trial/2026-12-20/README.md) repeated the revised camera flights on an active desktop. At 2,048 birds on one virtual 4K output, both twenty-minute visits from the filmed launch met the target. The scheduled visit after warmup fell to 95.03% of intervals within 20.83 ms, including a drop to 30 fps. On [two matched 4K outputs](studies/fjord/trial/2026-12-20/README.md#are-the-panels-showing-the-same-moment) both panels met the target for a minute, yet the world times on display sometimes differed by more than a frame. Measure presentation and the time shown on each side of a join together.

In [23 repeat visits](studies/fjord/trial/2026-12-20-load/README.md), the same 1080p flight went from 27.4 to 59.0 fps. Only two visits met the target in both series. Record desktop load alongside resolution and flock size before drawing conclusions from short flights.

In [eight Open Sky visits](studies/fjord/trial/2026-12-29-pressure/README.md) on one virtual 4K60 output, all eight held Full detail with 2,048 steering birds and met the target. Over twenty minutes, 99.8974% of intervals on the quieter desktop and 99.9137% during a software video encode fell within 20.83 ms. The longest gaps were 44.94 and 119.11 ms respectively. The hitches clustered at different points in the flight. Compare the same seconds across visits and separate steering time on a late picture from catch-up steps on the next one.

The [Waterfall trials](studies/fjord/trial/2026-12-21-waterfall/README.md) measured the same evening with 2,048 steering birds and spectacles off. Two of five twenty-minute visits met the 99% target after warmup. The fixed 1080p60 view reached 99.50% and the moving 4K60 view reached 99.25%. The moving 1080p views missed it at both 60 and 120 Hz. Across two 4K screens the player reduced detail and reached the 30 fps setting. These were virtual SDR outputs on an active desktop.

In [two more twenty-minute visits](studies/fjord/trial/2026-12-27-shore/README.md) on one virtual 4K60 screen, 99.44% of scheduled intervals and 98.68% with spectacles off fell within 20.83 ms. Both used 2,048 steering birds on an active desktop. In the second visit, 344 of 358 hitches came in a minute and a half. Detail fell to Low and the cap briefly reached 30 fps. System CPU pressure also rose in this stretch. Compare the same sections of both visits before attributing a stall to a reveal.

The [four settings at 4K](studies/fjord/trial/2026-12-27-profiles/README.md) crossed 1,024 and 2,048 steering birds with 30 and 60 fps caps on the same active desktop. With logs in memory, Eco used 6.82 Wh above the graphics board baseline in twenty minutes and Balanced used 13.73 Wh. They presented 99.91% and 98.54% of intervals within their respective allowances. In a separate disk run, 99.96% of intervals fell within budget despite a 13.67-second stall. Compare individual hitches, time beyond the allowance and the log destination alongside the percentage. Power ceilings remain open.

With the [camera fixed at 1080p60](studies/fjord/trial/2026-12-28-fixed/README.md), Balanced and Eco both met the 99% target in twenty-minute visits with spectacles scheduled and switched off. Across the four visits, 32 of 33 hitches fell outside the six half minutes around scheduled events. The longest wait was 186 ms. These were virtual SDR presentations on an active desktop with a discrete GPU. Power was unmeasured.

For offline [Studio previews](studies/fjord/trial/2026-12-28-previews/README.md), changing cameras on a held flight took a median 0.96 s across 32 requests, down from 4.22 s. Peak process memory rose from 940 to 973 MiB. Count time through `shot-ready`, including renderer teardown, and report launch separately.

In [The Last Bird](studies/fjord/trial/2026-12-28-clips/README.md), keeping the flock when a clip finished reduced the median wait for the first still from 44.56 to 1.32 seconds across six offline comparisons. The player kept a median 223 MiB resident after the clip. The cost of recording the film itself was similar.

In the [water study](studies/fjord/trial/2026-12-28-water/README.md), rapid changes in the moving inlet above 30 Hz fell by 71% at 1080p. A second of Crosswind showed a small increase. For a water change, check moving and fixed views before encoding and measure the cost at both 1080p and 4K. The [serial benchmark](studies/fjord/trial/2026-12-28-water/README.md#what-did-it-cost) measures individual completions. Use a live visit to judge pacing.

[Reading the waterline](studies/fjord/trial/2026-12-29-waterline/README.md) tests eleven more moments at both sizes. The moving camera saw less change above 30 Hz in 20 of 22 comparisons. The fixed camera saw more in 21. Check the motion against the original picture and the detail along each crest. A still reflection scores well on a flicker test.

In [Above the water](studies/fjord/trial/2026-12-28-ridge/README.md#frame-cost), the largest rise in median frame time after revising the high cloud and low banks was 1.39 ms on a 1080p descent. The largest revised p99 in the short serial runs was 8.94 ms at the 4K waterfall. Include the climb, the descent and a view inside the cloud when testing a change to high flight.

## Views to exercise

| Layout | Output pixels | What to inspect |
| --- | --- | --- |
| Full HD | 1920 × 1080 | Distant flock reads as birds on the baseline tier |
| QHD | 2560 × 1440 | Stable fine branches, snow and wing edges |
| Ultrawide | 3440 × 1440 | Extra coastline enters both sides of the scene |
| 4K UHD | 3840 × 2160 | Close feathers and ripples hold detail |
| 5K | 5120 × 2880 | Fractional scaling preserves native output detail |
| Super ultrawide | 5120 × 1440 | Long banks cross the frame without edge stretch |
| Dual UHD | 7680 × 2160 | A single wide panel and a pair with a gap both compose well |
| 8K UHD | 7680 × 4320 | Memory stays bounded, individual views can be tiled |
| Triple 4K | 11520 × 2160 combined | One flock, three views, no lost subject at the joins |
| Mixed | Landscape 4K plus portrait 1440 × 2560 | Changing scale, physical size, rotation and refresh |
| Stacked | Two 4K displays, one above the other | Reflection and horizon line up across a horizontal gap |

Test curved and angled layouts with and without bezel compensation. Follow one bird across the boundary at a common timestamp. With calibrated panels its physical size, bearing and speed should be continuous. At different refresh rates allow for the measured presentation-time difference. Check for duplicated birds, missing strips, clipped wings and a jump in exposure. Photograph the joins as well as capturing each rendered view.

In [six physical CrowbarOS visits](studies/fjord/trial/2026-12-29-physical/README.md), the first presented buffer used the logical screen size and the second used native pixels. Check both frames at fractional scale. The 119.991 Hz ultrawide and 59.982 Hz UHD modes ran on separate desktops. Each KVM mirrored the only Wayland output. Confirm the player lists both screens in one session before testing a physical join.

The [slow-motion crossing films](studies/fjord/trial/2026-12-28-join/README.md) reconstruct both halves at their reported presentation times. The outward flight’s widest split lasted 0.242 ms of a 19.133 ms overlap. Compare the duration of the full crossing with the worst individual picture.

At [59.94 and 119.88 Hz](studies/fjord/trial/2026-12-28-fractional/README.md), giving both views the longer request period reduced the mean gap between world times from 8.47 to 4.27 ms in 18 paired virtual flights. Late intervals rose from 196 to 462 across the 36 panels per schedule. One visit accounts for 256 of those 462. Keep the duration of a split, the projected distance and each screen’s pacing separate when assessing the change.

In the [five- and twenty-minute flights](studies/fjord/trial/2026-12-28-sustained/README.md), the mean and p99 gaps fell in all eight paired comparisons. Late intervals fell in seven. Across the two twenty-minute visits per schedule, the mean gap fell from 8.61 to 4.50 ms and the hitch count fell from 1,699 to 379. With the shared period, only one of those two visits met the pacing target on both screens. The longest interval was 157.75 ms. Physical joins remain untested.

With the [portable player at 60 and 120 Hz](studies/fjord/trial/2026-12-28-screens/README.md), both virtual 1080p views met the target in all six five-minute visits. Neither met it in either twenty-minute visit. One long flight ran seven minutes before the first hitch. In the other, 209 of 311 hitches came in the first two minutes. The longest interval across both visits was 250.21 ms.

In [four short comparisons at 60 and 120 Hz](studies/fjord/trial/2026-12-29-join/README.md), moving the next request by up to 0.52 ms after a split redraw shortened the longest stretch with a gap over 8 ms in every pair. The mean gap fell from 3.45 to 2.31 ms. The original player had 139 late intervals, 96 in one visit. The adjusted player had 32. The tracked bird’s outward overlap lasted longer in the filmed example. These are virtual presentations on an active desktop.

A [moving descent across the same two modes](studies/fjord/trial/2026-12-29-moving/README.md) exposed a cost in the revised flight. In six five-minute visits, 3,328 of 4,055 late intervals fell between 2:30 and 3:00. The earlier player had 13 late intervals there. Include the last stretch below the cloud with spectacles on and off. In longer visits, compare hitches with the ten-second system pressure readings before drawing conclusions about a shot.

With [a portrait between two landscapes](studies/fjord/trial/2026-12-28-three/README.md), grouping nearby request periods reduced the mean gap across all three virtual screens in five of six comparisons. The number of late intervals rose from 5,916 to 19,334. The fast portrait held 61.13% of intervals within budget in one moving visit despite presenting 59.9 fps. Keep shared periods limited to pairs.

During the shot, remove and reconnect an output, rotate one, change scale, switch from panorama to independent worlds, mirror and disable an output. Repeat while locking. No old desktop frame may appear. Test host policy with the renderer unavailable.

## Quality profiles

| Profile | Aim |
| --- | --- |
| Eco | Low energy, fewer birds, simpler reflections and steady 30 fps where feasible |
| Balanced | Default. Adapt to measured load, battery and thermals with a 60 fps goal on capable hardware |
| Cinematic | Richer cloud, fog, water and detail at a chosen sustainable cadence |
| Ultra | Largest stable real-time flock and highest useful scene detail |
| Exhibition | Prioritize consistent fidelity through the authored performance and preflight the demanding shots |

Always present at the native output size. Internal resolution may vary. Keep the nearest bird and the silhouette of the formation readable. Budget for all active views together. Reduce expensive reflections, volumetric resolution and distant detail first. Change quality gradually with separate thresholds for decreasing and increasing it. On sustained overload, reduce the population outside the frame, select a cheaper choreography or step down the cadence.

Offer lower caps and high refresh including 120 Hz and above. Frame budgets are 33.33 ms at 30 fps, 16.67 ms at 60 fps and 8.33 ms at 120 fps. A 60 Hz panel must never dictate the simulation speed of a 144 Hz neighbour.

## Power and comfort

The [29 December AC trial](studies/fjord/trial/2026-12-29-power/README.md) compares Eco and Balanced against a static desktop on two systems with virtual 1080p outputs. The component readings exclude panel draw. Whole-system power and a [real battery transition](studies/fjord/trial/2026-12-29-power/README.md#studio-on-changing-power) remain unmeasured. In the [virtual display sleep check](studies/fjord/trial/2026-12-29-power/README.md#when-both-outputs-went-dark), both outputs went 2.2 seconds without a submission. Simulation ticks and CPU wakeups still need independent counts.

- Measure the static-desktop baseline and the incremental power of each profile on the same display settings. Report average watts and energy over the run, the measurement method and whether the panel is included. Mark unavailable sensors explicitly.
- Compare AC and battery, cold start and sustained use. Base per-device power ceilings on sustained measurements for each power source. Prefer Eco on battery and back off before sustained throttling. Honour the desktop’s request to blank even mid-event.
- With every output asleep, require zero frame submissions, zero simulation ticks and zero player CPU wakeups. Check each separately. Stop sound. Confirm that a locked or crashed session still follows the normal sleep schedule.
- Use HDR only when the full presentation path supports it. Check mixed HDR and SDR with a common exposure and output-specific mapping. Check SDR shadow separation, banding and highlights on their own merits.
- For OLED, limit persistent bright regions, vary composition gently and offer a lower luminance ceiling. With a fixed camera, vary the light or select a dimmer scene. Honour reduced motion, brightness limits, speed controls, disabled flashes and individual effect exclusions in all modes.

## Repeatable run

1. Record build, content hashes, seed, scene time, graphics API, GPU class, driver, mode, scale, colour path, frame cap, quality and power policy. Keep personal device names, serials and locations out of public evidence.
2. Use the same opening, a dense bank, an intimate pass and the three Fjord events in each candidate. Measure cold load separately. Warm for one minute and record three five-minute runs plus a twenty-minute thermal run on finalists.
3. Begin at 1080p on integrated graphics and 4K on discrete graphics. Test a 100,000-bird simulation on capable hardware. Log the simulated count separately from the visible count. Repeat on wide and mixed outputs. Mark untested combinations.
4. Report median, p95 and p99 presentation intervals per panel, missed deadlines, CPU and GPU time, peak memory, power and any quality changes. Averages alone hide stutters. Separate an uncapped performance run from the actual capped viewing run.
5. As an initial trial threshold, aim for 99% of intervals within 1.25 times the selected budget after warmup. Report severe hitches individually. Compare a locked-off capture and a moving sequence for shimmer, clipping, popping, seam errors and silhouette loss. Reject a smooth result that loses the flock.
6. Publish the measured trade-offs and select supported quality levels only after review. Retain the reference captures and raw timing records with their build identifiers.

Use the portable [visit report](studies/fjord/trial/README.md#review-repeated-visits) to check each screen and each repeat against the original cap or refresh rate, whichever is lower. Count intervals between presented pictures. Leave ten-second setup checks out of the tally and check hitches separately with `--hitches`.
