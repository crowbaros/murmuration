# Last light · 27 December 2026 UTC

[Follow the turning flock](moving.mp4) or [watch from shore](shore.mp4). At 00:04.5 look for the pocket of sky inside the curl. In the fixed view a second, more distant group crosses the waterfall. The two clips run from 15 to 27 seconds after launch. Both have spectacles switched off.

Open [Last-light.json](Last-light.json) in [Studio](../../../../../../studio/README.md#share-an-opening) with **Ctrl+O**. Choose **Watch** for the whole flight. To keep the turn, use **Ctrl+S** at 19.5 seconds, or **Ctrl+R** at 15 seconds with a clip length of 12 seconds. Choose **Fixed camera** for the view from shore. Both views use Last light, Clearing weather, seed 9801 and 2,048 steering birds.

These are **offline Vulkan captures**. The review copies contain 360 frames each at 960 × 540 and 30 fps. Small silhouettes lose wing detail at this size. Render the 1920 × 1080 still to see the individual strokes along the bright edge. These captures give no measure of live pacing or physical display timing.

## Check the turn

The [capture test](../../../../../../studio/check_capture.py) rendered the opening through 19.5 seconds at two frames per second. It compared the first and last RGBA pictures against the decoded Studio stills with each camera. All four matched byte for byte. Starting a fresh recording from each saved opening with a 19.5-second lead-in also produced the same uncompressed frame. Each test used the same renderer, pack and graphics adapter. H.264 encoding is lossy.

The [private Wayland check](../../../../../../studio/check_wayland.py) recorded another flight from the Studio controls. It decoded a one-second 1920 × 1080 Eclipse clip, checked its 30 frames and single video stream, and verified that cancelling a blocked encoder preserved an existing file. The weather checkpoint and sound output stayed unchanged through export.

## Repeat the recordings

Use the revision and pack in the [standalone build record](../../pair/2026-12-27-last-light.json). The [player](../../../../../../engine/README.md#share-a-flight) checks the pack and flight digests when opening a scene. If the local flight has changed, make a fresh opening with the first command below. A different flight can change the pictures.

Set `PLAYER` and `PACK` to absolute paths. Run these commands in an empty directory with Bash and FFmpeg with libx264. Keep the full-size files outside Git.

```bash
set -euo pipefail
"$PLAYER" scene --pack "$PACK" --weather clearing --moment 383600 --seed 9801 \
  --natural --flock 2048 > Last-light.json
for camera in moving shore; do
  flags=()
  if [[ "$camera" == shore ]]; then flags=(--locked); fi
  "$PLAYER" record --pack "$PACK" --replay Last-light.json --from-launch \
    --at 15 --size 1920x1080 --fps 30 --frames 360 "${flags[@]}" --mp4 "$camera-full.mp4"
  "$PLAYER" still --pack "$PACK" --replay Last-light.json --from-launch \
    --at 19.5 --size 1920x1080 "${flags[@]}" --output "$camera.png"
  ffmpeg -nostdin -loglevel error -n -i "$camera-full.mp4" -vf scale=960:540:flags=lanczos \
    -c:v libx264 -threads 4 -preset slow -crf 18 -map_metadata -1 -movflags +faststart \
    -an "$camera.mp4"
done
```

## Credits

*The Fjord — Last light*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [production credits](../../../../../../engine/README.md#credits) and [scene and Moon notices](../../../../FLIGHT.md#credits) apply. OpenAI GPT-6.3-astra in Codex directed the existing Fjord assets through the native player. FFmpeg 9.1 encoded the silent SDR clips and reduced the review copies to half width and height. [Checksums](SHA256SUMS) identify the scene and both films.
