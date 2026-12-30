# Watch the same flight

Make an offline screening of [The Fjord](../../FLIGHT.md). Open **Murmuration.html** in a browser with local H.264, WebP and WebGL 2 support. Keep the folder together. No server is needed.

- In **Films**, stop Blue hour at Great wings or The Witness. Change between Native, Godot and, when included, Unreal Engine and Blender Cycles. The Vulkan players use the same shot instructions. Cycles has an independent camera, light and flock. Fixed camera keeps the time and gives a view from shore. Switching from shore to the moving Cycles take pauses playback. Returning to a Vulkan renderer restores the shore.
- Pause and bookmark the page to come back to a frame. For example, append `#film/encounter/1128` to the address for Great wings, or `#film/awakening/1368/godot/shore/eyes` for a close view from the fixed Godot camera. Positions count from zero. The bookmark also preserves dim light. A reduced motion preference starts with the fixed camera where available. To identify a shot for someone else, share just the part starting with `#` and keep the local file path private.
- Press **Z** in Blue hour, The Awakening or The Great Crow to see the brow at closer range. The crop follows the centres of the birds forming the eye and bill. The same source frame plays beneath it. Press again to return to the full picture. Cycles has no matching eye track.
- From a moving take, choose **Nearest 4K still** for the closest available image of that shot in the same renderer. If you were following the eyes, the image opens at actual pixels. **View in film** pauses the recording on the closest frame to the still. It follows the comparison renderer unless you show Native alone. A reduced motion preference opens the shore recording when available.
- In **Stills**, choose Actual pixels, drag to pan, then move the divider. Use the renderer menu to choose the comparison. The two buttons at the ends show a single image. **Open PNG** opens that image. Bookmark the detail, divider and dim setting together. Try `#plate/landing/unreal/pixels/2166/585/wipe-0` to inspect the eye and bill in Unreal. Positions use source pixels from the upper left. The visible area depends on the size of the browser window.
- In **Displays**, try `#wall/triple/pixels/7680/1080` for the second join of the three views. The crossing shows a native-scale crop from two joined 4K views, with a moving and a fixed camera.
- With the optional panoramas, choose **Watch the panorama** in Blue hour, The Awakening, The Great Crow, The Gathering or The Passage. This pauses at the same moment if it falls inside the wide take. Otherwise it opens the first frame. Press **0** to see the whole inlet or **1** through **3** to inspect individual views from left to right or top to bottom. Switching views keeps the time and camera. The selector above the picture does the same thing. Use the link below the picture to return to the original film.
- Try `#film/wide-gaze/588/right` for eye contact on the second screen, `#film/wide-great/696/middle` for the rising wing on the middle screen and `#film/wide-pass/439` for the Witness crossing between screens. The WebGL link keeps the chosen view. The Vulkan command for a panorama uses `--span` to open a fullscreen view on each active output. Leave out this flag for a single window.
- In **A door in the sky**, use `#film/stacked-pass/442` for the whole opening. Press **1** for the birds overhead or **2** for the light below. In **The turning tide**, use `#film/mixed-bank/600/right` for the 1440 × 2560 portrait screen. Press **0** to see its place beside a 4K landscape screen.
- In **World clock**, move through one morning a second at a time. This optional view compares the same twenty minutes of undirected flight with and without spectacles. Try The Eclipse at 1:24, On the ledge at 11:00 and Great wings at 15:22. The moving cameras can follow different subjects. Press **C** to compare from the same spot on shore. Choose either picture to start the corresponding live flight in WebGL at that second. Bookmark the page to return. The first visit starts at world second 4880. When the two later visits are present, choose **A day later** or **A week later**. The selection keeps your place in the twenty minutes, camera and dim setting. The clock advances by 86,400 or 604,800 seconds from the first visit. Try `#clock/989/day` or `#clock/465/week/shore`. These intervals belong to the fictional world. Its daylight cycle runs on its own schedule.
- In **Moonlit passage**, a crow banks through the moonlight at 0:24 and the valley opens up at 3:21. This optional film follows three minutes and 44 seconds of the second visit without a cue. Find the bird at `#film/moonlit/1440` or `#clock/812/day`. With both studies present, choose **View on world clock** to see the corresponding whole second alongside the ordinary sky. From 13:08 through 16:51, **See this second in 4K** takes you back to that second of the recording. Outside that range the link opens the film at the beginning.
- **The long watch** continues Blue hour for twenty minutes. Each camera has its own markers. In the moving take, climb above the mist at 3:35 and follow the falls at 14:00. From shore, look for the ribbon at 5:11, the close pass at 11:38.5 and the two currents at 18:51. The bookmark `#film/watch/41910/shore` goes straight to the pass. Switch cameras to stay at that instant.
- Choose **Continue live from here** to pick up the same flight in the WebGL study. It can continue past the last recording. A browser preference for reduced motion changes the flight. **Live flight** joins the inlet on the current clock. Visit again later to see where the flock has gone. In the viewing guide choose **Live without spectacles** to keep to ordinary flight. For a repeatable live comparison, try **Twenty minutes on the world clock** in the same guide. Both links start at the beginning of the selected visit in World clock or at world second 4880 elsewhere in the guide. Only the second suppresses spectacles. Neither flight stops after twenty minutes.
- With the [native player](../../../../engine/README.md) included, pause a Vulkan film and open **Viewing guide**. Copy the **Continue in Vulkan** command into a terminal in the screening folder. It starts at the selected world time with your camera and dim setting. The player frames the whole scene for its window. In World clock, use the second command to leave out spectacles. The page never runs a command.

