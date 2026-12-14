# Watch the same flight

Make an offline screening of [The Fjord](../../FLIGHT.md). Open **Murmuration.html** in a browser with local H.264, WebP and WebGL 2 support. Keep the folder together. No server is needed.

- In **Films**, stop Blue hour at Great wings or The Witness. Change between Native, Godot and the optional Blender Cycles reference. Cycles has an independent camera, light and flock. Native and Godot use the same shot instructions. Fixed camera keeps the time and gives a view from shore. Switching from shore to the moving Cycles take pauses playback. Returning to either Vulkan renderer restores the shore.
- Press **Z** in Blue hour, The Awakening or The Great Crow to see the brow at closer range. The crop follows the centres of the birds forming the eye and bill. The same source frame plays beneath it. Press again to return to the full picture. Cycles has no matching eye track.
- In **Stills**, choose Actual pixels, drag to pan, then move the divider. The two buttons at the ends show a single image. In **Displays**, inspect the joins between separate views. The crossing shows a native-scale crop from two joined 4K views, with a moving and a fixed camera.
- The long watch continues Blue hour for twenty minutes. Choose **Continue live from here** to pick up the same flight in the WebGL study. It can continue past the last recording. A browser preference for reduced motion changes the flight. **Live flight** joins the inlet on the current clock. Visit again later to see where the flock has gone. In the viewing guide choose **Live without spectacles** to keep to ordinary flight. For a repeatable live comparison, try **Twenty minutes on the world clock** in the same guide. Both links start at world second 4880 and let the weather and the flock determine the route. Only the second suppresses spectacles. Neither flight stops after twenty minutes.

The films sample one instant per frame. Playback and decoding speed in the browser are independent of the [Vulkan measurements](../README.md#measure).

## Build the screening

Work in the [trial directory](../README.md#prepare) with the same environment, both engines and the scene pack. The commands use a new output folder. The two long takes and high-resolution clips can require tens of gigabytes. Keep the results outside Git.

You need FFmpeg and ffprobe with libx264 and the H.264 metadata bitstream filter. Add `--codec h264_nvenc` to the capture commands to use a supported NVIDIA encoder. The Godot export disables the automatic window render loop and vertical sync. A local RenderingDevice draws the requested frames. Godot writes short segments into a temporary directory on `/dev/shm` and feeds them to one encoder. A segment uses up to a third of available space there, capped at 12 GiB. Use `--scratch DIR` for another location. A timed-out segment is discarded and retried once at the same world time before encoding. Give the test compositor a working Wayland Vulkan backend. Avoid capturing while measuring.

```sh
mkdir -p "$SHOW"
cp "$SCENE/The Fjord.html" "$SHOW/"
python3 walls.py "$SHOW/walls" --binary "$PLAYER" --pack "$PACK"
python3 crossing.py "$PLAYER" "$PACK" "$SCENE" "$SHOW/crossing" --raw
python3 -m screening.images "$SHOW" --binary "$PLAYER" --pack "$PACK" \
  --godot "$GODOT" --scene "$SCENE" --cycles "$REFERENCE"
python3 -m screening.capture native "$SHOW" --binary "$PLAYER" --pack "$PACK"
python3 -m screening.capture godot "$SHOW" --godot "$GODOT" --pack "$PACK"
python3 -m screening.build "$SHOW"
```

Set `REFERENCE` to the Blender reference directory with `fjord-4k.mp4` and the three 16∶9 stills under `frames/`. Omit `--cycles "$REFERENCE"` when unavailable. Use `--eyes-only` with `screening.images` to refresh just the crop paths.

For a smaller comparison, omit the crossing command and add `--films encounter awakening great` to both capture calls and the build call. Both cameras are required for a film. A capture resumes by checking the recording settings and digest before skipping a finished file. Keep each MP4 beside its JSON record. After checking both crossing clips you can discard the temporary RGBA data. Keep the crossing report.

The builder verifies the scene pack identity across films, camera and timing requests, MP4 digests, frame counts, colour tags and PNG sizes. It places small WebP previews and the comparison controls in the HTML. It uses the local MP4 and PNG files for review. Include `RESTART.md`, `CREDITS.txt` and `SHA256SUMS.txt` in the folder before building to link them in the footer. Update checksums after the build. Check [rights and credits](../../../../ASSETS.md) before sharing any work.

## Check the controls

The optional [viewer test](check.mjs) uses Node with jsdom 31.3.0 in a separate tools directory. Run it on a locally built screening that includes Blue hour. It opens the page in a simulated document, supplies media events and checks the selected frames, camera choices, comparisons and live links. Check decoding and motion separately on a video player.

```sh
cp screening/check.mjs "$TOOLS/check.mjs"
node "$TOOLS/check.mjs" "$SHOW"
```
