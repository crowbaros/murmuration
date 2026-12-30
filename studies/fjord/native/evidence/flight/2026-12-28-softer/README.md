# Light through the flock · 28 December 2026 UTC

In **The Eclipse**, follow the reflection below the Moon as the flock gathers. The softer version gives the shadow more time to cross the water. In **The Passage**, watch the strip of light between the cliffs. The gap still opens at the same instant.

Each film runs for ten seconds, starting five seconds into its scene. The cameras share the same opening. Choose a film or open the adjacent scene file in [Studio](../../../../../../studio/README.md#limit-highlights) for the full flight.

| Flight | Original light | Softer light |
| --- | --- | --- |
| The Eclipse from shore | [Film](eclipse-original-shore.mp4) · [Scene](eclipse-original-shore.json) | [Film](eclipse-soft-shore.mp4) · [Scene](eclipse-soft-shore.json) |
| The Eclipse in flight | [Film](eclipse-original-moving.mp4) · [Scene](eclipse-original-moving.json) | [Film](eclipse-soft-moving.mp4) · [Scene](eclipse-soft-moving.json) |
| The Passage from shore | [Film](passage-original-shore.mp4) · [Scene](passage-original-shore.json) | [Film](passage-soft-shore.mp4) · [Scene](passage-soft-shore.json) |
| The Passage in flight | [Film](passage-original-moving.mp4) · [Scene](passage-original-moving.json) | [Film](passage-soft-moving.mp4) · [Scene](passage-soft-moving.json) |

Try **Limit… → Soften light changes** beside **Dim light**. A saved comfort setting can keep the softer choice on when you open a scene. The separate highlight control lowers the brightest colours in the whole picture. Both treatments here leave that control at 100%. Wings still cross bright sky. These comparisons cannot establish flash safety or the brightness of a display.

| Original | Softer |
| --- | --- |
| [![The spiral beside the Moon](../../../../../../studio/scenes/eclipse.jpg)](../../../../../../studio/scenes/eclipse.jpg) | [![The same spiral in a longer shadow](../../../../../../studio/scenes/eclipse-soft.jpg)](../../../../../../studio/scenes/eclipse-soft.jpg) |
| [![The flock opens above the water](../../../../../../studio/scenes/passage.jpg)](../../../../../../studio/scenes/passage.jpg) | [![The same opening in softer sunlight](../../../../../../studio/scenes/passage-soft.jpg)](../../../../../../studio/scenes/passage-soft.jpg) |

## What changed

These are **offline SDR renders** with the [standalone player](../../pair/2026-12-28-light.json) on a GeForce RTX 4090 with Vulkan driver 620.85.02. The [lighting adjustment](../../../../../../engine/src/soft_light.rs) changes the shadow and shafts of light before the view splits across screens. The darkest shade at totality remains. In daylight the shaft through The Passage loses half its strength. The adjustment fades through twilight.

The table gives the largest absolute change in average relative luminance across the whole image over any one second. Each row uses two twenty-second captures at 960 × 540 and 30 fps, before video compression. We linearized each sRGB channel and used Rec. 709 weights on a scale from 0 to 1. The [full readings](changes.csv) include the peak change between adjacent pictures, the largest change in any quadrant and luma measured directly in 8-bit code values.

| Flight | Camera | Original | Softer |
| --- | --- | ---: | ---: |
| The Eclipse, directed | Shore | 0.004803 | 0.002167 |
| | Moving | 0.008123 | 0.004342 |
| The Eclipse, scheduled | Shore | 0.005460 | 0.002030 |
| | Moving | 0.009255 | 0.003982 |
| The Passage, directed in daylight | Shore | 0.011635 | 0.009568 |
| | Moving | 0.015238 | 0.011756 |
| The Passage, scheduled by moonlight | Shore | 0.001241 | 0.001241 |
| | Moving | 0.001534 | 0.001534 |

The moonlit flight begins 47 seconds into Long evening. Its two shore captures gave the same readings to nine decimal places but different hashes. In a separate [simultaneous comparison](moonlight.csv), all 1,200 pictures from the two cameras matched both a repeat and the softer treatment byte for byte.

Across all eight views with the original lighting, the [exact comparison](defaults.csv) reported differences and exited with status 1. Of 4,800 pictures per player, a repeat of this build differed in 47 pictures at 88 pixels in total. The earlier standalone player (`a05f9656414d2afc7212edadeb1bbaf4e70dbbe6`) differed in 28 pictures at 54 pixels. The maximum was one level in an 8-bit channel. Alpha always matched. A separate [check of 16 directions](older.csv) at seven instants with Dim light on and off matched the earlier player at all 224 instants and passed the [61% highlight test](../../../../trial/check_highlights.py).

## Across a join

We compared [144 pictures](panels.csv) with the same view split at column 417 of 960. The two panels together differed from the single canvas at 88 pixels across 24 pictures. The largest difference was 41 levels at (421, 336), counting from zero at the top left. It occurs at 28 world seconds in the winter crop of The Passage, with 160% zoom, 47% across, 33% down, 50% speed and a 61% highlight limit.

That picture had the same 13 differing pixels with both light settings and the earlier player. Within the central 16 columns, two of 8,640 pixels differed by over five levels. The mean of the largest channel difference per pixel there was 0.00544. All views passed the [strip and edge checks](../../../../trial/crossing.py). This tests projection on one GPU. A physical seam and the timing between displays need separate observation.

## Repeat

Use the [measurement commands](../../../../trial/README.md#measure-changes-in-light) and the two builds above. The earlier executable had SHA-256 `f5bd4099ae68e73a4d731031fc4feed0e86c664ff1f504fe3d77c0c7fcba3ffe`. Both players used the same pack. From the trial directory also run `python3 -B check_highlights.py "$PLAYER" "$EARLIER" "$PACK" > "$RUN/older.csv"`.

For the films, copy the eight JSON files into a new directory outside Git. With absolute paths for `PLAYER` and `PACK`, run there in Bash with FFmpeg and libx264.

```bash
set -euo pipefail
for scene in {eclipse,passage}-{original,soft}-{shore,moving}.json; do
    name=${scene%.json}
    "$PLAYER" record --pack "$PACK" --replay "$scene" --size 1920x1080 \
        --fps 30 --frames 600 --mp4 "$name-full.mp4"
    ffmpeg -nostdin -n -xerror -v error -threads 3 -filter_threads 1 \
        -i "$name-full.mp4" -map 0:v:0 -ss 5 -frames:v 300 \
        -vf scale=768:432:flags=lanczos -c:v libx264 -threads 4 -crf 22 \
        -preset slow -map_metadata -1 -an -movflags +faststart "$name.mp4"
done
```

Each [review file](video.csv) has 300 distinct luma pictures on a 30 fps grid. For each decoded frame we measured the mean Y′ in each quadrant with limited range 16–235 expanded to 0–255. The shorter interval, resampling and two H.264 encodes change these readings. At frames 0, 87, 150, 216 and 299 each film was closer in mean absolute luma difference to the corresponding scaled source picture than to either neighbour.

## Credits

*The Fjord — Light through the flock*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [Fjord credits](../../../../../../engine/README.md#credits), [landscape and lunar sources](../../../../FLIGHT.md#credits) and [Studio illustrations](../../../../../../studio/scenes/README.md#artwork-and-sources) apply. OpenAI GPT-6.3-astra in Codex directed the existing assets with the two lighting treatments and compared renders using NumPy. FFmpeg with libx264 encoded the silent BT.709 films and made the shorter review copies. The full-size masters stay outside Git. [Checksums](SHA256SUMS) cover the films, scenes and six tables.
