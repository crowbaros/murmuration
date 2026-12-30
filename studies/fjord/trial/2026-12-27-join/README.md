# One bird out and back · 27 December 2026 UTC

**Keep the current Wayland schedule.** Both experiments let the two panels hold the same pose for more of a visit. The first also produced the longest stall. The second kept a steadier cadence under a different load, but the median outgoing crossing took longer to agree. Neither establishes an improvement on physical displays. These experiments stay outside the player.

## Watch the join

Follow steering bird 1026 through the middle of each strip. The left and right references each show a single instant across the full frame. The middle strip combines the left half at the left display’s instant with the right half at the right display’s instant. Open the images at their original size. Look at the bodies by the two middle columns, then at the angle of the nearest wings.

| Crossing | Left instant | As held | Right instant |
| --- | --- | --- | --- |
| Out over the water | [![The climbing bank at the left instant](out-left.png)](out-left.png) | [![Two held views on the outward crossing](out-held.png)](out-held.png) | [![The climbing bank at the right instant](out-right.png)](out-right.png) |
| Back towards shore | [![The returning flock at the left instant](back-left.png)](back-left.png) | [![Two held views on the return](back-held.png)](back-held.png) | [![The returning flock at the right instant](back-right.png)](back-right.png) |

These are the largest projected splits in each direction across the 28 two-panel visits. Both came from the unmodified player with 60 Hz on the left and 120 Hz on the right.

- **Out** — Visit 4 in the first series. The centre appeared on both panels for 19.133 ms. The largest separation was 1.356 pixels between poses 25.617 ms apart in the world. At that instant the centre was 0.920 pixels to the left of the join in one view and 0.321 pixels to the right in the other.
- **Back** — Visit 10 in the second series. Neither panel held the centre for 0.167 ms. The largest split was 1.032 pixels between poses 24.213 ms apart.

The wings can straddle the boundary even when the centre falls on neither panel. The [reconstructed strips](strips.csv) cover both directions in nine selected visits. For each pose, rendering two synchronised crops gave identical RGB in the central 128 columns of the whole picture. Hiding only this bird at draw time changed 5–14 pixels by more than five RGB levels within the central 24 × 24 pixels of each held strip. The bird contributes to the picture. These checks cannot establish whether a viewer would notice the difference.

## Timing

The [first series](visit.patch) sampled the world once on the slower view’s turn, requested the faster view half a period later and let it use that sample once if less than seven eighths of a period had passed. The second view still rendered the scene. The [second series](prefetch.patch) prepared both offscreen views together and requested the faster one three quarters of a period later. Its surface was acquired on its own redraw. A prepared image expired after one period. The second patch preserves an outdated comment saying “half”. Its measured code uses `self.period * 3 / 4`.

Both experiments require exactly two configured, visible, recently active panels at 60 and 120 Hz, a 60 fps cap and an unpaused flight. Each series alternated the control and candidate across three paired repeats in each orientation. Read the six mixed-rate visits on each row against the control in the **same series**. The order column in the [panel readings](panels.csv) gives the actual launch order within each series.

| Series and player | Same world time | Mean gap | p99 gap | Median out | Median back | Longest interval | Late | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First · sample | 60.18% | 4.75 ms | 16.86 ms | 8.19 ms | 6.52 ms | 68.52 ms | 192 | 6 |
| First · visit | 83.92% | 2.71 ms | 18.13 ms | 2.58 ms | 2.75 ms | 85.72 ms | 25 | 4 |
| Second · sample | 64.72% | 4.14 ms | 16.78 ms | 0.38 ms | 2.37 ms | 37.28 ms | 79 | 1 |
| Second · prefetch | 79.86% | 3.36 ms | 16.90 ms | 2.35 ms | 2.44 ms | 23.25 ms | 10 | 0 |

[Pose separation](separation.csv) weights each gap by the time the two pictures were held together. The first three columns average the per-visit statistics equally. Out and back give the median duration of a duplicated or missing projected centre in the [crossings](crossings.csv). The final three columns combine both panels. Late counts presentation intervals longer than 1.25 times the 16.667 ms frame budget. [Hitches](hitches.csv) are the subset longer than twice the budget. No measured pictures were discarded.

Over all 60 panel readings the world advanced between 0.99950 and 1.00026 seconds per second. The number of steps outside half to one and a half nominal world frames fell from 69 to 9 in the first mixed-rate set and from 21 to zero in the second. In the first experiment only six of 17,083 panel presentations shared a submission. In the second all 17,241 did. A shared submission still leaves the compositor free to present at different instants.

The first series also included four single-screen visits and four matched 60/60 visits. Neither control layout activates the experiment. The single views averaged 58.80–59.23 fps. The matched views averaged 57.32–59.09 fps with the same pose visible across both panels for 34.70–59.79% of each visit. Load varied enough that the mixed results warrant longer repeats on physical equipment.

## Repeat the check

This was an active Linux desktop, GeForce RTX 4090, driver 620.85.02, Vulkan, private headless Sway 1.12, SDR, 1920 × 1080 per output at scale one with no rotation. The compositor returned zero refresh predictions and presentation flags. There was no physical scanout, bezel, HDR or power measurement. Each visit warmed up for three seconds and measured 24 seconds with adaptive detail, which stayed at Full. Both directions used a fixed camera, 2,048 steering birds, seed 9801, moment 383600, Clearing and no spectacles.

1. Use source revision `31bf95c7577131f3da2a939d22f7738f7f14af62` for each [standalone player](../../../../engine/README.md#build). The measured builds used Rust 1.99.1 for x86_64-unknown-linux-gnu, the locked dependencies and the [review build path mapping](../../../../engine/README.md#waterfall-review-builds). Use pack SHA-256 `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a`.
2. Build `sample` unchanged. Apply only [visit.patch](visit.patch) or only [prefetch.patch](prefetch.patch) with `git apply` at that revision for each experimental build. [Build digests](builds.csv) identify the tested executables and both relevant source files. The patches are evidence for these trials. Neither has been through the desktop lifecycle checks needed for release.
3. Use the [return crossing harness](../README.md#a-steering-bird-on-the-way-back) from revision `fa30ed5` or its equivalent with the measured players. Do the live visits before the offline surveys. The first series used the same flight and timing through the earlier measurement wrapper. The harness replayed the logs of both sets and checked that the world clock advanced in order without exceeding the steering catch-up limit.
4. Use `--replay --strips` on a measured two-panel visit with its matching binary and pack. To check visibility, apply [omit.patch](omit.patch) alone to the original source. It zeros the visibility bytes for bird 1026 after steering. Use that extra build only for the offline `record` call with the same exposure times and crops. Compare the resulting left, right and held images against the originals. The timing logs and temporary redraws stay outside the repository.

## Credits

*The Fjord — One bird out and back*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [Fjord production credits](../../../../engine/README.md#credits) and [scene and Moon notices](../../FLIGHT.md#credits) apply. OpenAI GPT-6.3-astra in Codex prepared the measurement variants and used the native renderer, NumPy and Pillow for the six 384 × 216 offline crops and half-frame joins. No overlays or rescaling. [Checksums](SHA256SUMS) cover the images, readings and patches.
