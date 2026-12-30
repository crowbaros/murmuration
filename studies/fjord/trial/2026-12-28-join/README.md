# A wing across two screens · 28 December 2026 UTC

Follow one bird [out over the water](out.mp4) and [back to shore](back.mp4). Start with the upper middle picture. Watch a full second of flight in sixteen seconds, then pause eight seconds in. Look halfway across the lower middle picture. A thin gap opens between two wings on the way out. On the way back there is still a bird at the join even when neither panel holds its centre.

Each film reconstructs the pictures reported by **two virtual Wayland outputs**. The outside columns show the whole strip at the left and right screen’s respective times. The middle column puts the two halves together. The lower row magnifies the central 64 × 36 pixels of each strip six times. The camera stays still. Use the [original uncompressed crops](../2026-12-27-join/README.md#watch-the-join) to distinguish fine edges from compression.

```sh
mpv --pause --start=8 out.mp4
mpv --pause --start=8 back.mp4
```

Step with **,** and **.** on either side of the crossing. Playback can skip very short pictures even at this speed. Seeking to eight seconds in mpv landed on the widest separation in both films.

## How long did the split last?

| Flight | Centre | Total time on both or neither | Widest split | Time at that split | Frame at 8 s | Pictures |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Out](out.csv) | Both | 19.132758 ms | 1.356 px | 0.241608 ms | 59 | 118 |
| [Back](back.csv) | Neither | 0.167425 ms | 1.032 px | 0.167425 ms | 60 | 121 |

Read the durations in real time. On the outward flight the left panel advanced first after frame 59. Both views still included the projected centre for another 18.891150 ms, now less than half a pixel apart. On the way back a single brief pair of views missed the centre. Wing and body pixels can cross the join independently of the centre. These films cannot tell us which differences a person would notice on physical screens.

The tables count from frame zero. Each row starts at a change on either panel or at the start of the excerpt. The first two time columns are relative nanoseconds and duration in nanoseconds. The next two are the slowed MP4 timestamp and duration in microseconds. For each panel the table gives world seconds and the projected bird centre in the 3840 × 1080 panorama. The join is at x = 1920.

## Source and checks

We chose the widest projected split in each direction from the [28 two-panel visits](../2026-12-27-join/crossings.csv). Both are the unmodified sample player. Out is visit 4 of the first series. Back is visit 10 of the second. The [measurements](../2026-12-27-join/README.md#repeat-the-check) used a GeForce RTX 4090 with Vulkan under headless Sway, 60 Hz left and 120 Hz right, both at 1920 × 1080 in SDR. No new live timing was taken for these films. Physical scanout, perception and bezel effects remain open.

Use [motion replay](../README.md#watch-a-crossing-in-slow-motion) with the original local logs, [sample executable](../2026-12-27-join/builds.csv) and matching pack. A new measurement supplies different timings. The replay follows steering bird 1026 from the first submitted picture, through the same wind and steering steps. It draws the views at each requested instant with the native player. Comparing synchronised tiles with the central 128 columns of the whole canvas before combining views gave a peak difference of one RGB level across 156 poses in the first visit and 148 in the second, counting both directions per visit.

Every decoded timestamp and duration matched its table. Both clocks reach exactly 16 seconds. At the selected frame we compared the BT.709 decode with the three earlier PNGs and their enlarged details. The mean absolute RGB difference was 1.68 levels out of 255 outwards and 1.62 on return. The films use lossy compression.

*The Fjord — A wing across two screens*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../engine/README.md#credits) and [asset notices](../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex reconstructed and cropped the original flight with the native renderer and NumPy. FFmpeg 9.1 with libx264 encoded the silent 1152 × 432 variable-rate films. No interpolation. [Checksums](SHA256SUMS) cover the two films and their timing tables.
