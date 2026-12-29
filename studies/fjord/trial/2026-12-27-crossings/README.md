# Across the light · 27 December 2026 UTC

At 17:40 the [moving view](crossing-moving.mp4) follows a crow in profile. A bank pours through the brighter sky behind it. Watch the same seconds [from shore](crossing-shore.mp4). The birds now fit between the near headland and the mountain. Look for the waterfall through the mist on the right. Spectacles are off in both recordings.

## Five crossings

In the [four full films](../README.md#watch-twenty-minutes-from-either-camera), press **B** for the next crossing or **Shift+B** for the previous one. Start paused and go back once for the flight above. **C** changes the camera and **S** changes the flight. The same stop can be very quiet on the other side of the cut.

| Time | Camera | Flight | Look for |
| --- | --- | --- | --- |
| 00:56.0 | Moving | Scheduled | Dark wings crossing the Moon during The Passage |
| 07:40.5 | Shore | Scheduled | The nearer birds at the edge of The Stillness |
| 13:37.0 | Moving | Scheduled | The near wing rising as the Witness leaves the rock |
| 15:45.3 | Moving | Either | A close pass against the open sky |
| 17:40.3 | Moving | Either | Many small silhouettes behind a single gliding bird |

At 00:56, 153 of 14,400 sampled positions in the moving picture changed by at least 22 luma codes and returned across that threshold one frame later. Of those, 142 were darker than both neighbours. At 13:37 the wing made a larger, slower change. Across a fifth of a second either side, 672 positions went dark and back. A passing wing and a change of exposure can both register in this test.

## Repeated changes

We looked separately for places where the light changed back and forth several times in a second. Both moving views peaked in the same second, ending at 17:40.8. From shore, the busiest second was during The Passage, ending at 00:59.2. With the camera fixed and spectacles off, no position met the repetition threshold.

| Camera | Flight | Most positions changing repeatedly in one second | Largest single step of picture mean |
| --- | --- | ---: | ---: |
| Moving | Scheduled | 748 (5.19%) | 1.195 codes |
| Moving | Natural | 758 (5.26%) | 0.631 codes |
| Shore | Scheduled | 330 (2.29%) | 0.359 codes |
| Shore | Natural | 0 | 0.094 codes |

If you want to keep the flock and reduce the movement in the picture, try [Fixed camera](../../../../studio/README.md#frame-a-fixed-view) before removing individual spectacles. For the [light that stays in one place](../2026-12-27-quiet/README.md#light-in-one-place), try a lower [highlight limit](../../../../studio/README.md#limit-highlights).

These measurements locate passages for visual review. They cannot establish flash safety, panel luminance, viewer comfort or real-time performance. The reduction can hide small changes and includes motion, defocus and compression. A position counts even when its changes occur at different times from those of its neighbours.

## Repeat

Use Python 3.11+, NumPy, FFmpeg and ffprobe. Run from this directory with all four original films together and a new output directory. The optional [viewer comparison](../check_viewer.py) uses mpv with Lua and software decoding, with no display or sound.

```sh
python3 -B ../light_changes.py "$FILMS" "$RESULT"
cmp changes.csv "$RESULT/changes.csv"
cmp areas.csv "$RESULT/areas.csv"
python3 -BS ../check_viewer.py "$FILMS"
sha256sum --check --strict SHA256SUMS
```

The [analysis](../light_changes.py) checks the four chaptered 1920 × 1080 films at 30 fps. Their hashes match the [earlier study](../2026-12-27-quiet/light.csv). FFmpeg 9.1 reduced all 144,000 pictures to 160 × 90 by area, retaining the 8-bit limited-range BT.709 luma plane. All differences use signed arithmetic. The 22-code threshold is about a tenth of the nominal 219-code span. Frame numbers start at zero. Ties favour the earlier picture and empty frame fields indicate a zero count.

- [Brief changes](areas.csv) compare a position with itself 1, 3, 6 or 12 pictures before and after. It must be at least 22 codes brighter or darker than both. Each column pair gives the largest count and its centre frame. The combined count uses both signs on one frame.
- [Repeated changes](changes.csv) start at the first picture. Count a rise of 22 from a low point, then a fall of 22 from the subsequent peak, or the reverse. Keep updating the extreme until the direction changes. For each rolling window of 30 steps, count positions with at least six such alternating changes confirmed in that window. A starting extreme may precede the window. The final column gives the largest count. The mean step uses all 35,999 successive pairs in each film, including the ends.

Both viewer switches matched independent decodes at twenty instants in the full films and five in the excerpts. The quiet and busy stops matched in both directions through both wraps. The [viewer](../review_visit.lua) uses frame 13,816 for the second crossing and the exact tenth of a second shown for the others.

## Credits

*The Fjord — Across the light*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [original films and notices](../../native/evidence/flight/2026-12-27-evening/README.md#credits). OpenAI GPT-6.3-astra in Codex measured the existing offline films and selected the stops. FFmpeg 9.1 and libx264 encoded the [review excerpts](SHA256SUMS) from 17:36 with Lanczos reduction, CRF 23 and the slow preset. Each silent SDR BT.709 clip has 270 distinct 960 × 540 pictures and the original framing.