Check **Start paused** in **Continue in Vulkan** to hold the first picture until you press **Space**. Check **Fullscreen** to fill the output. If the [other players](#local-players) are available, use **Live player** to [open the same frame](../README.md#open-on-a-frame) in [Godot](../../godot/README.md#build-and-run) or [Unreal](../../unreal/README.md#watch). Each opens a single view. Displays and moving panoramas keep the native command.

The films sample one instant per frame. Playback and decoding speed in the browser are independent of the [Vulkan measurements](../README.md#measure).

## Build the screening

Work in the [trial directory](../README.md#prepare) with the same environment, players and scene pack. The commands use a new output folder. The two long takes and high-resolution clips can require tens of gigabytes. Keep the results outside Git.

You need FFmpeg and ffprobe with libx264 and the H.264 metadata bitstream filter. Add `--codec h264_nvenc` to the capture commands to use a supported NVIDIA encoder. For a single film, NVENC has a 400 Mbit/s maximum rate and a 600 Mbit buffer to retain wing edges in dense turns. The receipt for a film and each of its sections includes both settings. Use a new folder when those settings change. Panorama streams have their own limits.

The Godot export disables the automatic window render loop and vertical sync. A local RenderingDevice draws the requested frames. Godot writes short segments into a temporary directory on `/dev/shm` and feeds each completed segment to the encoder. A raw segment holds up to one second of flight. Its size is limited to 2 GiB and at most a third of available space there. The encoder joins these segments within each four-second checkpoint. Use `--scratch DIR` for another location. A timed-out segment is discarded and retried once at the same world time before encoding.

Godot 4.8 can wait for a Wayland event after finishing an offline batch. The [capture helper](../godot_batch.py) looks for the expected job count and a clean log for that attempt. If the process still waits after two more seconds, the helper switches the private test output to 75 Hz and restores 60 Hz on exit or timeout. It only does this inside the study’s headless Sway configuration. It still requires a successful exit. Live playback and timing runs use their own launch paths.

Unreal writes RGBA8 frames to a private named pipe. FFmpeg reads it during the flight. Give the test compositor a working Wayland Vulkan backend. Avoid capturing while measuring.

```sh
mkdir -p "$SHOW"
cp "$SCENE/The Fjord.html" "$SHOW/"
python3 walls.py "$SHOW/walls" --binary "$PLAYER" --pack "$PACK"
python3 crossing.py "$PLAYER" "$PACK" "$SCENE" "$SHOW/crossing" --raw
python3 -m screening.images "$SHOW" --binary "$PLAYER" --pack "$PACK" \
  --godot "$GODOT" --scene "$SCENE" --cycles "$REFERENCE" --unreal "$GAME"
python3 -m screening.capture native "$SHOW" --binary "$PLAYER" --pack "$PACK"
python3 -m screening.capture godot "$SHOW" --godot "$GODOT" --pack "$PACK"
python3 -m screening.capture unreal "$SHOW" --unreal "$GAME" --pack "$PACK"
python3 -m screening.clock "$SHOW" --binary "$PLAYER" --pack "$PACK"
python3 -m screening.build "$SHOW"
```

Set `REFERENCE` to the Blender reference directory with `fjord-4k.mp4` and the three 16∶9 stills under `frames/`. Omit `--cycles "$REFERENCE"` when unavailable. Use `--eyes-only` with `screening.images` to refresh just the crop paths.

Set `GAME` to the [staged Unreal game](../../unreal/README.md#build) or omit the `--unreal` option and Unreal capture command. To add Unreal to a completed two-player screening, run `python3 -m screening.images "$SHOW" --unreal-only --unreal "$GAME" --pack "$PACK"`, then the Unreal capture and build commands. Once an Unreal film or still is present, the builder requires the complete set for the selected shots. The long watch and the joined detail are native only. Keep the engine and compiled bridge separate from the viewing copy. Include the [Unreal credits](../../unreal/README.md#credits-and-use) when using that renderer.

To include moving panoramas, add this command before the build. Choose one or more names. The crossing in full (`wide-pass`) uses the times in `crossing/crossing.json` from the crossing check.

```sh
python3 -m screening.capture native "$SHOW" --binary "$PLAYER" --pack "$PACK" \
  --films wide-gaze wide-great wide-pass stacked-pass mixed-bank
```

For each take, the native player renders every view on one canvas at the same world time. FFmpeg splits each frame into a reduced overview and one full-resolution film per panel. With NVENC, every panorama stream has a 300 Mbit/s maximum rate and a 300 Mbit buffer. This leaves room for dense crossings. Each recording includes those settings in its JSON file. To repeat a panorama with different settings, use a fresh output directory.

| Take | Canvas | Panels | Overview |
| --- | --- | --- | --- |
| `wide-gaze`, `wide-pass` | 7680 × 2160 | Two 4K side by side | 3840 × 1080 |
| `wide-great` | 11520 × 2160 | Three 4K side by side | 3840 × 720 |
| `stacked-pass` | 3840 × 4320 | Two 4K stacked | 1920 × 2160 |
| `mixed-bank` | 5336 × 2560 | 4K, a 56-pixel gap, then 1440 × 2560 | 2668 × 1280 |

The shorter view in `mixed-bank` starts 200 pixels below the top. Black regions in the recorded overview fall outside the panels. The live WebGL overview shows the whole landscape, including the parts hidden by the gap. There are moving and fixed cameras for every view. The viewer switches recordings. It does not synchronize playback across monitors. The builder and audit include a panorama once any of its films is present and require all its views. For a build with an explicit `--films` list, add the desired panorama names to that list.

The [world clock](clock.py) records one 1536 × 864 image per world second in each of four flights. It stores fifteen 768 × 432 previews per WebP sheet and reuses identical sheets. The builder checks each one against its digest and the manifest against the film pack. These are samples of a live route. A browser preference for reduced motion can change the subsequent flight.

To record the same interval a day and a week later, run these commands after the first clock recording and before building. Each visit starts without a cue. The same pack and four combinations of camera and spectacle settings are required. Each later visit is optional.

```sh
for visit in day week
do
  python3 -m screening.clock "$SHOW" --binary "$PLAYER" --pack "$PACK" --visit "$visit"
done
```

Use `--verify` to check a recorded visit. This starts fresh flights at offsets of 975, 75, 1185 and 600 seconds in each of the four modes. The check compares the WebP digest of each fifteen-second stretch with the continuous recording. When the bytes differ, it compares each of the fifteen decoded pictures separately at full preview size. Each picture must have a mean RGB difference below one level out of 255 and fewer than 0.1% of its pixels differing by more than 12 in any channel. The JSON result distinguishes exact matches from close ones and covers 240 pictures per visit. The stored sheets must always match the digests in their manifest.

```sh
python3 -m screening.clock "$SHOW" --binary "$PLAYER" --pack "$PACK" --visit day --verify
```

To look for recurring minutes, compare the clock previews in one or more visits.

```sh
python3 -m screening.recurrence "$SHOW" "$RUN/recurrence.csv" --pack "$PACK"
```

The [comparison](recurrence.py) uses each one-second preview reduced to 32 × 18 RGB by area. It checks every possible pair of whole minutes starting on whole seconds, excluding overlapping minutes within a visit. It compares like cameras and spectacle settings. Each row gives the closest pair of start times in seconds from the beginning of each visit, the minimum and median root mean square differences on an eight-bit scale, and how many pairs agree exactly at this size. Check the closest pair in **World clock**. Quiet water can look much the same a minute later. Changes in light alone can hide a repeated flight path. This survey cannot rule out a loop.

For **Moonlit passage**, add these captures before building. The optional 4K still shows the bank at world second 92092. The same commands also work without the clock previews. Omit the Unreal settings and recording when building a two-player comparison. To add just the Unreal still later, use `--moonlit --unreal-only` with `--unreal` and `--pack`.

```sh
python3 -m screening.images "$SHOW" --moonlit --binary "$PLAYER" --pack "$PACK" \
  --godot "$GODOT" --unreal "$GAME"
python3 -m screening.capture native "$SHOW" --binary "$PLAYER" --pack "$PACK" --films moonlit
python3 -m screening.capture godot "$SHOW" --godot "$GODOT" --pack "$PACK" --films moonlit
python3 -m screening.capture unreal "$SHOW" --unreal "$GAME" --pack "$PACK" --films moonlit
```

For a smaller comparison, omit the clock and crossing commands and add `--films encounter awakening great` to each capture call and the build call. Both cameras are required for a film. A capture resumes by checking the recording settings and digest before skipping a finished file. Keep each MP4 beside its JSON record. After checking both crossing clips you can discard the temporary RGBA data. Keep the crossing report.

Native films longer than two minutes keep completed two-minute sections under `segments/`. Godot keeps four-second sections for films longer than four seconds. If both attempts at a Godot segment time out, only the unfinished section needs to be drawn again. If interrupted, repeat the same command to resume. Each section retains the cue origin, seed and camera, with an offset from the first frame. FFmpeg joins the original packets without re-encoding. Allow space for both the sections and the finished movie. After checking the assembled film, keep only the final MP4 and its JSON in the viewing copy. The player never reads `segments/`.

The builder verifies the scene pack identity across films, camera and timing requests, MP4 digests, frame counts, colour tags and PNG sizes. It places small WebP previews and the comparison controls in the HTML. It uses the local MP4 and PNG files for review. Include `RESTART.md`, `evidence/README.md`, `CREDITS.txt` and `SHA256SUMS.txt` in the folder before building to link them in the footer. To show the Vulkan commands, include a trusted executable `Watch` launcher that forwards arguments to the adjacent `fjord` executable with the matching `Fjord.pack`. The builder checks the pack against the recordings. Update checksums after the build. Check [rights and credits](../../../../ASSETS.md) before sharing any work.

## Two unprompted flights

These separate Unreal 5.9 recordings follow the world clock at 3840 × 1600, 60 frames a second. They use the [photographic exposure settings](../../unreal/README.md#photograph-a-wing-stroke). Against the Current uses seven samples over 54 degrees for the fast crossing. Into the Pines uses seven over 84 degrees. The regular comparison records one instant per picture.

| Flight | World start | Duration | Look for |
| --- | ---: | ---: | --- |
| Against the Current | 387108 | 1:12 | The Great Crow faces right at 0:24.43. At 0:40.25 the Witness crosses to the left. |
| Into the Pines | 358914 | 3:24 | The face turns at 0:17 and looks out at 0:22.18. The moving camera passes the trees at 2:09. |

Run from the trial directory. Choose a fresh destination for a different build. The command makes twenty PNGs, then four silent films, with the moving camera and the fixed view from shore. Use `--stills-only` to stop after the pictures. Run again with the same options to reuse verified files. The default encoder is libx264. Set `--codec h264_nvenc` to encode on a compatible NVIDIA GPU.

```bash
python -m screening.visits "$OUT" --pack "$PACK" --unreal "$GAME"
```

For these multi-exposure films the recorder verifies twelve seconds at a time in `segments/`. It advances the shot offset by the number of pictures already drawn divided by the frame rate. It keeps the original world start, camera and shutter. If a recording stops, repeat the command with the same build, pack and encoder. It checks each completed section against its receipt, records the missing sections and joins them without another encode. The ordinary Unreal comparison and the live player do not use these sections.

The recorder sets the clock and leaves the cue empty. To keep watching after the first recording, run the native player with `--moment 387108 --at 72`, Unreal with `-FjordMoment=387108 -FjordAt=72` or open the continuous flight at `#from=387180`. For the second recording the next instant is 359118. Keep the same camera and aspect ratio to match the composition. The live players draw one instant at a time and continue beyond the recorded intervals.

### Across the desk

Open **Horizons.html** for five of these moments in ten layouts, from a tall view to three 4K panels across. Choose **The Awakening**, mark the panels with **J** and switch between the centre screen and the entire valley. Choose **The Witness** for the cyan feather. Select a point in the picture to see its pixels, drag to pan and press **Z** to fit. Use left and right for the moment, up and down for the layout, **C** for the camera and **F** for full screen.

Build the gallery with the native player and the matching pack. Run from the trial directory. It needs Python with NumPy, OpenCV and Pillow, a Vulkan device that can draw the views and space for about 2 GiB of PNGs plus a temporary continuous render. The standalone gallery needs no Unreal build.

```sh
python -m screening.horizons "$OUT" --binary "$PLAYER" --pack "$PACK"
```

The [gallery builder](horizons.py) checks fifty tiled compositions against single renders using the [same edge tests](../walls.py) as the display study. It records the shots, panel rectangles, build hashes, seam measurements and cyan pixel positions in `displays/world/frames.json`. Rerunning the command checks the picture hashes, settings and build identities. Use a fresh directory to redraw the views with another player or pack.

**Render this view** gives the command to draw the picture again with the same clock, seed and camera. For a single display select it and open **Render just this panel**. That command uses [single-panel capture](../../../../engine/README.md#capture-one-panel-at-its-own-resolution) to write a PNG of the selected rectangle. **Open whole PNG** always opens the complete composition. To use a local launcher, place a trusted executable `Capture` beside the matching `Fjord.pack` in the output folder before building. It must forward its arguments to the native player with that pack.

To include **Two flights.html**, record the films with `screening.visits` in the same folder, then run the command below. Include the matching **The Fjord.html** in that folder before building to offer live WebGL playback. The WebGL links follow the selected camera and time. In Horizons they keep the chosen panel too.

```sh
python -m screening.horizons "$OUT" --binary "$PLAYER" --pack "$PACK" --films
```

[Two flights](theatre.py) checks the four recordings, the twenty PNGs, the Unreal build identity and the common pack. Press **Space** to play or pause, use the arrow keys to step through a shot, or choose a marker to inspect a lossless still. **C** changes cameras. The recordings stop at the end. **Continue in Vulkan** gives a command to keep going at the same world time. Release the held frame with **Space**. To go straight to a particular shot, open `Two flights.html#current/2415` for the close pass or `Two flights.html#pines/1331/shore` for the gaze from shore.

### Measure a flat desk

Follow **Measure a desk** in Horizons to open **Sightlines.html**. The first example pairs a 4K display with a QHD display. Each has 600 mm of visible width. With 10 mm between them the second starts at 610 mm. A bird that flies behind the bezels should come out on the same course, with the same apparent size.

1. List the displays in the player’s output order. The player sorts by logical position, first left to right, then top to bottom at the same horizontal position. Give each panel its width and height in pixels after rotation.
2. Measure the lit width of each panel in millimetres. The page calculates height from the pixel ratio, assuming square pixels. Choose a common origin. Measure from that point to the left and top of each lit area. Negative offsets are fine. Include any space between the active areas.
3. Select a panel number. **Play across this desk** supplies a command for the native player. It starts at the current world time unless you choose **Start at this moment**. The still command uses the selected instant and that panel’s pixel dimensions. Supply a trusted executable `Fly` beside the matching pack to use it as the playback launcher. It must pass its arguments to the native player.
4. Check the grid across each join. Layouts matching one of the five examples can also use a native frame from Horizons. Other layouts show a 100 mm grid. With **The Fjord.html** present, **Whole view** and **Live panel** open the flight in WebGL at the selected time. The whole view includes scenery that the gaps hide.

The [calculator](sightlines.html) fits one flat picture to all the measured edges. It starts with the highest pixel density and lowers the common density if necessary to stay within the player’s manual canvas limits of 16,384 per axis and 48 million pixels. It rounds each boundary once. Each output still draws at its own resolution. The examples use invented dimensions. Check the result on the intended desk. Curved or angled displays need a different projection. Recheck the output order after a layout change. The page never reads monitor information or changes a desktop setting.

## The Witness

The native study starts at the [Lookout](../../lookout/README.md) and stays with the same crow through takeoff. The camera can stay on shore. In the long visit a passing flock takes on the shape of the bird. The opening is directed. The later bank follows the inlet clock.

| Choose | Length at 60 fps | What to inspect |
| --- | --- | --- |
| A Sky in Its Image | 144 s | The exit from the ledge, the lowered head at 110.43 s and the passer at 126.25 s |
| Last Gold | 48 s | The eye in profile and the near wing crossing the sky in the fixed camera |
| The First Stroke | 15 s | The same light, with three views of the flight from 33.75 to 36.25 world seconds |

From the trial directory, use a fresh output directory and the matching [native player and pack](../../../../engine/README.md#build). The recording needs Python with NumPy and Pillow, FFmpeg, ffprobe and a working Vulkan device. It can run without a Wayland session.

```sh
python -m screening.witness "$OUTPUT" --binary "$PLAYER" --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT"
```

The encoder defaults to libx264. Add `--codec h264_nvenc` where supported. Each movie uses the same codec throughout. Keep the files in **segments** for recovery at the next section. Try `--only flight` for one moving take of The First Stroke. The other takes are `shore`, `detail`, `sky`, `sky-shore`, `ember` and `ember-shore`. Running the full command again checks the completed movies against their settings, executable and pack, then decodes each take and draws fresh stills. Keep logs, work files and full-size recordings outside Git.

Each 3840 × 1600 movie is a silent offline render. The long takes advance one sixtieth of a second per picture. The First Stroke draws 360 pictures per world second and plays them at one sixth speed. The moving, fixed and close views use 24, 32 and 64 linear-light samples per picture respectively, with a 126° shutter. See [native exposure](../../../../engine/README.md#follow-a-wing-through-an-exposure) for the sampling method.

The check reads all 25,740 frames. It verifies the presentation times, keyframe spacing and length, tests adjacent RGB frames at 768 × 320 for repeats and compares 245 separately drawn pictures, including both sides of every section boundary. Mean absolute error must be below three levels on an eight-bit scale for each comparison. A difference alone cannot establish smooth movement. Inspect the shoulder, wrist, toe clearance and the ends of the feathers. Review the distant flock in motion as well.

Open **The Witness.html** with an H.264-capable browser. Try `#sky/6626/flight`, `#gold/339/shore` or `#stroke/384/detail`. Press **C** to switch camera at the same instant or use the arrows to step a movie frame. Choose a mark to load an original PNG. Pausing saves the chapter, frame and camera in the address. The Node check needs jsdom and simulates the media events.

Place a matching **The Fjord.html** beside the gallery to continue in WebGL. A matching **fjord** and **Fjord.pack** in that directory enable commands for native playback and still capture. Add **README.md** and **CREDITS.txt** for local notices. Run `python -m screening.witness "$OUTPUT" --pack "$PACK" --assemble` to verify stored film and picture records and regenerate the page. This step can use recordings from separate native builds sharing one pack. Each movie keeps its own build digest. A replay takes the time from the selected frame, including on the last picture of a slow take. The world resumes its usual pace.

### The Return

[Long rests](../../FLIGHT.md#a-return-on-the-clock) occasionally bring the Witness close in ordinary flight. Two fifty-second recordings begin before the landing. **The Return** catches a glance over the water. **Under the Moon** follows the bill into the folded wing. Neither moving camera calls a bird. The fixed views set up the ledge at world second zero and jump ahead to the same visit.

```sh
python -m screening.witness "$OUTPUT" --returns --binary "$PLAYER" --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --returns
```

Open **The Return.html**. Try `#return/1515/flight` or `#moon/1419/shore`. The films hold the same 60 fps pace as the world. Each frame takes eight samples through a 126° shutter. The four checks cover 12,000 decoded frames and 312 fresh stills. Compare the head turn from both cameras and watch the lens slow down as the feet settle.

The camera names for `--only` are `return`, `return-shore`, `moon` and `moon-shore`. Use `--returns --assemble` with the matching pack to rebuild the page. The ordinary moving links carry just the time to the browser. The fixed links keep the ledge and lens too.

### Into the light

Watch the same two visits across a pair of 1920 × 1080 panels. The camera frames the eye and bill on the left as the Witness comes in to land. Water and distant flight continue to the right. The two halves share one clock. The view from shore holds the camera still.

```sh
python -m screening.witness "$OUTPUT" --pair --binary "$PLAYER" --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --pair
```

Open **Into the light.html**. Try `#return/1026/flight`, `#moon/1419/shore/left` or `#return/2018/flight/right`. Press **P** to see the panorama or either half without interrupting playback. Press **C** to change camera. A bookmark keeps the selected half. **Continue live** carries that view into the [browser](../../FLIGHT.md#a-return-on-the-clock) and the PNG command draws the same part of the picture. The original film and the five stills for each camera always show both halves. The native playback command spans the current displays and fits the camera to their layout.

The four silent 3840 × 1080 films use the pace and shutter of The Return. The check reads all 12,000 frames at 768 × 216. For each of 312 independent pictures, the mean absolute error must stay below three levels in the whole picture and on each panel. The check records the two panel means after the full mean, peak and PNG digest. A single movie cannot measure the timing of two monitors. Use the [playback trials](../README.md#compare-live-players) to check delivery.

Use `--pair --assemble` to rebuild this page. The camera names for `--only` are `pair-return`, `pair-return-shore`, `pair-moon` and `pair-moon-shore`. The galleries use distinct filenames and can share one folder.

### The Long Return

Stay for three minutes. A single crow settles on the stone and looks across the inlet. After the bird leaves, watch the mist drift over the water. Look up again when the flock clears the pines.

```sh
python -m screening.witness "$OUTPUT" --long-return --binary "$PLAYER" --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --long-return
```

Open **The Long Return.html**. The moving camera starts on the ordinary clock at second 267. **From shore** holds the ledge in the foreground. Neither camera calls up The Great Crow. At 2:16.23 look for the shape of the Witness in the flock. Then watch the wings come apart.

Press **S** to switch between the two skies at the same frame. **Open Sky** plays the same three minutes without spectacles. The moving camera follows a different course. Choose the shore to hold the background still. **C** changes cameras and **P** cycles through the full width and either panel. Try `#return/8174/flight` and `#open/8174/shore`. **Continue live** and the native commands keep the choice of sky. Let the world run from the last frame to see what follows.

Each of the four silent 3840 × 1080 views runs for 10,800 frames at 60 fps. The first fifty seconds of the main pair keep the timing and framing of **Into the light**. The 126° shutter takes 64 samples per frame from 14 to 20 seconds and 128 from 32 to 36 seconds. At 20 and 36 seconds the recorder returns to eight. The extra samples keep the wing tips smooth as the bird lands, folds its wings and takes off. Live flight still draws one instant per frame.

Open **Beyond the film** for five glimpses of the next seventeen minutes. When `The Fjord.html` is in the same folder at assembly time, each picture takes you into live flight twelve seconds before the moment shown. The links follow the selected camera, sky and panel. Try **The Passage** at 15:21 from the moving camera, then press **S** in the gallery and open the same moment in **Open Sky**. Without the WebGL file each link opens the full-size still.

The checks decode all 43,200 frames and compare 896 independently rendered pictures, including both sides of every two-second join. They use the same whole-picture and per-panel limits as **Into the light**. The twenty pictures beyond the film have their own hashes and do not count towards these comparisons.

Use `--long-return --assemble` to rebuild the page. Choose `long-return`, `long-return-shore`, `open-sky` or `open-sky-shore` with `--only` to record one view.

#### One and Many

Compare the glance on the rock with the return of the same expression across the sky. **C** changes both cameras together. Press **The glance** for the two matching stills, then move one frame at a time with the arrow keys. Follow **On the ledge** or **Over the inlet** to see either picture in its full panorama.

Build the panorama first. Use its player, pack and the corresponding flight study working copy with the exported meshes and tracks. Allow 6 GiB for temporary pictures and the video. The [camera study](profiles.py) uses EGL to project the face, the native player for the exposures and FFmpeg with libx264 to record them. Build into a folder without an existing copy of this study.

```sh
python -m screening.profiles "$OUTPUT" --scene "$SCENE" --binary "$PLAYER" --pack "$PACK"
node screening/check-profiles.mjs "$OUTPUT"
python -m screening.witness "$OUTPUT" --long-return --assemble --pack "$PACK"
```

Open **One and Many.html**. Reassemble the 4K page as well to include the link there. The [controls check](#check-the-controls) simulates both motion preferences and follows the three links through all 480 frames.

The camera measures the near eye and bill on the perched mesh and the birds carrying those features in the formation. It follows twelve seconds of positions around each glance. The central eight seconds appear in the film. At the midpoint the eye is 38% across and 41% down each picture. The cameras match the eye-to-bill distance within 0.2% of the frame width. Both views track the head even when the underlying camera stays on shore.

One 2560 × 1440 frame holds all four 1280 × 720 views at 60 fps. The top row moves with the camera. The bottom row uses the shore camera. Each column has its own starting time in the visit. The recorder checks 44 independent still renders against the tracked crops, checks the encoded views against the same frames and decodes the whole film for repeated neighbours. The positions and comparisons are in `checks/one-and-many.json`.

#### Twenty minutes

Follow the flock long after the three-minute film ends. Choose **The Passage** at 15:21. Press **S** to keep the time and see Open Sky. Choose **From shore** to watch the birds against a fixed horizon, or **Enter live flight** to follow them. Both links need the matching WebGL study in the folder at assembly time.

Drag across the graph or step through it with the arrow keys. Every ten seconds a full 7680 × 2160 panorama shows the midpoint of that interval. The seven named moments use the panorama film’s shutter and composition. Their live links start twelve seconds before the picture. Bookmark a view to keep its sky, moment and measurement. Try `#return/8174/poses` and `#open/67351/power`.

When a film covers the selected instant, its link above the picture shows the time in the visit. Open **4K at 02:16** for the low brow or **Portrait at 18:42** for the bank. The film pauses on the same frame in the selected sky. A reduced motion preference chooses the shore camera. Outside the recorded passages, the film links return to the start of that sky.

From any of these films, choose **Twenty minutes** to inspect the ten seconds around the paused frame. The graph keeps the measurement you selected, even if you switched between the panorama and 4K or between landscape and portrait. It shows the midpoint of that interval. At a named moment it shows that exact instant in the panorama.

Build the panorama and record [the four visits](../README.md#twenty-minutes-across-two-displays) with its player and pack. The [reader](timeline.py) expects `visit-full-60`, `visit-quiet-30`, `visit-full-30` and `visit-quiet-60` under `$RUN`. To prepare the pictures separately before measuring, run the first command with `--stills-only` in place of `--runs "$RUN"`. Keep the renderer idle during each measured flight.

```sh
python -m screening.timeline "$OUTPUT" --binary "$PLAYER" --pack "$PACK" --runs "$RUN"
python -m screening.witness "$OUTPUT" --long-return --assemble --pack "$PACK"
cp screening/check-timeline.mjs "$TOOLS/"
node "$TOOLS/check-timeline.mjs" "$OUTPUT"
```

Open **Twenty minutes.html**. Reassemble each available film page with `--long-return-4k`, `--stillness` or `--stillness-portrait` in place of `--long-return`. Run the timeline command again after adding films. The [controls check](#check-the-controls) follows each picture and all three measurements in both skies. The pictures are separate renders at corresponding times. The graph uses presentation feedback and power samples from the live runs. See `checks/trace.csv` for the ten-second readings and `checks/visit.json` for the render hashes.

#### One 4K screen

The same visit also has a 16:9 composition. Watch the crow come down over the water at 00:17, then look at how much sky the flock occupies at 02:16.23. The player renders all 3840 × 2160 pixels as one view. It uses the same sky, time and camera cues as the panorama. The approach and departure use 128 samples per frame from 12 to 20 seconds and 32 to 36 seconds. On the ledge between them, 32 samples keep the feather edges steady as the camera moves. Other frames use eight. The shutter still covers 126° of each frame.

```sh
python -m screening.witness "$OUTPUT" --long-return-4k --binary "$PLAYER" --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --long-return-4k
```

Open **The Long Return 4K.html**. **S** and **C** work in both formats. Each page links to the other when it finds it at assembly time. Use the same output folder for both formats and assemble the first page again after recording the second. For example, if the panorama came first, run

```sh
python -m screening.witness "$OUTPUT" --long-return --assemble --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --long-return
```

The link opens the same frame, camera and sky. The panorama opens at full width. The 4K native command uses a single full-screen view and the browser adapts it to the window. Try a 16:9 window to keep the framing.

For a single recording, append `-4k` to the camera name passed to `--only`. The checks decode all four 4K films at 768 × 432 and compare 224 freshly rendered stills per film. Each picture must stay below three levels of mean absolute error on a scale of 0 to 255.

### The Stillness

Watch one crow cross a sky of suspended wings. The shot lasts 24 seconds. The moving camera approaches the flock. **From shore** keeps the mountains in view. Press **S** to return to the same moment in **Open Sky**, where the birds carry on flying.

```sh
python -m screening.witness "$OUTPUT" --stillness --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --stillness-portrait --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --stillness --assemble --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --stillness
node screening/check-witness.mjs "$OUTPUT" --stillness-portrait
```

Open **The Stillness.html** or **The Stillness Portrait.html**. Try `#still/720/flight` in portrait. Look at the feather on the lowered wing, then follow the bill towards the right edge. Choose **Landscape** to see how far the other birds spread across the sky. The link keeps your frame, camera and sky. **C** changes camera. Try `#open/720/shore` in both formats.

The two compositions use the clock from **The Long Return**. Their middle frame falls at 18:42.52 in that visit, frame 67,351 at 60 fps. The 3840 × 2160 version uses the same camera and exposure there as the last picture in **Beyond the film**. The 2160 × 3840 version frames the scene for an upright screen. The browser keeps that shape when you continue live. The native player fits the view to your screen.

Assemble **The Long Return** and its 4K version again after recording this pass in the same folder. The link below the five pictures in **Beyond the film** opens the 24-second recording with the same camera and sky. Use the pictures themselves to enter the moving world.

At 00:09.50 the flock fills the pass. At 00:12 the cyan feather turns towards the camera. At 00:14, look for the first movement in the surrounding wings. Press **S** to follow the ordinary crossing in the low sun.

The 126° shutter takes 64 samples per frame from 8 to 10 seconds and 14 to 16 seconds. Between 10 and 14 seconds it takes 128. Elsewhere it takes eight. The five photographs beyond the 4K film each use 128 samples. Their panorama counterparts use eight.

For `--only`, choose `stillness`, `stillness-shore`, `stillness-open` or `stillness-open-shore`. Append `-portrait` to any of these for the upright composition. Both formats record silent 60 fps video. The checks decode all 11,520 frames at 768 × 432 or 432 × 768 and compare fresh pictures on both sides of each recording boundary.

### The Awakening

Start in the last amber light. A dark bank rises above the ridge. Look for the first eye at 00:11.75. At 00:14 the bill tips down and the flock faces the shore. Both eyes blink just over a second later. Follow the birds out of the cheek as the shape comes apart.

The 32-second film begins at `#from=386529.55` on the [continuous flight](../../FLIGHT.md#watch). Place a matching **The Fjord.html** in the output directory before assembly for the live links. Use a fresh folder and the [native player and pack](../../../../engine/README.md#build).

```sh
python -m screening.witness "$OUTPUT" --awakening --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --awakening-desk --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --awakening --assemble --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --awakening
node screening/check-witness.mjs "$OUTPUT" --awakening-desk
```

Open **The Awakening.html** at `#gaze/0/flight`. Use **C** to watch from the rock or **S** for the same evening in **Open Sky**. At frame 840, choose **Across displays**. The link keeps the instant, sky and camera. Use **P** to step through both screens, the landscape on the left and the portrait on the right. Try `#gaze/922/shore/right` for the blink.

The single picture is 3840 × 1600. In **The Awakening Across Displays.html** a 1920 × 1080 screen starts 1480 pixels down the left side. A gap of 64 pixels separates it from a 1440 × 2560 screen. The flock turns high over the falls. The dark area outside the screens belongs to neither view. **Continue live** opens the selected crop in WebGL or restores the whole 3424 × 2560 landscape when both screens are selected. The live clock keeps going beyond the film. The [native launcher](../../lookout/README.md#watch-the-flock-gather) opens this visit with **9** and fits it to the current displays.

Each camera uses eight samples across a 126° shutter and sixteen from 00:10 to 00:20. The checks decode 15,360 frames across the eight films and compare 48 fresh stills per film, including both sides of each recording boundary. For the uneven pair, the check measures each panel separately as well as the whole image. [Follow the birds through the turn](../README.md#keep-the-flock-on-one-screen) and compare single instants from all three Vulkan players. The films show the composition. Live presentation timing needs a separate test.

### The Answer

Start **The Answer.html** at sunset and let all 2 minutes 40 seconds play. Watch the Witness flare its wings over the rock, then turn to look straight at you. Give the quiet water a minute. When a dark shape turns above the ridge, follow the line of the bill back up to the eyes.

| Time | Frame | What to watch |
| --- | --- | --- |
| 00:10.17 | 610 | The feet meet the rock. |
| 00:18.40 | 1104 | Two little points of sky show under the brow. |
| 00:27.45 | 1647 | The wings open and the crow pushes away. |
| 02:10.00 | 7800 | The first eye comes around. |
| 02:13.15 | 7989 | The flock looks down over its bill. |
| 02:14.50 | 8070 | The two eyes close. The wings keep beating. |

Press **C** to stay by the rock at the same instant. **Space** plays or pauses and the arrow keys step a frame at a time. Try `#answer/1104/shore` or `#answer/7989/flight`. Choose **Continue live** to carry that camera and time into [the WebGL flight](../../FLIGHT.md#watch). Press **6** in the live player to start the sunset again. **0** returns to the present.

**Across displays** opens **The Answer Across Displays.html**. Look for the single bird low on the left, then for the head of the flock above the falls on the right. **P** selects the lower landscape panel, the tall panel or the whole desk. Both films use the [same two screen rectangles](#the-awakening) as the earlier dusk visit. The still and the browser view keep the selected crop. The [native player](../../../../engine/README.md#the-answer) uses the actual Wayland layout.

Open **Beyond the film** for five later moments on the same evening. The pictures keep the selected camera. Each link opens the live scene twelve seconds before the picture, with the same panel selection. Without the WebGL page it opens the full PNG.

| Elapsed | Look for |
| --- | --- |
| 05:29.60 | Two streams thread past each other in the low light. |
| 09:00.13 | Follow the cyan feather through the suspended flock. |
| 12:02.70 | A whale turns above the cloud. |
| 16:12.33 | Wind parts the barbs of a feather. |
| 19:01.56 | A loose flock crosses the ridge under the moon. |

From the trial directory, use a fresh output folder. For live links, put the matching **The Fjord.html** in it first. Include **fjord** and **Fjord.pack** there to see the commands to resume flight or save a still. Install jsdom in the [tools directory](#check-the-controls) for the last two checks.

```sh
python -m screening.witness "$OUTPUT" --answer --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --answer-desk --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --answer --assemble --pack "$PACK"
cp screening/check-witness.mjs "$TOOLS/"
node "$TOOLS/check-witness.mjs" "$OUTPUT" --answer
node "$TOOLS/check-witness.mjs" "$OUTPUT" --answer-desk
```

Each of four films contains 9,600 frames at 60 fps. The camera takes eight samples across a 126° shutter in calm stretches, up to 128 during landing and takeoff, and 64 through the centre of the turn. The screening checks every decoded frame for repeats and compares 191 instants per film with fresh renders. These include both sides of each two-second recording boundary and each change in sampling. Each of the five later pictures uses 64 samples and has its own digest outside the recording. See [the live checks](../README.md#keep-the-flock-on-one-screen) for the three players and the positions of the birds.

### The Leviathan

In the staggered layout, some of the whale passes through the space above the landscape panel. Choose **Watch The Leviathan in ultrawide** below the five pictures to see the entire breach. The film holds the camera choice and opens on a single 3840 × 1600 frame. Try **C** as the fluke turns. From shore, the rock stays in the foreground.

Record both angles in the same folder as [The Answer](#the-answer). Assemble the two earlier pages again to make the link appear.

```sh
python -m screening.witness "$OUTPUT" --leviathan --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --answer --assemble --pack "$PACK"
python -m screening.witness "$OUTPUT" --answer-desk --assemble --pack "$PACK"
node "$TOOLS/check-witness.mjs" "$OUTPUT" --leviathan
```

The film begins 11 minutes and 50.70 seconds into the evening. It runs for 24 seconds at 60 fps with 64 samples across a 126° shutter. Frame 720 matches the third picture in **Beyond the film** on the single screen. The clock runs on past the last frame with **Continue live**.

### One Evening

Compare the landing, the answering flock, the suspended birds and the breach in **One Evening.html**. Each film begins twelve seconds before the marked instant. Select the middle picture to stop there. Press **1** for Native, **2** for Godot or **3** for Unreal. **C** changes between the moving camera and the rock. Use the arrow keys for individual frames.

Try `#arrival/720/flight/unreal` for the Witness, `#answer/720/flight/godot` for the flock and `#breach/720/shore/native` for the view from shore. The bookmark keeps the film, frame, camera and player. **Continue live** opens the same instant in WebGL 2.

Pause [The Answer](#the-answer) on **Blink** and choose **Compare this frame in three players**. Switch to Unreal, step back one frame and choose **This frame with a longer shutter**. Both links keep the instant and camera. On the mixed desk, **Compare this instant in ultrawide** opens the full view and the return link restores your panel. The links appear only where the films cover the same part of the evening.

All three hosts draw the same Vulkan scene at 3840 × 1600. Each frame samples one instant on the world clock. Use [The Answer](#the-answer) and [The Leviathan](#the-leviathan) for the native films with a longer shutter. Use [Lookout](../../lookout/README.md) for the separate engine lighting studies. Frame times in a recording say nothing about live playback speed.

Set the paths as in the [trial guide](../README.md). Give the Godot writer at least 2 GiB of scratch space. Use one output folder for the three players. Use the same codec throughout. Include `--codec h264_nvenc` on every invocation to use the hardware encoder.

```sh
python -m screening.evening "$OUTPUT" --engine native --binary "$PLAYER" --pack "$PACK"
python -m screening.evening "$OUTPUT" --engine godot --godot "$GODOT" --pack "$PACK"
python -m screening.evening "$OUTPUT" --engine unreal --unreal "$GAME" --pack "$PACK"
python -m screening.evening "$OUTPUT" --assemble --binary "$PLAYER" --godot "$GODOT" --unreal "$GAME" --pack "$PACK"
cp screening/check-witness.mjs "$TOOLS/"
node "$TOOLS/check-witness.mjs" "$OUTPUT" --evening
```

For links in both directions, assemble the feature films first, then **One Evening** in the same folder. Refresh each feature page you have with `python -m screening.witness "$OUTPUT" --answer --assemble --pack "$PACK"`, substituting `--answer-desk` or `--leviathan` for the other films.

For one recording add `--visit arrival`, `--visit answer`, `--visit still` or `--visit breach` with `--camera flight` or `--camera shore`. Assembly needs all 24 films. It checks the player, project, pack, camera, codec, timestamps and 60 fps colour format. It decodes 1,440 frames per film at 480 × 200 for comparison. It rejects repeated frames, keyframe gaps longer than one second and a frame whose mean absolute RGB difference from the native take reaches three levels out of 255. **Frame checks** opens the results. The five full-size pictures per film come from that film’s own video stream.

### Sunset Horizons

Open **Sunset Horizons.html**. Choose **The Witness** at 00:18.40 or **The flock** at 02:13.15. Press **C** to change cameras and **↑** or **↓** to change the layout. On a wide desk, try **J** to show the panel edges, select a panel and click an eye to see it at actual pixels. **Z** fits the picture again. **F** enters or leaves full screen.

Try **Triple 4K**, **Four 4K panels**, **5K between portraits** and **Landscape and portrait**. The camera has to keep each face away from the joins. The two moments may favour different panels. A black strip in the still represents a gap where there is no display. The live browser view shows the scene behind the gap as well.

From the trial directory, use the same player and pack as [The Answer](#the-answer).

```sh
python3 -m screening.sunset "$OUTPUT" --binary "$PLAYER" --pack "$PACK"
cp screening/check-horizons.mjs "$TOOLS/"
node "$TOOLS/check-horizons.mjs" "$OUTPUT" --sunset --films
```

Omit `--films` from the check if **The Answer.html** is absent. The generator draws 112 full-size stills across ten single and eighteen combined layouts. For every combined view it renders a second, uninterrupted picture with the same framing. It checks covered pixels and the eight pixels beside each interior edge and requires black gaps. The 8K picture and the four joined 4K panels have the same pixel dimensions and different framing.

The command below the picture reproduces the selected panel or the entire view. With **The Fjord.html** beside the gallery, **Continue live** keeps the time, camera and selected rectangle in the browser. **Return to film** opens the same instant in the wide recording. Reassemble the two film pages to link back to the gallery. These are virtual layouts and static comparisons. Physical output timing needs a separate check.

### The Almanac

Use **The Almanac.html** to find another morning or evening when the flock answers the Witness. The dates belong to the world clock. Try 28 February in the blue haze, 30 March with the light behind the headland or 18 September when the clouds break.

Choose a date with **↑** or **↓**. Use **←** and **→** to move from the look on the rock to the open water and on to the answering flock. **C** changes the camera without changing the time. Select the picture to open the original 3840 × 1600 PNG. Bookmark the page to keep the date, moment and camera together.

With **The Fjord.html** beside the book, **From the beginning** opens live flight about ten seconds before touchdown. **Continue live** joins at the selected picture. Both use WebGL 2. The world keeps going after the flock disperses. A browser preference for reduced motion selects the view from shore in the book and gentle flight in the live player.

Build the book from the trial directory. Use the same native player and pack as the film. The command needs Node, Python and the screening dependencies. It also works without the films.

```sh
python3 -m screening.almanac "$OUTPUT" --binary "$PLAYER" --pack "$PACK"
cp screening/check-almanac.mjs "$TOOLS/"
node "$TOOLS/check-almanac.mjs" "$OUTPUT"
```

The first run draws 60 stills. Later runs check their digests, the WebP copies, the schedule, the native player and the scene pack. Use `--assemble` to require a complete set. Reassemble the two [sunset films](#the-answer) to link to the book. If a build or the calendar changes, use a fresh directory.

`node screening/year.mjs` searches the first 365 days from the world origin at the start of 2026. It finds a direct look during a landing by following the axis of the bill at 60 Hz. It checks the live pose at the centre of each hold and looks for The Awakening at the next main gathering. It also counts sequences of six main gatherings, first by motif alone, then including direction, flight habit and the number of groups. This is a survey of the flight schedule. It cannot measure how often two passages look alike. Use the [recorded comparison](recurrence.py) for that question.

### Follow the light

Open **Follow the light.html**. For the first twelve seconds stay with **Catchlight**. When a wingtip reflects the sky, pause with **Space**. Press **C** to step out to **Both eyes**, **Wide** and **From shore** at that instant. Look for the same lowering brow in each view. At frame 922 the glints are gone. At 966 look for the other eye.

Each recording follows the same 32 seconds as [The Awakening](#the-awakening). It uses one instant per picture at 60 fps, the sampling used in the [live player](../../../../engine/README.md#follow-the-light-in-the-eyes). The recording clock advances in equal steps regardless of rendering speed. Use the [Wayland trial](../README.md#keep-the-flock-on-one-screen) to measure live delivery.

The films stop. **Continue live** carries the lens and time into the WebGL flight. Try `#turn/720/glint` or `#turn/840/brow`. The lens returns to the wide view by 26 seconds. **From shore** holds a fixed camera at the inlet for the whole visit. A reduced motion preference selects that view when there is no camera in the link. Reduced motion also changes the live flight.

Choose **Across displays** to keep watching at the same instant. In **Follow the light across displays.html**, press **P** twice to see the view on the tall screen. Try `#turn/966/glint/right` there. **One screen** carries the time and lens back to the single picture. For a much slower look at the moving feathers, see [Inside the gaze](#inside-the-gaze).

Start in the trial directory with a fresh output folder. For live links put **The Fjord.html** from a matching [flight build](../../FLIGHT.md#build) there first. The native player and pack in this folder enable the commands at the selected frame. Build both programmes before the last assembly to link the views in both directions.

```sh
python -m screening.witness "$OUTPUT" --follow --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --follow-desk --binary "$PLAYER" --pack "$PACK"
python -m screening.witness "$OUTPUT" --follow --assemble --pack "$PACK"
node screening/check-witness.mjs "$OUTPUT" --follow
node screening/check-witness.mjs "$OUTPUT" --follow-desk
```

The [control check](#check-the-controls) uses jsdom. The recording check decodes each picture, tests for repeats and compares the film with fresh stills, including the first and last frames on either side of the close move. The two-screen check also compares each covered panel separately.

#### Compare the lenses in 4K

In **Murmuration.html**, try `#film/catchlight/720/unreal`. Pause the film. Choose **Same frame · Both eyes** to pull back at the first glint while keeping the same renderer. Switch to Godot or Native. Choose **Nearest 4K still** and drag the divider over the brow. **View in film** takes you back to the instant of that still. Press **C** in the film to return to the fixed view from shore.

These are optional 3840 × 2160 takes in the [three-player screening](#build-the-screening). Each uses the same world clock as **Follow the light**. The players share the drawing path. The [separate lighting comparison](../../lookout/README.md#compare-four-treatments) uses the editors’ own materials and lights.

Start with Blue hour, the stills and the display captures from the screening build. Use one directory throughout. To add only the two new films and four stills per player, run the commands below in the trial directory. Keep the players and pack the same for all recordings.

```sh
python3 -m screening.images "$SHOW" --follow --binary "$PLAYER" --pack "$PACK" --godot "$GODOT" --unreal "$GAME"
python3 -m screening.capture native "$SHOW" --binary "$PLAYER" --pack "$PACK" --films catchlight gaze
python3 -m screening.capture godot "$SHOW" --godot "$GODOT" --pack "$PACK" --films catchlight gaze
python3 -m screening.capture unreal "$SHOW" --unreal "$GAME" --pack "$PACK" --films catchlight gaze
python3 -m screening.build "$SHOW" --films encounter catchlight gaze
```

To use just Native and Godot, leave out the Unreal recording and the `--unreal` argument. To inspect [live delays](#inspect-a-delay-in-live-flight), add `--playback "$RUN/eyes-live"` to the build after [measuring the two lenses](../README.md#compare-live-players).

### Inside the gaze

A point of light under the heavy brow breaks into hundreds of moving wings. Follow it to the other eye as the flock blinks. The three cameras share seconds 10 through 20 of [The Awakening](#the-awakening), played over half a minute.

Open **Inside the gaze.html**. Press **C** to change camera without losing a frame. **Space** pauses and the arrow keys move one picture at a time. A reduced motion preference starts on shore. **Continue live** opens the same instant in the wide WebGL study at ordinary speed. The live flight continues after the flock has dispersed.

| View | Bookmark | Look for |
| --- | --- | --- |
| Both eyes | `#turn/720/brow` | The bill drops and the two eyes meet the camera. |
| Catchlight | `#turn/966/glint` | Both eyes go dark. The crows keep flying through the blink. |
| Catchlight | `#turn/1095/glint` | Light returns on the far side of the face. |
| From shore | `#turn/1362/shore` | The head turns against the ridge. The camera stays still. |

The close views use a new projection for each exposure. The [camera](iris.py) tracks the median positions of the 820 birds in each eye. A smoothed path keeps individual wingbeats from shaking the lens. The offline renderer draws the 38,170 birds in this bank as articulated meshes. The tips of the flight feathers reflect the sky while the heads stay dark. The water keeps the softer distant reflection.

Prepare the [continuous scene](../../FLIGHT.md#build), including its Python environment, Node.js and a working OpenGL 4.3 EGL driver. Set `SCENE` to the prepared scene and `OUTPUT` to a new directory. Run from the trial directory. The copy of **The Fjord.html** supplies the optional live links.

```sh
mkdir -p "$OUTPUT"
cp "$SCENE/The Fjord.html" "$OUTPUT/"
for angle in brow glint shore; do
  python -m screening.iris "$SCENE" "$OUTPUT" --angle "$angle" || exit 1
done
python -m screening.iris_gallery "$OUTPUT" --scene "$SCENE"
node screening/check-witness.mjs "$OUTPUT" --iris
```

The [controls check](#check-the-controls) uses jsdom. The default H.264 take uses libx264 at 3840 × 1600 and 60 fps. Use `--codec h264_nvenc` for a supported hardware encoder. For a smaller study, use `--width 1920 --samples 4` for all three cameras. The full take samples sixteen instants in linear light across a 144° shutter. The world advances by 1/180 second per frame.

Each take decodes 1,800 pictures. The check renders 40 independent stills, reduces each to a fifth of its width and height and requires a closer match to its own frame than to either available neighbour. Seven stills per camera are kept at full size. The [gallery](iris_gallery.py) checks the eye paths, exposures, recording hashes and stills across cameras. Pass `--scene` to verify the recorded sources and assets against the prepared scene too. These are offline SDR films. See the [engine trial](../README.md) for real-time results.

## Full span

The left screen ends at the trees. The right screen reaches the water. In **The Great Crow**, follow the light under the brow as the flock lifts a wing. In **The Stillness**, follow the tips of the feathers beneath the cyan one.

The [comparison](span.py) uses two [native players](../../../../engine/README.md) with the same pack. Set `WINDWARD` to a separate build of revision `33f62af18b054422a97f59b241e516ae4e7c9549` and `PLAYER` to the current executable. Start with an empty output directory. To continue live, place the current [WebGL flight](../../FLIGHT.md) there as **The Fjord.html** before assembly. Add **CREDITS.txt** there to include a credit link.

```sh
python -m screening.span "$OUTPUT" --windward "$WINDWARD" --binary "$PLAYER" --pack "$PACK"
cp screening/check-span.mjs "$TOOLS/"
node "$TOOLS/check-span.mjs" "$OUTPUT"
```

Use `--codec h264_nvenc` for a compatible hardware encoder. The default uses libx264. To rebuild just the guide after adding the browser player or credits, run `python -m screening.span "$OUTPUT" --assemble --pack "$PACK"`. Assembly checks that each set of four films came from one player. The two players must differ and all eight films must use the same pack. If the directory contains **fjord** or **Fjord.pack**, those have to match the Full span player and pack. The [controls check](#check-the-controls) uses jsdom.

Open **Full span.html** and try the following views.

- `#great/480/flight/span/desk` opens at the turn. Press **B** for the earlier framing. Try **Whole canvas** to see what falls below the landscape screen. The film draws the entire 2784 × 1536 rectangle. **Both screens** shows the 1920 × 1080 left region and the 864 × 1536 right region aligned at the top. A narrow line marks their join. **Landscape** and **Portrait** isolate the individual views.
- `#still/210/shore/span/desk` shows the bank from shore. **C** changes camera at the same instant. **From start** plays the approach. **R** returns to the turn. Step with the arrow keys and pause to bookmark the current frame. A reduced motion preference starts on shore unless a bookmark selects the camera.
- **Continue live** keeps the time and camera. **Both screens** opens in a continuous WebGL canvas. An individual screen keeps its crop. **Before** uses the current browser renderer with no panel selected for the turn. **Full span** supplies the left screen for framing. **Open Sky** keeps the clock and lets the birds fly freely. Reduced motion can change that flight.

The Great Crow lasts 16 seconds and The Stillness lasts seven. Their middle frames coincide with frames 8,174 and 67,351 of [the same visit](#the-long-return). Both cameras use the world clock with no opening cue. Each film runs at 60 fps with eight exposures over 126° of shutter. The Stillness uses 64 exposures in the second before and after the central two seconds, which use 128. The check decodes every frame and compares 216 fresh pictures across the eight films. A film can show where a wing goes at a join. Check live presentation timing separately on the intended displays.

## Local players

To compare the live players from a paused film, build the [launchers](../players.py) in a new folder next to the screening. Use a simple name with letters, digits, underscores or hyphens. Include the native launcher and pack in the screening as described above. Run from the trial directory with Node and Python 3 available.

```sh
PLAYERS="$(dirname "$SHOW")/fjord-players"
python3 players.py "$PLAYER" "$PACK" "$GODOT" "$PLAYERS" --unreal "$GAME"
python3 -m screening.build "$SHOW" --players "$PLAYERS"
```

The [launch script](../play.py) opens Blue hour by default. A world moment without a cue opens the unprompted flight. For example, run `./Unreal --moment 91280 --at 812 --paused` from the launcher folder. Each launcher has `--help`. Native also accepts `--span`.

The launcher directory holds a native executable, the matching pack, the built Godot project and links to locally installed software. The Godot and Unreal programs must remain in place. The files and the separate settings for each player are for local use only. Omit `--unreal` when building without Unreal. The screening stores only relative command paths. The interactive films work independently of the launchers. To prepare a standalone screening, omit `--players`.

## Inspect a delay in live flight

To link the films with a [4K60 playback trial](../README.md#compare-live-players), supply its directory with the raw timing tables, logs and summary when building the screening.

```sh
python3 -m screening.build "$SHOW" --playback "$RUN/playback"
```

Open **Live frame times** below the matching films. Each bar gives the longest interval between pictures presented by the virtual compositor in a quarter second of the film. Amber marks an interval above 1.25 frame budgets. The white line follows the film position. Select a bar or **Peak** to pause the moving camera on the nearest recorded frame. With a bar focused, use the arrow keys, Home or End, then press Enter. The film shows the scene at the end of the gap. Its fixed cadence leaves out the delay.

Supply a separate `--repeat-playback DIR` for each further visit in order. Each visit must cover the same selected shots with the same players, pack, warmup, clock offset and refresh rate. Duration can vary. For a film with four visits, a link ending in `/visit-4` restores the last graph along with the paused picture. Try `#film/gaze/922/godot/visit-4`. Changing the visit keeps the film in place. The duration on the selector belongs to the full measurement. Only the stretch shared with the film contributes to the bars and figures.

The [builder](pacing.py) checks the pack, cue origin, actual mode, detail, pipeline counts and summary against the trial logs. It keeps intervals with both presentations inside the measured window and the film. A discarded frame can lengthen a gap. The p99 and counts use every retained interval, before grouping into bars. Their range can be shorter than the full playback trial. Blanks have no measurement. The display compares the same scene time across separate runs. It cannot measure decoding speed or physical scanout.

## Check the films

For a complete decode, run this after capture. Choose a new name for each report. The optional `--films` selection works as it does for the builder.

```sh
python3 -m screening.audit "$SHOW" "$SHOW/films.csv"
```

The [audit](audit.py) checks the capture records and orders packets by presentation time. It requires a keyframe at the start, an exact 60 Hz timeline and one decoded image per recorded frame. FFmpeg uses software decoding and area scaling to 480 × 270 RGB. It interpolates chroma at full output resolution during the BT.709 conversion so that the same grey maps to the same level at even and odd widths. Each difference is the mean absolute change across pixels and channels on a scale of 0 to 255. `identical` counts identical successive reductions. `biggest_step_to` names the second frame of the largest change, counting from zero. `pair_step` locates the largest difference between the encoded take and the matched native film in `paired_to`. The Cycles reference, join and long watch have no paired score.

For panoramas, the audit scales both the canvas and each panel to one eighth of the original width and height. At each frame it compares the corresponding region in the overview with the individual film. A 4K panel becomes 480 × 270. The portrait panel becomes 180 × 320. It rejects a mean difference above two levels on any panel at any frame. The [crossing check](../README.md#prepare) compares the original rendered pixels at the join before encoding.

Use these measurements to choose moments to inspect at full resolution. Fast flight, compression and a keyframe can all raise the score. A small mean can hide a visible local error. Check the eye, the tips of the primaries and the skyline in motion.

## From film to live flight

After building the screening, test the transition from a paused film back to the native scene. Use a new folder for the stills and summary.

```sh
python3 -m screening.handoff "$SHOW" "$RUN/handoff" --binary "$PLAYER" --pack "$PACK"
```

The [handoff check](handoff.py) renders selected bookmarks using the same cue, time and camera as the viewing guide. In Moonlit passage it uses the open world clock for both cameras at 0:24 and 3:21. It compares the native still with the corresponding frames of the available Vulkan films. A panorama uses a single canvas with the recorded panel layout. The check crops the still to compare each panel separately, including the portrait view. It skips the scaled overview and the independent Cycles take.

FFmpeg seeks to the preceding whole second, selects the requested frame and interpolates chroma at full resolution when converting BT.709 video to RGB. The check reduces both images to one quarter of each dimension by area and requires mean absolute RGB error below two levels of 255 and fewer than 2% of pixels above 12 in any channel. Look at the full-size still for fine detail. This test cannot establish what frame reaches a physical screen after a new process opens.

## Check the controls

The optional [viewer test](check.mjs) uses Node with jsdom 31.3.0 in a separate tools directory. Run it on a locally built screening that includes Blue hour. It opens the page in a simulated document, supplies media events and checks the selected frames, camera choices, comparisons and live links. Check decoding and motion separately on a video player.

```sh
cp screening/check.mjs "$TOOLS/check.mjs"
node "$TOOLS/check.mjs" "$SHOW"
```

Use the same tools directory to check [Horizons](check-horizons.mjs), [Sightlines](check-sightlines.mjs) and [Two flights](check-visits.mjs). Run from the trial directory. For the standalone gallery, omit `--films` and the last command.

```sh
cp screening/check-horizons.mjs screening/check-sightlines.mjs screening/check-visits.mjs "$TOOLS/"
node "$TOOLS/check-horizons.mjs" "$OUT" --films
node "$TOOLS/check-sightlines.mjs" "$OUT"
node "$TOOLS/check-visits.mjs" "$OUT"
```
