# Before the downstroke · 27 December 2026 UTC

At [quarter speed](last-moving.mp4), watch the Witness sink low on its legs, spread the long outer feathers and spring from the rock. The wing is upright at 00:06. [From shore](last-shore.mp4), the bird leaves the ledge against the waterfall.

In [Squall at half speed](squall-moving.mp4), the cyan feather comes into the light as the bird banks. [The view from shore](squall-shore.mp4) stays wide. Look for the far flock sliding past the break in the clouds. The close bird is hard to see from there.

## Try the same speed

Open a scene in [Studio](../../../../../../studio/README.md#slow-the-flight). Choose **Watch** for the approach or **Record clip** for twelve seconds starting at the world time in the table. The Last Bird is a directed spectacle. Squall has spectacles off.

| Flight | Moving scene | Fixed scene | Speed | Start in world seconds | Still at 00:06 |
| --- | --- | --- | ---: | ---: | ---: |
| The Last Bird | [Above the ledge](last-moving.json) | [Across the water](last-shore.json) | 25% | 29.3 | 30.8 |
| Squall | [Alongside](squall-moving.json) | [From shore](squall-shore.json) | 50% | 47 | 50 |

Studio keeps the slower speed and any fixed camera you already chose. When going from the ledge to Squall, choose **Speed → 50%**. Turn **Fixed camera** off to move again. For The Last Bird choose **Standard** motion and include The Last Bird in the spectacle filter.

## What matched

The [build record](../../pair/2026-12-27-speed.json) identifies the native Vulkan player and pack. The Studio build at `c9b7be5` produced a byte-identical player. The speed-aware player checks a new flight digest. Keep an earlier player for its own scenes, or use the settings below to make fresh files. All fifteen unscaled gallery illustrations matched the earlier player’s PNG and JPEG files byte for byte on the same adapter.

For each view we rendered 360 frames at 30 fps with the saved speed. We compared them against 360 frames at full speed at 120 fps for The Last Bird and 60 fps for Squall. Each pair covered the same world instants and yielded the same SHA-256 digest of the raw 960 × 540 RGBA stream. All 360 pictures within each stream were distinct. These [four comparisons](speed.csv) cover 746,496,000 pixels. A separate [capture test](../../../../../../studio/check_capture.py) also compared one and three shutter samples on the Last light turn.

The silent films are offline SDR recordings. Each 1920 × 1080 master and 960 × 540 review copy decoded with one limited-range BT.709 H.264 stream, 360 distinct frames and a timestamp every 1/30 s. The smaller copies lose detail in the dark wings. One trial at CRF 18 repeated the final shore frame in The Last Bird. These copies use CRF 16. These checks do not measure live cadence or display timing.

## Repeat the recordings

Use Bash, FFmpeg with libx264, the matching player and pack, and a new directory outside Git. Set `PLAYER` and `PACK` to absolute paths.

```bash
set -euo pipefail
for take in last squall; do
  if [[ "$take" == last ]]; then
    scene=(--moment 691 --seed 9801 --weather clearing --cue last)
    speed=25
    start=29.3
  else
    scene=(--moment 91280 --seed 11322 --weather changing --natural)
    speed=50
    start=47
  fi
  for lens in moving shore; do
    name="$take-$lens"
    view=()
    if [[ "$lens" == shore ]]; then view=(--locked); fi
    "$PLAYER" scene --pack "$PACK" "${scene[@]}" --flock 2048 "${view[@]}" \
      --speed "$speed" > "$name.json"
    "$PLAYER" record --pack "$PACK" --replay "$name.json" --from-launch \
      --at "$start" --size 1920x1080 --fps 30 --frames 360 --mp4 "$name-full.mp4"
    ffmpeg -nostdin -loglevel error -n -i "$name-full.mp4" -vf scale=960:540:flags=lanczos \
      -c:v libx264 -threads 4 -preset slow -crf 16 -map_metadata -1 -movflags +faststart \
      -an "$name.mp4"
    common=(--pack "$PACK" --from-launch --at "$start" --size 960x540 --frames 360)
    "$PLAYER" record "${common[@]}" --replay "$name.json" --fps 30 | sha256sum
    "$PLAYER" record "${common[@]}" "${scene[@]}" --flock 2048 "${view[@]}" \
      --fps "$((3000 / speed))" | sha256sum
  done
done
```

## Credits

*The Fjord — Before the downstroke*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits) and [landscape notices](../../../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex selected the two passages and speeds using the original Fjord assets, the native player and the [Studio illustrations](../../../../../../studio/scenes/README.md). FFmpeg 9.1 encoded the films and reduced the review copies to half width and height without source metadata. [Checksums](SHA256SUMS) cover the four scenes and four review films.
