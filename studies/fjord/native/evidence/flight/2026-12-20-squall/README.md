# Through the rain · 20 December 2026 UTC

[Fly into the cloud](squall.mp4). Sixteen seconds into the clip the wings are almost as dark as the rain. Stay with them. A crow comes alongside and opens its outer feathers. [Watch from shore](squall-shore.mp4) to see the flock curve back above the snow.

[High pass](high.mp4) picks up the same flight a minute later. A break in the cloud lets the Moon through. As the far flock crosses it, look for another group [above the trees on the left](high-shore.mp4).

| Flight | Time from launch | Moving camera | Fixed camera | Time in the MP4 |
| --- | --- | --- | --- | --- |
| Squall | 00:04–00:58 | [In the cloud](squall.mp4) | [Below the cloud](squall-shore.mp4) | 00:16 in the cloud and 00:44 at the close pass |
| High pass | 01:55–02:23 | [Over the Moon](high.mp4) | [Both flocks](high-shore.mp4) | 00:17 as the birds cross the Moon |

Open [Flight over the fjord](../index.html#squall/1440/moving) locally at the close pass. Press **C** to change cameras. In [High pass](../index.html#high/3960/shore) try the same switch at 02:12. The viewer clock counts from launch. These four films are silent offline Vulkan recordings with spectacles off. The launch has 2,048 steering birds. The nearer crows and the distant flocks have separate paths.

## Light and framing

In heavy rain the climbing birds used to vanish into dark cloud for most of the ascent. [Scattered skylight](../../../../../../worlds/fjord/source/river/stratus.frag) now reaches the shaded cloud as the camera enters it. The density of the cloud and the shading of the crows stay the same.

The [reference check](../../../../../../worlds/fjord/source/river/divide_check.py) draws the same 960 × 540 frame with and without the birds. It counts pixels where drawing the birds lowers the green channel by more than 12 levels out of 255. At 12, 15, 17, 20 and 22 seconds, the earlier cloud gave zero such pixels in all five frames. The new cloud gave 813, 1,212, 670, 1,078 and 718 respectively. These are uncompressed measurements of local contrast. The numbers depend on the rendering backend.

Later, the moving camera [opens the lens](../../../../../../worlds/fjord/source/river/divide.mjs) as a small group circles in rising air. The upper flock has room to pass above the Moon. The [framing check](../../../../../../worlds/fjord/source/river/divide.test.mjs) keeps more than 9% of the frame height clear above the disc from 01:41 to 02:18, sampled every second in portrait, landscape and two wider views.

The [panel comparison](joins.csv) pairs each full image with a second render split into panels. It covers both cameras at 00:20, 00:48 and 02:12 on dual and triple 4K, stacked screens, a pair with a gap and landscape beside portrait. Of 1,792,512 pixels along the joins, 0 differed by more than five levels in any channel. The largest edge difference was 1 out of 255. Across all 519,782,400 covered pixels, 1 differed by more than five levels. An independent comparison of the saved pictures reproduced the table byte for byte. These are simulated layouts. Physical display timing and colour remain untested.

## Repeat the flight

Build [the native player and pack](../../../../../../engine/README.md). Set `PLAYER` and `PACK` to their absolute paths. The wind and rain change during the flight. Omit any weather override. Add `--locked` to stay on shore or `--span` to use several displays.

```sh
"$PLAYER" watch --pack "$PACK" --moment 91280 --seed 11322 --natural --flock 2048
```

For the four excerpts, start in an empty directory with Bash and FFmpeg. The player renders the entire approach at 1920 × 1080 and 60 fps. Each excerpt keeps every second frame and ends just before the time listed above. The recording used FFmpeg 9.1 with x264 core 165 revision 3222. Encoded bytes can vary with the build.

```bash
set -euo pipefail
: "${PLAYER:?Set PLAYER}" "${PACK:?Set PACK}"
filter="setpts=PTS-STARTPTS,framestep=2"
filter+=",scale=960:540:flags=lanczos:out_color_matrix=bt709:out_range=tv"
filter+=",format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709"
codec=(-r 30 -c:v libx264 -threads 5 -crf 17 -preset slow -map_metadata -1 -movflags faststart)
for camera in moving shore; do
  suffix='' flags=()
  if [[ $camera == shore ]]; then suffix=-shore; flags=(--locked); fi
  "$PLAYER" record --pack "$PACK" --size 1920x1080 --fps 60 --frames 9000 \
    --moment 91280 --seed 11322 --natural --flock 2048 "${flags[@]}" |
    ffmpeg -nostdin -loglevel error -f rawvideo -pixel_format rgba \
      -video_size 1920x1080 -framerate 60 -i - -filter_threads 3 -n \
      -map 0:v:0 -vf "trim=start_frame=240:end_frame=3480,$filter" \
        "${codec[@]}" "squall$suffix.mp4" \
      -map 0:v:0 -vf "trim=start_frame=6900:end_frame=8580,$filter" \
        "${codec[@]}" "high$suffix.mp4"
done
```

To [repeat the panel comparison](../../../../trial/README.md#follow-a-turn-across-displays), select only `--take squall` for both the capture and the second check. Keep the pictures outside Git.

## Credits

*The Fjord · Through the rain* by the Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits), [production notes](../../../../../../art/PROVENANCE.md), [landscape inputs](../../../../../../worlds/fjord/inputs/files.json) and [lunar sources](../../../../../../worlds/fjord/inputs/lunar.json). Third-party works retain their own terms.

The contributors adapted the existing Fjord and One Beat sources for light inside rain clouds, the high crossing and the view of the Moon. OpenAI GPT-6.3-astra in Codex through T3 Code assisted with implementation and review. All frames came from the native renderer.

The [recording build](../../pair/2026-12-20-waterfall.json) used revision `4352f7bb6284104edd6aba74585cd8bda9f17abf` with the same pack as [Waterfall](../2026-12-20-waterfall/README.md). The earlier cloud used `f3ef4d307accc40b2e3e46f5826a8ce2c6f80bd4`. The panel comparison used `6c52871c6fd3a6173dc322312355c6b5e0a63248`. The [checksums](SHA256SUMS) cover the four MP4s and the comparison table.
