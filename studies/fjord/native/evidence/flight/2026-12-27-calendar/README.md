# The Moon over the falls · 27 December 2026 UTC

Watch [March Moon](moon-moving.mp4). Six seconds in, the leading birds cross the bright edge of the Moon. [Stay on the shore](moon-shore.mp4) to see how the turn began over the inlet.

In [Low sun](spruce-moving.mp4) two birds rise through a break in the trees. [The same twelve seconds from shore](spruce-shore.mp4) show the wind dividing the flock above a reflection. Both flights run at normal speed with spectacles off.

## Fly the scene

Open a scene in [Studio](../../../../../../studio/README.md#choose-a-sky) with **Ctrl+O**. Choose **Watch** for the moving camera. Switch on **Fixed camera** before watching to stay by the water. For a still at the crossing, open March Moon and press **Ctrl+S** at an offset of **6.2** world seconds. The recordings start at launch.

| Scene | UTC opening | World seconds | Look for |
| --- | --- | ---: | --- |
| [March Moon](March-Moon.json) | 4 March 2026, 05:35 | 5376900 | A column of distant birds against the Moon |
| [Low sun](Low-sun.json) | 2 March 2026, 16:50 | 5244600 | Primaries opening between the spruces at 00:02 |
| [June morning](June-morning.json) | 8 June 2026, 10:05 | 13687500 | [A pale half Moon](June-morning.webp) above the left headland |
| [Across the Sun](Across-the-sun.json) | 23 September 2090, 17:05 | 2042643900 | [A sliver of sunlight](Across-the-sun.webp) just above the right ridge |

All four use the fictional inlet, Fair weather, seed 9801 and 2,048 steering birds. The two stills use the fixed camera. The last scene illustrates the [sky model](../../../../../../engine/README.md#how-the-sky-is-calculated). Its date is an example for the artwork. Earth’s rotation decades ahead is uncertain.

[Last light](Last-light.json) repeats the [earlier launch](../2026-12-27-last-light/README.md) with the current flight digest. It uses the original light and Clearing weather. Keep the [standalone build record](../../pair/2026-12-27-calendar.json) with these five openings. A player with a different flight digest will reject them. To recreate an opening with a later build, enter the UTC date in Studio and use the settings above.

## What was checked

The four silent films are **offline Vulkan renders** in SDR. The two March Moon films each contain 480 distinct frames over 16 seconds, the two Low sun films 360 over 12 seconds. The full-size captures at 1920 × 1080 and review copies at 960 × 540 each decoded at 30 fps, H.264, limited-range BT.709. The compressed copies lose some small wings. Both stills here retain 1920 × 1080. None of these captures measures real-time pacing.

The [independent sky check](../../../../trial/check_calendar.py) compared the actual JavaScript against PyEphem 4.2.1 at 2,548 synthetic dates and positions from 2000 through 2099, without refraction. Values are absolute differences. The angular comparisons use directions at sea level. Most samples have no solar overlap.

| Quantity | Median | Largest |
| --- | ---: | ---: |
| Sun direction | 0.002738° | 0.010042° |
| Moon direction | 0.002885° | 0.014067° |
| Solar radius | 0.000111° | 0.000141° |
| Lunar radius | 0.000385° | 0.000608° |
| Illuminated lunar fraction, percentage points | 0.001983 | 0.014980 |
| Fraction of the Sun covered, percentage points | 0 | 1.391112 |

Two adjacent 1280 × 720 renders and a single 2560 × 720 render differed by at most one RGB level in both camera modes at all four dates and at world seconds 1975800 and 30234900. These checks use one world instant per picture. They exclude display timing.

With the calendar off, 50 uncompressed 960 × 540 pictures were compared against player revision `31bf95c7577131f3da2a939d22f7738f7f14af62` and the same pack. In total 28 channel values differed, each by one 8-bit level. The check sampled Blue hour, Last light, Moonlight, Sunset, a gentle flight in rain, Encounter, The Great Crow, The Eclipse, The Passage and The Stillness at offsets 0, 1.333, 9.6, 12.6 and 19.5 seconds.

The [private Wayland check](../../../../../../studio/check_wayland.py) verified that a manually supplied position equal to the fictional inlet gave the same PNG as the shared scene. The [capture check](../../../../../../studio/check_capture.py) changed hemispheres, verified a different picture and checked the command line, diagnostics, PNG chunks and MP4 tags. The player received the synthetic position on a pipe. The sky itself can suggest a place and season.

## Repeat the captures

Use the player and pack in the build record. Set `PLAYER` and `PACK` to absolute paths, copy the four calendar scene files to an empty folder and run there with Bash, FFmpeg with libx264 and ImageMagick.

```bash
set -euo pipefail
for scene in March-Moon Low-sun; do
  name=moon
  frames=480
  if [[ "$scene" == Low-sun ]]; then name=spruce; frames=360; fi
  for view in moving shore; do
    flags=()
    if [[ "$view" == shore ]]; then flags=(--locked); fi
    "$PLAYER" record --pack "$PACK" --replay "$scene.json" --at 0 --from-launch \
      --size 1920x1080 --frames "$frames" --fps 30 "${flags[@]}" --mp4 "$name-$view-full.mp4"
    ffmpeg -nostdin -loglevel error -n -i "$name-$view-full.mp4" -vf scale=960:540:flags=lanczos \
      -c:v libx264 -threads 4 -preset slow -crf 18 -map_metadata -1 -movflags +faststart \
      -an "$name-$view.mp4"
  done
done
for scene in June-morning Across-the-sun; do
  "$PLAYER" still --pack "$PACK" --replay "$scene.json" --locked --size 1920x1080 \
    --output "$scene.png"
  magick "$scene.png" -strip -quality 94 "$scene.webp"
done
```

## Credits

*The Fjord — The Moon over the falls*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [production credits](../../../../../../engine/README.md#credits), [Moon and landscape notices](../../../../FLIGHT.md#credits) and [astronomical references](../../../../../../engine/README.md#how-the-sky-is-calculated) apply. OpenAI GPT-6.3-astra in Codex directed the original Fjord assets through the calendar model. FFmpeg 9.1 encoded the films and reduced the review copies to half width and height. ImageMagick 7.1.2-39 converted the two stills to WebP and removed metadata. [Checksums](SHA256SUMS) cover all five scenes and six review files.
