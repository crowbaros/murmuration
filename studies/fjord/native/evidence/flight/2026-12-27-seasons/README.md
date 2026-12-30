# Seasons on the inlet · 27 December 2026 UTC

In [Winter narrows](winter-narrows-moving.mp4), look into the light between the two cliffs. A crow crosses the gap sixteen seconds in. Stay for a second, much closer pass. [From shore](winter-narrows-shore.mp4), follow the two ends of the flock as they spread across the snow.

In [June dawn](june-dawn-moving.mp4), the Witness stands on a rock. Watch the toes leave the stone at ten seconds. The [fixed camera](june-dawn-shore.mp4) stays with the bank of birds above the trees.

## The same light in four seasons

![A crow between the cliffs. Snow gives way to moss and copper ledges.](narrows.webp)

Read across each row. Winter and spring are above, summer and autumn below. The Sun, weather, lens, wingbeats and time of day stay the same. Compare the [trees above the river](falls.webp) and the [waterfall from shore](shore.webp). In spring the plume of spray at the foot of the falls spreads across the water.

## Fly all six

In [Studio](../../../../../../studio/README.md#explore-the-fjord), press **Ctrl+E**, then **Ctrl+Page Down**. Or open a scene below with **Ctrl+O**. **Watch** starts at launch. **Save still** starts at the time of the [gallery illustration](../../../../../../studio/scenes/README.md#seasons). **Fixed camera** lets you stay on the shore. October opens there.

| Scene | Start in 2026 UTC | Land | Weather | Picture | Film length |
| --- | --- | --- | --- | ---: | ---: |
| [Winter narrows](winter-narrows.json) | 3 February, 16:00:50 | Follow date | Clearing | 16 s | 40 s |
| [Above the snow](above-the-snow.json) | 9 February, 15:39:50 | Winter | Fair | 20 s | 36 s |
| [Spring thaw](spring-thaw.json) | 24 April, 19:59:50 | Spring | Clearing | 26 s | 40 s |
| [June dawn](june-dawn.json) | 17 June, 03:01:50 | Follow date | Fair | 6 s | 18 s |
| [August crossing](august-crossing.json) | 4 August, 20:35:50 | Summer | Clearing | 10 s | 24 s |
| [October turn](october-turn.json) | 29 October, 15:21:50 | Autumn | Fair | 11 s | 26 s |

All six use the fictional inlet, 2,048 steering birds, seed 9801, full light and normal speed. Spectacles are off. To change the slopes independently of the sky, keep the opening date and [choose a season](../../../../../../engine/README.md#seasons-on-the-inlet) by name.

## How to repeat the films

Set `PLAYER` and `PACK` to the [checked pair](../../pair/2026-12-27-seasons.json) and `SCENES` to this folder. Run in a new folder with Bash and FFmpeg with libx264. The two films included for each of Winter narrows and June dawn are half-size review copies. The full-size films stay outside Git.

```bash
set -euo pipefail
for entry in winter-narrows:40 above-the-snow:36 spring-thaw:40 june-dawn:18 august-crossing:24 october-turn:26; do
  name=${entry%:*}
  seconds=${entry#*:}
  for camera in moving shore; do
    args=(--replay "$SCENES/$name.json")
    if [[ "$camera" == shore ]]; then
      args+=(--locked)
    elif [[ "$name" == october-turn ]]; then
      # A replay keeps a saved fixed camera. Start this moving view directly.
      args=(--sky fjord --moment 26061710 --season autumn --weather fair --flock 2048 --seed 9801 --natural)
    fi
    "$PLAYER" record --pack "$PACK" "${args[@]}" --at 0 --from-launch \
      --size 1920x1080 --frames "$((30 * seconds))" --fps 30 --mp4 "$name-$camera-full.mp4"
    ffmpeg -nostdin -v error -n -i "$name-$camera-full.mp4" -vf scale=960:540:flags=lanczos \
      -c:v libx264 -threads 4 -preset slow -crf 18 -map_metadata -1 -movflags +faststart \
      -an "$name-$camera.mp4"
  done
done
```

For the comparisons use `still --size 1920x1080 --from-launch` with each of the four named seasons, the opening and weather in the table, and `--at` set to its picture time. Use the moving view for Winter narrows and Spring thaw, and `--locked` for October turn. Reduce each frame to 960 × 540 and tile two across.

## What was checked

These are **offline Vulkan renders**. All twelve full-size takes and the four smaller copies decoded as silent 30 fps H.264 in limited-range BT.709. The two 40-second review files each have 1,200 distinct pictures and the two 18-second files each have 540. The local six-chapter films run 3:04 per camera, with 5,520 distinct pictures each. Compression softens small wings against the sky. These recordings cannot establish real-time cadence.

The [standalone and Void comparison](../../pair/2026-12-27-seasons-void.md) checked playback, the pictures and the opening files on one Vulkan adapter. Earlier scenes without a season keep their own flight identifier. Use the matching player to open the files above.

## Credits

*The Fjord — Seasons on the inlet*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [production credits](../../../../../../engine/README.md#credits), [Moon and landscape notices](../../../../FLIGHT.md#credits) and [sky references](../../../../../../engine/README.md#how-the-sky-is-calculated) apply. OpenAI GPT-6.3-astra in Codex directed the existing Fjord assets with the seasonal materials. FFmpeg 9.1 encoded the films and reduced the review copies with Lanczos. ImageMagick 7.1.2-39 made the three WebP comparisons at quality 94 with metadata removed. [Checksums](SHA256SUMS) cover all six scenes, four films and three pictures.
