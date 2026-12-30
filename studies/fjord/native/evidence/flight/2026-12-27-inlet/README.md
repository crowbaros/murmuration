# A passage of moonlight · 27 December 2026 UTC

Watch [The Eclipse](eclipse-moving.mp4). Around 00:15 the flock covers the Moon. Look for the first light coming through the middle of the flock, then for the crescent of birds passing above the ridge. [Watch from shore](eclipse-shore.mp4) to follow the light on the water.

The [ordinary flight schedule](../../../../../../worlds/fjord/source/river/currents.mjs) chose this Eclipse at world second 170277.5704434. The film begins at 170264. Both scenes have an empty cue and changing weather. This is a flock crossing the Moon. For a [solar transit](../2026-12-27-calendar/README.md#fly-the-scene), try Across the Sun.

In [June morning](june-moving.mp4) the leading birds crest the sunlit ridge and the rest of the bank folds in behind them. [A closer view from the trees](june-shore.mp4) keeps the pale Moon in sight above the flock. Both flights have spectacles off.

## Open the views

Open one of the four files with **Ctrl+O** in [Studio](../../../../../../studio/README.md#share-an-opening). **Watch** starts at the first frame. To see a moving view after a fixed one, turn off **Fixed camera**. To see the Eclipse after June morning, set **Spectacles** to **Occasional** and **Pace** to **Normal**.

| Flight | Moving scene | Fixed scene | Settings |
| --- | --- | --- | --- |
| The Eclipse | [Follow the flock](eclipse-moving.json) | [Look across the water](eclipse-shore.json) | Custom 170264, Changing, Occasional |
| June morning | [At the headland](june-moving.json) | [Through the spruce](june-shore.json) | Calendar, The Fjord, 8 June 2026 at 10:05 UTC, Fair, None |

All four use seed 9801 and 2,048 steering birds. The June fixed camera uses [Frame](../../../../../../studio/README.md#frame-a-fixed-view) at 160% zoom, 16% across and 4% down. The Eclipse uses the entire fixed view. For an on-demand Eclipse under its own light, choose **Light → Automatic** and **Spectacles → The Eclipse**.

## What was checked

These are **offline SDR captures** made with the [inlet player and pack](../../pair/2026-12-27-inlet.json). Their flight identifiers include the camera change that keeps the Moon above [The Passage](../../../../../../worlds/fjord/source/river/continuity.test.mjs). Each JSON file passed an identical round trip through the player. Other flight builds can reject the files. Use the settings above to create a new opening.

The 1920 × 1080 originals and the four 960 × 540 review copies each decoded with one silent H.264 video stream, limited-range BT.709 at 30 fps. Each Eclipse has 810 distinct decoded frames in 27 seconds. Each June morning has 420 in 14 seconds. All presentation timestamps fall on the expected grid. At half resolution some distant outlines merge. These films give no measure of live performance.

To repeat, copy the four scene files to an empty directory and set `PLAYER` and `PACK` to absolute paths. Run with Bash and FFmpeg with libx264.

```bash
set -euo pipefail
for name in eclipse-{moving,shore} june-{moving,shore}; do
  frames=810
  if [[ "$name" == june-* ]]; then frames=420; fi
  "$PLAYER" scene --pack "$PACK" --replay "$name.json" | cmp "$name.json" -
  "$PLAYER" record --pack "$PACK" --replay "$name.json" --size 1920x1080 \
    --frames "$frames" --fps 30 --mp4 "$name-full.mp4"
  ffmpeg -v error -threads 3 -filter_threads 2 -nostdin -n -i "$name-full.mp4" \
    -map 0:v:0 -vf scale=960:540:flags=lanczos -c:v libx264 -threads 4 -crf 20 \
    -preset slow -map_metadata -1 -an -movflags +faststart "$name.mp4"
done
```

## Credits

*The Fjord — A passage of moonlight*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [Fjord credits](../../../../../../engine/README.md#credits), [landscape and Moon notices](../../../../FLIGHT.md#credits) and [calendar references](../../../../../../engine/README.md#how-the-sky-is-calculated) apply. OpenAI GPT-6.3-astra in Codex chose the openings and camera settings in the native Vulkan player using the original Fjord assets. FFmpeg 9.1 encoded the films, reduced the review copies to half width and height and discarded source metadata. [Checksums](SHA256SUMS) cover the four scenes and four review films.
