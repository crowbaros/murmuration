# Display and power targets

The owner [accepted The Fjord](ROADMAP.md#iii--create) for Phase III. Use the [Fjord v1 defaults](#fjord-v1-defaults) to repeat a flight. Report output resolution, internal render scale, bird count and sustained frame pacing together.

## Phase III hardware record

**29 December 2026.** The RTX 4090 timed flights used Vulkan driver 620.85.02 and a Ryzen 9 5950X on an active Linux desktop with virtual SDR outputs at scale 1. The Mesa visits used RADV 26.2.8 on two CrowbarOS desktops. The timestamps measure compositor presentations. Each dated study identifies the player and pack it tested. These runs predate the release archives.

After a minute of warmup, the [target](#repeatable-run) is at least 99% of intervals on **each** output within 1.25 times the requested frame period. That allows 41.67 ms at 30 fps and 20.83 ms at 60 fps. A hitch exceeds two periods. The timed flights lasted twenty minutes unless marked otherwise.

| Hardware or test | Conditions and dated evidence | Observed result or limit |
| --- | --- | --- |
| Integrated GPU (iGPU) | [29 Dec Mesa visits](studies/fjord/trial/2026-12-29-mesa/README.md), 1080p Eco and Balanced | 18.38–19.26 fps at Low detail, missing the target in all four visits. Readability and a target-meeting setting remain open. |
| Lower-power discrete GPU | 1080p Eco and Balanced | No lower-power discrete result yet. |
| RTX 4090 · one virtual 1080p60 output | [27–28 Dec · fixed camera](studies/fjord/trial/2026-12-28-fixed/README.md), both profiles, spectacles scheduled and off | All four visits held Full detail and met the target. The longest interval was 186.34 ms. Power was unmeasured. |
| RTX 4090 · one virtual 4K60 output | [27 Dec · moving camera](studies/fjord/trial/2026-12-27-profiles/README.md#twenty-minutes-with-each-setting), scheduled, Eco at Full detail | 30.00 fps, 99.91% within budget, p99 36.74 ms, 0 hitches. Extra board draw 20.46 W (6.82 Wh). |
| RTX 4090 · one virtual 4K60 output | [27 Dec · moving camera](studies/fjord/trial/2026-12-27-profiles/README.md#twenty-minutes-with-each-setting), scheduled, Balanced at Full detail | 58.17 fps, 98.54% within budget, p99 23.18 ms, 217 hitches. Extra board draw 41.18 W (13.73 Wh). |
| RTX 4090 · two virtual 1080p outputs at 60 and 120 Hz | [28 Dec · fixed](studies/fjord/trial/2026-12-28-screens/README.md), Balanced, spectacles off | Both outputs met the target in 6 of 6 five-minute visits. Both missed in each of two twenty-minute visits. Longest interval 250.21 ms. |
| RTX 4090 · two virtual 1080p outputs at 60 and 120 Hz | [29 Dec · moving](studies/fjord/trial/2026-12-29-moving/README.md#how-did-the-two-screens-move), revised player, Balanced | Scheduled and spectacles-off visits both missed the target on both outputs. Across the two visits there were 9,256 late intervals and 494 hitches. |
| Mesa RX 9060 XT · one virtual 1080p60 output | [29 Dec · Mesa visits](studies/fjord/trial/2026-12-29-mesa/README.md) | Full detail met the target in all four visits. |
| AC and quiet desktop | [29 Dec · power evidence](studies/fjord/trial/2026-12-29-power/README.md) | Component AC baselines recorded on two systems. Panel draw and whole-system ceilings remain open. |
| Battery and AC transitions | [27 Dec · simulated supply changes](studies/fjord/native/evidence/pair/2026-12-27-clock-void.md#live-checks) | The cap followed 60 → 30 → 60 fps with 2,048 steering birds. Real unplug and reconnect, battery drain and a battery power ceiling remain untested. |
| Physical displays | [29 Dec · physical checks](studies/fjord/trial/2026-12-29-physical/README.md) | Six short single-output visits recorded. Physical pair joins, reconnect and sustained pacing remain open. No HDR or mixed HDR/SDR result. |
| CrowbarOS idle lifecycle | [29 Dec · disposable VM](studies/fjord/native/evidence/desktop/2026-12-29-vm/README.md) | Base and a pre-#49 candidate covered idle, lock, suspend and faults. Virtio display resume failed in the control, physical display power and v1 lifecycle remain untested. |

The 4K rows use the [in-memory presentation log](studies/fjord/trial/2026-12-27-profiles/live.csv) and [board samples](studies/fjord/trial/2026-12-27-profiles/resources.csv). The trial sampled `nvidia-smi` once per second and subtracted the mean draw over the minute before launch with the virtual output black. The sensor includes other graphics clients and excludes the CPU and panels. These readings cannot predict battery life. See the [checksums](studies/fjord/trial/2026-12-27-profiles/SHA256SUMS) and [method](studies/fjord/trial/2026-12-27-profiles/README.md#what-was-measured).

## Phase II baseline and Phase III defaults

The [Phase II baseline](studies/fjord/trial/2026-12-15/README.md) and [follow-up measurements](studies/fjord/trial/2026-12-16/README.md) used the native Rust + `wgpu` trial player on one GeForce RTX 4090-class GPU on an active desktop with virtual Sway 1.12 Wayland outputs in SDR. At 4K60 over twenty minutes it presented `59.92 fps` with `0` discards, `414 MiB` peak RSS and `44.55 W` mean GPU board draw above idle. Across two 4K outputs for twenty minutes it held full detail at `59.99 / 59.98 fps` (`28.47 Wh` above idle at 60 fps vs. `13.30 Wh` at 30 fps). Dropping a 4K bank from 60 to 30 fps cut mean incremental GPU board draw from `54.30 W` to `24.07 W`.

### Fjord v1 defaults

For each silent [desktop visit](studies/fjord/native/README.md#desktop-idle-session-v1) the host selects one profile. The cap is an upper bound. [Steering birds](studies/fjord/native/README.md#a-steering-flock) join the authored flights.

| Profile | Default use | Frame cap | Additional steering birds |
| --- | --- | ---: | ---: |
| Balanced | AC | 60 fps | 2,048 |
| Eco | Battery or lower power on AC | 30 fps | 1,024 |

Standalone Studio defaults to [Automatic](studies/fjord/native/README.md#follow-power). It requests 60 fps and limits playback to 30 fps until the first power reading and while a system battery discharges. When discharge stops, the requested cap returns. The selected flock stays the same. Manual Eco and Balanced use their own caps. Refresh and adaptive limits still apply.

[Adaptive detail](studies/fjord/native/README.md#background-detail) starts at Full. Medium increases the cloud sampling stride and reduces reflection dimensions to 75%. Low increases the stride again, halves reflection dimensions, scales the distant buffer to 80% per axis and uses one foreground sample. Under sustained load at Low, a 60 fps visit can drop to 30 fps. Restore cadence before detail. Check that the Witness and formation silhouettes remain readable.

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

The [follow-up at 2:30–3:00](studies/fjord/trial/2026-12-29-descent/README.md) traced the recurring cost to the high cloud pass (`uShelf`). After the ridge disappeared, rays still sampled cloud behind the coast. Each submission drew the whole cloud even when only one panel was ready. In serial tests from 2:40 on two 1080p views, changing only the cloud shader to stop at visible surfaces cut median pass time from 9.45 to 3.36 ms at Full detail. At 2:48 the eased mountain exit left a 0.012 ms clear. Keep the weather-aligned samples, the 11% to 5% fade and the separate [Low foreground check](studies/fjord/trial/2026-12-29-descent/README.md#what-changed-in-the-picture).

These matched short visits compare the previous study’s revised player with `1772bfb` on two adjacent virtual SDR outputs at 60 and 120 Hz, capped at 60 fps with 2,048 steering birds. Counts combine both panels for the same thirty world seconds on an active RTX 4090 desktop.

| Each output | Spectacles | Late / presented intervals before | After | Hitches before → after |
| --- | --- | ---: | ---: | ---: |
| 1080p | Scheduled | 581 / 3,229 | 4 / 3,596 | 33 → 0 |
| 1080p | Off | 515 / 3,278 | 2 / 3,600 | 30 → 0 |
| 4K | Scheduled | 156 / 3,522 | 0 / 3,600 | 3 → 0 |
| 4K | Off | 292 / 3,478 | 83 / 3,553 | 0 → 3 |

The new player stayed at Full throughout these windows. Repeating the original 1080p launch and warmup with `--diagnostics` gave 0 / 3,600 late intervals with spectacles scheduled and 2 / 3,598 with them off. Neither visit hitched in the descent. At 4K with spectacles off, both panels missed the 99% target and p99 worsened. A separate instrumented visit also caught a long wait while polling. Sustained pacing and physical scanout remain open.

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
