# The Fjord · Engine trial

Compare the [native player](../../../engine/README.md), [Godot](../godot/README.md) and [Unreal Engine 5.9](../unreal/README.md) with one pack, camera, world clock and draw list. The [Cycles film](../README.md) is a separate visual reference with its own light and flock simulation. See the [test plan](../../../PERFORMANCE.md) and [Phase II review criteria](../../../ROADMAP.md#ii--prove).

See the [15 December 2026 comparison](2026-12-15/README.md) for measured frame intervals, power, memory, flock density, moving joins and the limits of the virtual displays. The [passing crows](2026-12-15/README.md#the-passing-crows) use a separate revision of the art.

The [16 December supplement](2026-12-16/README.md) follows [one expression across the flock](2026-12-16/README.md#one-and-many), [an uneven desk](2026-12-16/README.md#full-span) and [twenty minutes across two 4K outputs](2026-12-16/README.md#twenty-minutes-from-the-landing). It also tests the effect of [staggering deadlines](2026-12-16/README.md#a-shared-clock-with-staggered-deadlines) at mixed refresh rates.

For a comparison of lighting and materials, [build Lookout](../lookout/README.md). The [live head turn](2026-12-16/README.md#the-turn-in-real-time) compares the native approach with a separately lit scene in the Unreal Development editor. The [Godot camera trial](2026-12-16/README.md#the-godot-camera-in-real-time) follows the same move in Forward+. The shared Vulkan trial uses the packaged Unreal player and the Godot bridge.

The [18 December Phase III playback record](2026-12-18/README.md) measures ordinary and natural 2,048-bird visits for twenty minutes at one virtual 4K SDR output. Both kept full detail and discarded no frames, but their 97.6% pacing result is below the 99% initial goal. The visits ran on an active desktop and do not close the quiet-machine or physical-display questions.

The [19 December playback record](2026-12-19/README.md) compares two versions of the [travelling turn](../native/evidence/flight/2026-12-19-return/README.md). It records both presentation intervals and the advance of the world clock between pictures. The revised player cleared the target in five twenty-minute visits. Later checks missed it at every count. [Recreate the tables](2026-12-19/README.md#repeat) from the archived readings or measure another build.

The [20 December record](2026-12-20/README.md) follows the [filmed launches](#measure-the-filmed-flights) and the same evening after a minute of steering. It includes [first pictures](2026-12-20/README.md#first-picture) and [the time gap between panels](2026-12-20/README.md#are-the-panels-showing-the-same-moment). [Rebuild the tables](2026-12-20/README.md#repeat) from the readings for 52 live visits.

The [repeat on a busy desktop](2026-12-20-load/README.md) pairs 23 short visits with [Linux pressure readings](2026-12-20-load/README.md#what-was-measured) for CPU, memory and I/O.

The [Waterfall trials](2026-12-21-waterfall/README.md) follow the flock through 17 live visits with spectacles off. Two of five twenty-minute visits met the pacing target after warmup. Compare [what reached each screen](2026-12-21-waterfall/README.md#across-two-screens) with [4K rendering times](2026-12-21-waterfall/README.md#rendering-the-filmed-sections-at-4k) for seven excerpts from both cameras.

[One minute on the inlet](2026-12-29-inlet/README.md) brings the six visits together in one player revision. [Fly or watch from shore](2026-12-29-inlet/README.md#watch-either-side). [Follow the lowest birds](2026-12-29-inlet/README.md#what-happens-to-the-line) through all nine seconds of two turns before and after encoding.

[The Passage opens](2026-12-29-passage/README.md) follows the lower edge of the ring as the near birds pass through. Compare [the camera in flight](2026-12-29-passage/Moving.mp4) with [the view from shore](2026-12-29-passage/Shore.mp4) and [follow the same birds through the turn](2026-12-29-passage/README.md#what-happened-to-the-flock).

[Reading the waterline](2026-12-29-waterline/README.md) follows the lowest birds in two turns, searches all 34 films for other dark strokes and [measures the reflections](2026-12-29-waterline/README.md#is-the-reflection-moving-too-fast) in Cove, Crosswind and June morning.

[Water in motion](2026-12-28-water/README.md) compares the same flight and fixed camera before and after the ripple change. [Sample the reflected light](2026-12-28-water/README.md#repeat) at 240 instants per second and check the results against the two full-camera studies.

[Above the water](2026-12-28-ridge/README.md) compares the high cloud against a denser calculation and follows eight low banks through a turn in both cameras. [Open a marked frame](2026-12-28-ridge/README.md#six-moments) in the native player or [repeat the measurements](2026-12-28-ridge/README.md#repeat).

## Check the calendar sky

Run `python3 check_calendar.py` here with Node.js and PyEphem 4.2.1 (the Python package `ephem`). The [comparison](check_calendar.py) runs the same [JavaScript](../../../worlds/fjord/source/river/calendar.mjs) used by the native player. It generates 2,500 dates and sites with a fixed seed and checks another 48 cases including polar observers, leap day and solar transits. It disables refraction, reconstructs the visible fraction of the Moon from two topocentric directions and integrates the area of overlap of the discs independently. It reports median and maximum errors. No location service, sky catalogue or astronomy library is required for playback.

Run `node --test ../../../worlds/fjord/source/river/calendar.test.mjs` for [geometry and framing checks](../../../worlds/fjord/source/river/calendar.test.mjs) without PyEphem. These include a daytime Moon, polar light, a source behind the observer, separate panel crops and the change from a directed Eclipse to an ordinary calendar flight.

## Prepare

For a visual comparison, [build an offline screening](screening/README.md) with the original Cycles take, the Vulkan players, moving and fixed views and a handoff to continuous flight.

Build the players from the same source revision. Use Python 3.11 or later with the [flight study dependencies](../../../worlds/fjord/source/river/requirements.txt). The graphics checks use Vulkan, the EGL reference uses Node and OpenGL, and the window checks use Sway, swaymsg and wtype. The harness starts its own headless compositor. It never changes the host display configuration.

Run here with `PLAYER`, `PACK` and `GODOT` set to absolute paths to the native executable, scene pack and Godot executable, `SCENE` to the [flight working copy](../FLIGHT.md#build) with current sources and bakes, and `RUN` to a new output directory outside Git. Leave the display, power settings and other GPU load unchanged during a comparison. Run one command at a time.

For all three players, set `GAME` to the [staged Unreal game](../unreal/README.md#build). The commands below include `--unreal "$GAME"`. Omit this option for a native and Godot comparison. The input is the executable in Binaries/Linux, with its adjacent bridge, cooked map and shaders. Keep private logs outside Git. Use trusted builds, packs and capture requests.

```bash
python3 -m unittest
mkdir -p "$RUN"
python3 compare.py "$RUN/images" --binary "$PLAYER" --pack "$PACK" --godot "$GODOT" --unreal "$GAME" --scene "$SCENE"
python3 walls.py "$RUN/walls" --binary "$PLAYER" --pack "$PACK"
python3 crossing.py "$PLAYER" "$PACK" "$SCENE" "$RUN/crossing"
python3 ../../../engine/tests/paths.py "$PLAYER" "$PACK" "$RUN/paths"
python3 ../../../engine/tests/wayland.py "$PLAYER" "$PACK" "$RUN/desktop"
```

- `compare.py` captures nineteen 1080p views, including both [close lenses](../../../engine/README.md#follow-the-light-in-the-eyes). Check the native image against EGL, then compare the whole frame and an unequal two-panel split with Godot and Unreal. The two visits on the ordinary clock keep the portrait within a 1103 × 900 rectangle on the right of the join. The engine comparison requires mean absolute RGB error under 0.6 on an eight-bit scale and fewer than 1% of pixels with any channel off by more than 12. Each player also compares its own split with its whole view using the limits from `walls.py`. Use `--check-only` with the image directory to repeat those checks on existing pictures.
- `walls.py` compares the native whole frame with separately rendered views. It checks black gaps, then measures the largest channel error per pixel across the covered area and along the eight pixels inside each join. Both regions must have fewer than 0.1% of pixels above five, with mean edge error under 0.25. Use `--check-only` with the image directory to check again without rendering.
- `crossing.py` follows the Witness through a dual 4K join at 60 fps with a moving camera and from shore. It projects the centre from the shared flight sampler, then checks 150 rendered frames per camera against the whole canvas. It tests the central 128 columns and the inner 16 separately. Add `--raw` to save a 2560 × 1440 RGBA8 crop at native scale for each camera. Allow 4.5 GB for the two clips.
- `paths.py` tracks identities and counts centres in view before occlusion. `wayland.py` checks changes to the output set, sleep, pause, input and process failure on virtual outputs. These checks cannot establish physical alignment, monitor power state or lock security.

### Follow a turn across displays

The [flight comparison](flight_panels.py) starts each steering flock at launch. It records five poses across the headland turn, the split and the approach to The Great Crow, from both cameras. It uses the [five panel layouts](shots.py) and the same checks as [the single-frame comparison](walls.py). Keep the 100 full-size PNGs outside Git.

```bash
python3 flight_panels.py "$RUN/flight" --binary "$PLAYER" --pack "$PACK" > "$RUN/flight.csv"
python3 flight_panels.py "$RUN/flight" --check-only > "$RUN/checked.csv"
cmp "$RUN/flight.csv" "$RUN/checked.csv"
```

Each row gives the time in seconds since launch. Compare the matching images in `whole` and `panels`. Both use the same portrait area, so a difference in framing cannot hide a join. The PNGs show offline rendering. Use the [live trial](inlet.py) to check presentation timing.

To follow the ordinary flock farther into the valley, select the three longer [takes](#measure-the-filmed-flights). Look for the low stream crossing the falls at 82 seconds and the Witness leaving the ledge at 144 seconds in `waterfall`. Compare the glide at 113 seconds in `overlook` with the ascent at 93 seconds in `climb`. These twelve moments produce 240 pictures. Repeat the same `--take` arguments when checking them again.

```bash
python3 flight_panels.py "$RUN/inlet" --take waterfall --take overlook --take climb \
  --binary "$PLAYER" --pack "$PACK" > "$RUN/inlet.csv"
python3 flight_panels.py "$RUN/inlet" --take waterfall --take overlook --take climb --check-only > "$RUN/repeat.csv"
cmp "$RUN/inlet.csv" "$RUN/repeat.csv"
```

For the same evening ten minutes later, use `--take clearing` alone in a fresh directory. It samples the approach at 10:31, the arch at 10:38 and the tail of The Gathering at 10:45. These three moments produce another 60 pictures. The flock starts steering at launch. Each render follows its path for more than ten minutes of world time.

Use `--take squall` to follow the flight as the rain clears. Compare the near silhouettes in thick cloud at 00:20, the crow overtaking the camera at 00:48 and the far flock crossing the Moon at 02:12. This flight uses seed 11322 and the changing weather at the inlet. From shore, look for the lower flock turning above the trees.

To check for a brief break in a moving flock, compare **every frame** across the middle of two 4K panels. Allow 2.4 GB of temporary space for the default reference strips, 7.6 GB for `climb` or 40 GB for the full twenty minutes of `clearing`.

```bash
python3 flight_panels.py "$RUN/flight" --motion --binary "$PLAYER" --pack "$PACK" > "$RUN/moving.csv"
```

By default the test covers the three short [flights](#measure-the-filmed-flights) from both cameras at 30 fps. Each row measures the central 128 columns of the 7680 × 2160 picture and the inner 16 columns at the join, using the [same limits as the Witness crossing](crossing.py). The frame number starts at zero on launch. Of the 8,700 frames, the 7,680 marked `in_film` fall inside the measured flights. The others are the lead-ins.

Watch [The split and Headland across two screens](../native/evidence/flight/2026-12-20-span/README.md) and compare [the uncompressed edges](../native/evidence/flight/2026-12-20-span/README.md#at-the-join). The clips show both views together at reduced size.

### Measure the filmed flights

Use `--take` to start the live player with the flock, seed, weather and timing of a [recording](../native/evidence/flight/2026-12-19-return/README.md). The birds steer throughout the lead-in. Starting at the cut would put different birds in front of the camera.

| Take | Lead-in | Measured flight | Steering birds | Spectacles |
| --- | ---: | ---: | ---: | --- |
| `headland` | 13 s | 28 s | 8,192 | Off |
| `split` | 4 s | 28 s | 2,048 | Off |
| `crow` | 0 s | 72 s | 2,048 | The Great Crow |
| `waterfall` | 0 s | 152 s | 2,048 | Off |
| `overlook` | 0 s | 172 s | 2,048 | Off |
| `climb` | 0 s | 228 s | 2,048 | Off |
| `squall` | 0 s | 150 s | 2,048 | Off |
| `clearing` | 0 s | 20 min | 2,048 | Off |
| `evening` | 0 s | 20 min | 2,048 | Scheduled |
| `open` | 0 s | 20 min | 2,048 | Off |

The report covers the full takes. The shorter headland excerpt begins 11 seconds into the measured turn. The Great Crow excerpt begins nine seconds into `crow`.

```bash
python3 inlet.py "$PLAYER" "$PACK" "$RUN/turn" --take headland --layout uhd
python3 inlet.py "$PLAYER" "$PACK" "$RUN/shore" --take headland --layout uhd --locked
python3 inlet_report.py "$RUN/timing" "$RUN/turn" "$RUN/shore" --archive
```

Change `--layout` to `pair` for two virtual 4K outputs. For a separate visual check add `--views` to sample the first output during playback. These grabs can disturb timing. The [offline comparison](#follow-a-turn-across-displays) captures exact frames.

On Linux with [pressure stall information](https://docs.kernel.org/accounting/psi.html), add `--pressure` to either visit. Once a second, `process.csv` records how long at least one task anywhere on the system waited for CPU, memory or I/O. The three `*_some_us` counters start at zero at the first reading. In `resources.csv`, the corresponding percentages use the elapsed sample time after the lead-in. Waits can overlap. The [earlier repeat](2026-12-20-load/README.md) measured the whole command including startup and shutdown. Neither measure identifies which task waited or caused a pause.

Add `--diagnostics` to both visits for the player's per-submission phase timings in `diagnostics.csv`. Match by `submission`, since GPU results can arrive out of order. The `--archive` option in `inlet_report.py` retains this table for traced visits. Keep the log destination the same throughout a comparison.

The [Open Sky desktop load comparison](2026-12-29-pressure/README.md) repeats one moving 4K60 flight with and without a background video encode. Rebuild the eight visits from the archive to compare presentation gaps, steering steps, GPU times and system pressure after the first minute.

If a stall interrupts the one-second process or power readings, keep that visit separate and rerun the pair. Use `--timing-only --archive` on the interrupted visit to preserve its frame times, hitches and original readings without estimating resource use. This still requires complete presentation feedback for the measured window. The ordinary report rejects late samples.

The filmed flights have no saved weather clock. Their `weather_steps` field is empty. Omit `--take` for the usual visit with a fresh persistent clock and a minute of warmup. Its measured stretch starts at the same world time as `evening`, with a flock that has already been flying for a minute.

Compare [Eco and Balanced at 4K](2026-12-27-profiles/README.md) with the two settings that change just the frame cap or the flock size. The archived measurements include three five-minute repeats and twenty minutes for each combination. Use the [individual hitches](2026-12-27-profiles/hitches.csv) and [minute totals](2026-12-27-profiles/minutes.csv) to see how much time a single long delay can take.

The [27 December playback record](2026-12-27-shore/README.md) compares two such twenty-minute visits on one virtual 4K screen. Rebuild the presentation, motion and power tables from the archived readings or compare the same thirty seconds around each of six scheduled events with spectacles on and off.

With [the camera fixed at 1080p](2026-12-28-fixed/README.md), compare the same passages at 30 and 60 fps. Use the archived readings to separate the time waiting for a picture from the step the birds take between pictures.

### Record without keeping raw frames

A minute of raw 1080p video at 60 fps takes 30 GB. [take.py](take.py) sends each picture straight to FFmpeg and keeps its SHA-256. Give it a new folder, then the player’s `record` options after `--`. Here `ridge.json` is a [scene saved in Studio](../../../studio/README.md#share-an-opening).

```sh
python3 -BS take.py record "$PLAYER" "$PACK" "$RUN/ridge" -- \
  --replay ridge.json --from-launch --at 94 --size 1920x1080 --fps 60 --frames 480
python3 -BS take.py check "$PLAYER" "$PACK" "$RUN/ridge"
python3 -BS take.py replay "$PLAYER" "$PACK" "$RUN/ridge" | your-comparison
```

The folder holds `film.mp4`, `frames.csv`, the options and digests in `take.json`, a copy of any replayed scene and `player.log`, which names the graphics card. `check` draws the take again and compares every frame. `replay` also writes the raw pictures to standard output, each one after its checksum matches. From Python, `take.replay` yields the same pictures one at a time.

Keep the player and pack with the take, or make sure their digests lead to an archived copy. The replay stops at the first frame that differs. A different graphics card or driver may round some pixels differently. The same machine occasionally does too, [by one colour level in the cases measured](2026-12-29-replay/README.md), so repeat a failed check before treating it as a change. Options that write other files or depend on saved weather, a private location or today’s date are refused.

### Compare the same pictures across builds

The [loading comparison](2026-12-27-replay/README.md) repeats the two idle openings and both full flights with both cameras. Use [replay_pixels.py](replay_pixels.py) with Python 3.11+ to compare the raw RGBA output. The table records a pair of hashes and counts the changed pixels in each group of pictures, including differences on a repeat of the same player.

#### Draw one picture repeatedly

To isolate small differences, hold the opening of the ordinary evening at world second 165900. This [check](held_picture.py) uses the same trusted player and pack throughout. From this directory run the following with a fresh output name.

```sh
python3 -BS held_picture.py "$PACK" "$PLAYER" > held.csv
```

By default it draws the view from shore 4,096 times at 1920 × 1080. Add `--camera moving` to hold the starting view of the other camera. Try `--single-sample` to check the foreground with one sample per pixel. Use `--draws` for 2 to 8,192 pictures.

Each `--sample-at` offset is a quadrillionth of a second larger than the last. At this opening, adding any of them to the native 64-bit clock gives **exactly** the opening time. The check verifies this arithmetic, then runs `track` and requires identical times, counts and sampled bird paths before starting a separate raw recording. The survey covers a sample of the flock.

Each row covers consecutive identical RGBA pictures. Draws count from zero. The SHA-256 covers one complete picture in row order. Pixel counts and peak RGB difference compare **one picture** in that run with the first draw. Check that the run lengths sum to the requested number of draws. A difference returns a nonzero status after the table. A short recording, a changed survey or an unsuccessful player also fails the check.

See [four evenings and one held picture](2026-12-29-replay/README.md) for a comparison with both cameras and the recorded limits of the byte check.

### Measure changes in light

Compare [The Eclipse and The Passage](../native/evidence/flight/2026-12-28-softer/README.md) from shore and in flight. The films show ten seconds of each treatment. The measurements cover twenty seconds and include the scheduled opening by moonlight.

Use [check_soft_light.py](check_soft_light.py) with Python 3.11+, NumPy and a player with [softer light](../../../engine/README.md#soften-light-changes). Give it the player and pack paths. For the comparison, use an earlier player that reads the same pack. Write the tables to an empty review directory.

```sh
python3 -B check_soft_light.py "$PLAYER" "$PACK" > "$RUN/changes.csv"
python3 -B check_soft_light.py "$PLAYER" "$PACK" --panels > "$RUN/panels.csv"
python3 -B check_soft_light.py "$PLAYER" "$PACK" --moonlight > "$RUN/moonlight.csv"
python3 -B check_soft_light.py "$PLAYER" "$PACK" --compare "$EARLIER" > "$RUN/defaults.csv"
```

The first table covers twenty seconds at 960 × 540 and 30 fps for each camera, light setting and direction. The script measures the mean across each raw frame and in each quadrant. It uses the same Rec. 709 weights before and after decoding each sRGB channel. The first series is luma in code values from 0 to 255. The second is relative luminance from 0 to 1. A one-second step spans 30 intervals. The start frame is zero-based. These readings do not establish a physical brightness or flash limit.

`--panels` compares a 417 + 543 pixel split with the full picture at twelve instants. The [crossing check](crossing.py) limits the error in strips 128 and 16 pixels wide around the join. The table also gives the largest channel difference over the whole picture and the first pixel where it occurs, from the upper left.

The last two commands report even a single changed pixel and exit with status 1 after writing the complete table if any pictures differ. Player 2 is a repeat of the first run. With `--moonlight`, player 3 enables softer light in the scheduled Passage. With `--compare`, player 3 uses the earlier build with the original lighting on all eight flights.

### Watch Water and Ridge

Follow the light on the inlet or climb above the cloud. Each of the [two Studio collections](../../../studio/scenes/README.md#water-and-ridge) has six twelve-second shots. The two cameras share the same clocks, flock and weather. The first two Ridge chapters cover one flight over the pass, from 91 to 115 seconds after launch.

[Before dawn](2026-12-29-dawn/README.md) follows six moments in [Quiet](../../../studio/scenes/README.md#quiet) from Long evening with spectacles off. In the full films each cut starts six seconds before its mark. The first five marks are the midpoints of the quiet passages on **R** in the [uncut films](#watch-twenty-minutes-from-either-camera). The sixth falls at `19:40:00`.

For the included six-second excerpts, run `python3 -BS review_selections.py --quiet` here with ffprobe and mpv with Lua support. Each illustration comes three seconds into its chapter. **C** switches cameras at the same frame. Try **6** and **P** for the flocks in the first light.

Use the [native player and pack](../../../engine/README.md#build), Python 3.11+, FFmpeg with libx264, ffprobe and mpv with Lua. From this directory, make any pair of silent 1920 × 1080 films at 30 fps in a fresh folder outside Git. The shorter [water](2026-12-28-water/README.md) and [cloud comparisons](2026-12-28-ridge/README.md) show the earlier and revised details together. These longer films show the whole picture from the player you choose.

```bash
python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/Ridge" --ridge
python3 -BS review_selections.py "$RUN/Ridge" --ridge
python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/Water" --water
python3 -BS review_selections.py "$RUN/Water" --water
python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/Quiet" --quiet
python3 -BS review_selections.py "$RUN/Quiet" --quiet
```

The first picture is from shore. Press **Space** to play, **C** to fly with the birds, **1–6** to choose a shot or **P** to pause on the illustration.

If **?** shows **G**, press **G** and type part of a name. In Ridge try `dark` or `ribbon`. The list gives the number key and the time of the picture in its original flight. **Enter** pauses there with the camera you chose. **Esc** returns to your place and resumes if you were playing. This works in all the short films with chapters on mpv builds with `mp.input.select`.

Press **L** to repeat the shot. Change chapters to repeat another. Press **L** again to play through. With repeat on, **,** and **.** step through the ends of the shot and back around. This also works in Ten flights and After rain.

- **Ridge** opens on The Divide. Watch the cloud below the peaks. Choose **3** for Dark water and **4** for White ribbon. Follow the lowest birds through the turn.
- **Water** starts over Glass inlet. Try **2** for Sunset, **3** for Moon path or **5** for the reflection under the wing in Crosswind. The Sunset illustration comes 1.5 seconds after launch. All other illustrations in the full films are six seconds into their chapter.
- **Quiet** opens under the Moon. Press **2** for Treetops, then **P**. Look for the birds just beyond the last spruce on the left before pressing **C** to see the stars through the spruce. Choose **6** for Daybreak.

Add `--studio "$STUDIO/Studio"` to any of these viewer commands for a trusted [Studio launcher](../../../studio/README.md). Press **Ctrl+T** to open the current flight and time. Choose **Open paused**. **Space** keeps flying past the cut. For a still or a new clip, press **Enter** or **Ctrl+R** in the film. The viewer passes the original scene and camera, including the distinct marks for The Divide and Over the valley.

Use [the viewer check](check_selections.py) to compare decoded pictures and Studio requests. The [live check](check_marks.py) compares both virtual mirrors and an F12 picture with the uncompressed frame that went to the encoder. Replace `Ridge` and `--ridge` with `Water` and `--water` or `Quiet` and `--quiet` for the other collections.

```bash
python3 -BS check_selections.py "$RUN/Ridge" --ridge
python3 -BS check_marks.py "$PLAYER" "$PACK" "$RUN/Ridge" --ridge
```

To follow **Ctrl+T** into [the packaged Studio](#keep-the-films-and-studio-together) and back, use a trusted kit with the matching player. The [handoff check](check_handoff.py) starts a private headless Sway session for each picture. It needs the Studio dependencies, FFmpeg, ffprobe, mpv with Lua, Sway, wtype and grim. No viewer or test keystrokes go to the current desktop.

```bash
python3 -BS check_handoff.py "$RUN/Fjord" --ridge --scene dark-water-shore
python3 -BS check_handoff.py "$RUN/Fjord" --water
python3 -BS check_handoff.py "$RUN/Fjord" --quiet --scene treetops-shore
python3 -BS check_handoff.py "$RUN/Fjord" --weather --scene after-rain-moving
python3 -BS check_handoff.py "$RUN/Fjord" --ten --scene 06-crossing-shore
python3 -BS check_handoff.py "$RUN/Fjord" --light --scene eclipse-original-shore
python3 -BS check_handoff.py "$RUN/Fjord" --passage --scene Shore
```

Omit `--scene` to check every illustration in the chosen programme. These seven programmes have 78 pictures. The [four longer selections](#watch-from-the-first-frame) add another 46. [Long evening](#watch-twenty-minutes-from-either-camera) and [The Last Bird](#follow-the-last-bird-from-a-mark) have separate checks because their folders have no illustration files.

The check pauses on the illustration, turns on repeat for chaptered films and chooses **Open paused** in Studio. It compares the virtual screen with the uncompressed encoder input. After **Esc** and closing Studio, the same film must still be paused and silent, with the same decoded picture and repeat interval. The two frame columns count from zero at 30 fps, first from the beginning of the film, then from the beginning of the flight.

In the [28 December comparison](../native/evidence/pair/2026-12-28-harbour-void.md), each of the 24 pictures matched the film input on both builds, through Studio and directly on two mirrored outputs.

### Watch ten flights

To try the [viewer](review_selections.py) without rendering, start with the [eight short lighting films](../native/evidence/flight/2026-12-28-softer/README.md). From this directory, use Python 3.11+, ffprobe and mpv with Lua support.

```bash
python3 -BS review_selections.py --light
```

The picture opens paused on The Passage. Press **C** to watch from shore. **L** changes the light, **E** and **P** switch between The Eclipse and The Passage, and **A** pauses on the moment illustrated in Studio. Press **Space** to play, **R** to return to the start, **I** to see the view and time, **F** for fullscreen or **Q** to quit. Pause before switching to compare the same frame. The light and speed of the films stay as recorded.

For a longer look, the [edit](selections.py) pairs two silent two-minute films. Each starts at dawn and makes ten stops in the fjord. Every shot lasts twelve seconds. The [recorder](render_selections.py) also makes the eight full-length lighting comparisons, twenty seconds each. Both use a [native player and pack](../../../engine/README.md#build), Vulkan and FFmpeg with libx264. Choose a directory outside Git with at least 2 GB free and use a fresh name for each set.

```bash
python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/ten"
python3 -BS review_selections.py "$RUN/ten"
python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/light" --light
python3 -BS review_selections.py "$RUN/light" --light
```

**Ten flights** starts on shore. Press **C** for the moving camera. Use **1** through **9** and **0** to choose a flight or **Page Up** and **Page Down** to move between chapters. **P** pauses in the middle of a shot. **R** restarts it. The two cameras share a clock. The choice of camera can affect nearby passes.

| Key | Flight | Time of the picture in the original flight |
| --- | --- | --- |
| 1 | June dawn | 0:06:00 |
| 2 | Winter narrows | 0:16:00 |
| 3 | Spring thaw | 0:26:00 |
| 4 | Last light | 0:19:15 |
| 5 | The Great Crow | 0:09:18 |
| 6 | The crossing | 17:40:09 |
| 7 | Beyond the trees | 6:00:00 |
| 8 | The Passage | 0:57:00 |
| 9 | The Eclipse | 0:15:00 |
| 0 | The Last Bird | 13:36:00 |

At **0**, the moving camera follows The Last Bird. From shore, **I** identifies the view across the inlet. Both films keep the same chapter title and time.

The crossing and Beyond the trees use Long evening with spectacles off. The fixed view of the crossing looks closer, at 160% zoom, 60% across and 70% down. The Passage and The Eclipse in the edit use the ordinary schedule with softer light. The lighting comparisons use directed flights.

Add `--studio "$STUDIO/Studio"` with the path to a trusted [Studio launcher](../../../studio/README.md) to any viewer command above. Press **Enter** or **Ctrl+S** for a still, **Ctrl+R** for a clip or **Ctrl+T** to [fly on from that frame](../../../studio/README.md#watch-from-a-picture). For example, try **6**, **P**, **Ctrl+T** in Ten flights. Choose **Open paused** and wait for the bank to cross the waterfall. Press **Space** to follow the birds past the end of the shot. The time is minutes, seconds and frames at 30 fps, counted from the launch of the scene. A clip continues that flight past the next cut. **,** and **.** step one frame each way. The [controls](review_selections.lua) also restore the first five seconds omitted from the short lighting films when reporting a time or opening Studio. Studio checks the scene and honours your comfort settings before a preview or save.

These are offline renders at 1920 × 1080, 30 fps, limited-range BT.709. Each folder contains the films, the settings in `scenes` and a PNG for each mark in `pictures`. The PNG comes from the frame sent to the encoder. H.264 changes some colours. The recorder joins chapters without encoding again, checks all picture timestamps and writes credits, source notices and checksums. Run `sha256sum --check SHA256SUMS` inside the folder to check your copy.

The [playback check](check_selections.py) uses the same arguments as the viewer, omitting `--studio`. For example, run `python3 -BS check_selections.py --light`. It decodes each film alone, checks switched pictures against those decodes and verifies the filenames and timecodes sent to a test launcher. It opens no windows.

### Compare the weather

From this directory, run the viewer with Python 3.11+, ffprobe and mpv with Lua. The [two short films](../native/evidence/flight/2026-12-28-rain/README.md) are included. Each has three twelve-second chapters. Press **Space** to play or pause. Press **W** to switch between the first three visits at the same time into each flight. Compare the direction of the flock against the same mountains. Press **C** to change cameras.

```bash
python3 -BS review_selections.py --weather
python3 -BS check_selections.py --weather
```

For all six visits, use the matching [native player and pack](../../../engine/README.md#return-after-rain), Vulkan and FFmpeg with libx264. Choose a fresh destination outside Git. Each visit lasts 24 seconds in the full films. Run the third command to check both films in mpv without opening a window.

```bash
python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/After rain" --weather
python3 -BS review_selections.py "$RUN/After rain" --weather --studio "$STUDIO/Studio"
python3 -BS check_selections.py "$RUN/After rain" --weather
```

Use **1** through **6** or **Page Up** and **Page Down** to choose a visit. **P** finds its [illustrated time](../../../studio/scenes/README.md#weather). **R** restarts the chapter. **I** shows the time in the original flight. Use **,** and **.** to step through a wingbeat. **W** leaves the three closer views alone. Try **4**, **P**, **C** for the Witness in Wet ledge, **5** from shore for the spray or **6** for the sunlit bank.

With a trusted [Studio launcher](../../../studio/README.md#make-a-local-review-copy) supplied by `--studio`, **Enter** or **Ctrl+S** opens the still editor and **Ctrl+R** opens the clip editor at that frame. **Ctrl+T** opens **Watch from** and waits for you to choose **Open paused**. The weather minute stays with the scene. The editor time counts from the start of the selected visit. Studio keeps your [comfort settings](../../../studio/README.md#keep-comfort-settings). The recorded films keep their own camera, speed and light.

### Watch twenty minutes from either camera

Use [long_visit.py](long_visit.py) for four **offline** films of the `evening` and `open` launches. Each lasts twenty minutes with thirteen chapter marks. The same chapter times lead to a spectacle or to the water and birds that take its place. Compare the sky at 00:57, the water at 09:30, the bank at 11:22 and the return to the shore at 13:42. For a full viewing, let each take run without seeking.

Use Python 3.11+, the [native player](../../../engine/README.md#build), Vulkan, FFmpeg with libx264 and ffprobe. Choose a new destination with several GB free for the finished films and a temporary copy of one take. Keep the recordings outside Git.

```bash
set -euo pipefail
for take in evening open; do
  python3 -B long_visit.py "$PLAYER" "$PACK" "$RUN/films" --take "$take"
  python3 -B long_visit.py "$PLAYER" "$PACK" "$RUN/films" --take "$take" --locked
done
```

Each MP4 comes with a [Studio scene](../../../studio/README.md#share-an-opening) for live playback. The script checks the scene with the player before recording, copies the video stream unchanged when adding chapters and checks the chapter titles, colour tags and every picture’s presentation time and duration. Each silent film has 36,000 pictures at 1920 × 1080 and 30 fps in limited-range BT.709.

All four flocks start at world second 165900 with Changing weather. These films share the launch settings of `inlet.py --take evening` and `--take open`. The [persistent visits](#measure-the-filmed-flights) warm up for a minute before this point and have their own weather. Only the live player can skip steering steps to recover from a stall. Keep film review separate from presentation and power measurements.

With all four recordings together and mpv with Lua support, run `./review_visit "$RUN/films"`. The [viewer](review_visit) opens paused on the fixed, natural flight. **Space** plays or pauses. Press **C** to switch cameras and **S** to add or remove spectacles. **I** identifies the view. Use **Page Down** and **Page Up** to move between chapters, **,** and **.** to step through a wingbeat, **F** for fullscreen and **Q** to quit. The [switches](review_visit.lua) seek to the current instant without altering the files. A decoder may take a moment to catch up. Pause first to compare individual frames.

Press **L** to repeat twelve seconds around the current picture. The repeat starts six seconds before that frame unless it needs to shift to fit at the start or end of the film. **Space** plays or pauses. **C** and **S** keep the same interval. **P** pauses on the chosen picture. Step with `,` or `.` to wrap from one end to the other. **J**, **G**, **R** and **B** move the repeat to a new picture. Press **L** again, change chapters or seek outside the interval to play through.

If **?** shows **J go to time**, press **J** and enter `13:36:10` to stop at the raised wing. Try **S** and **C** to compare the other views. The last pair of digits counts frames from 00 to 29. You can also type `13:36.333` or `816.333`. **Enter** pauses at the nearest 30 fps picture. Half frames round forward. The films run from `0:00:00` to `19:59:29`, so use a time before `20:00`. **Esc** cancels and resumes a film that was playing. Time entry uses mpv’s Lua `mp.input` module. The other shortcuts work without it.

Press **G** or **Shift+G** to pause at the next or previous spectacle time. All four films stop on the same six frames. Start with **S**, **C**, **G** to see The Passage at `0:56:29`. Compare the bank there with **S**. At `13:36:10`, only the moving camera with spectacles on follows The Last Bird. The fixed view stays over the inlet.

Press **R** or **Shift+R** in the full recordings to move forward or back among [five quieter passages](2026-12-27-quiet/README.md) without changing the view. Press **R** twice from the opening for the birds over the snow. See how much of that flight you can follow with each camera.

Press **B** or **Shift+B** to compare [five busy crossings](2026-12-27-crossings/README.md). From the opening, press **Shift+B** and **C** for a crow gliding in front of the bank at 17:40.3. The same flock occupies a much smaller patch of sky from shore.

To bring an individual frame into [Studio](../../../studio/README.md#save-a-still-or-a-clip), keep the four uncut films with their matching JSON scenes. Supply a trusted Studio launcher explicitly, for example `./review_visit "$RUN/films" --studio "$STUDIO/Studio"` with `STUDIO` set to the bundle directory. Press **Enter** or **Ctrl+S** to open Save still, **Ctrl+R** for a clip or **Ctrl+T** for Watch from. The film pauses. The editor opens on that camera and that frame, counted from the launch at 30 fps. Step with **,** and **.** before opening for a precise mark.

Studio checks the scene and applies your local comfort choices. Preview or save to draw a fresh picture from the scene. Neither the viewer nor Studio writes a capture on opening. The option needs the full twenty minutes because the excerpts begin partway into the flight.

Try `./review_visit ../native/evidence/flight/2026-12-27-evening` for the [twelve seconds around The Passage](../native/evidence/flight/2026-12-27-evening/README.md). These excerpts have camera and spectacle switches but no chapters or quiet stops. Run `python3 -BS check_viewer.py` to check both switches on the excerpts or `python3 -BS check_viewer.py "$RUN/films"` for the full recordings. The [check](check_viewer.py) uses software decoding with no display or audio output. It compares each switched picture with the picture decoded from that film alone. With the four full films, add `--player "$PLAYER" --pack "$PACK"` to check the stops against the [Studio guide](../../../studio/README.md#find-a-spectacle) for each opening.

### Check the spectacle times

Run the [picture comparison](check_guide.py) from this directory with Python 3.11+, the [player and pack](../../../engine/README.md#build), Vulkan and FFmpeg. The query reads the same scheduled turns as [Find a spectacle](../../../studio/README.md#find-a-spectacle) in Studio. Use a new directory for the optional `--keep` flag.

```sh
python3 -BS check_guide.py "$PLAYER" "$PACK" --keep "$RUN/figures" > "$RUN/figures.csv"
```

The comparison follows Long evening from launch through The Inversion at `19:14:14`. Three shorter openings start just before The Eclipse, The Leviathan and The Awakening. Each uses Changing weather, seed 9801, 2,048 steering birds and both cameras. To check just The Great Crow and the other scheduled turns from shore, add `--take evening --camera shore`. To try a short flight, use `--take eclipse`.

Each row compares a Studio still or the first frame of a recording from a marked scene with the corresponding picture in a recording from launch. By default the reference takes every steering step but draws only the opening and the selected pictures. Add `--continuous` to record every frame from launch through the last selected picture at 30 fps. The comparison reads raw video through a pipe and keeps just the selected frames in memory. Allow time to draw 34,635 frames per camera for Long evening. The last two columns identify the 1920 × 1080 raw RGBA frames by SHA-256. A mismatch gives a nonzero exit after the last row. These are offline checks. With `--keep`, open a JSON file in Studio and choose **Open paused** to try the same moment live.

### Follow The Last Bird from a mark

Play the [two included films](../native/evidence/flight/2026-12-28-guide/README.md) with `python3 -BS review_selections.py --last`. Use mpv with Lua support and ffprobe. Press **P** to pause at `13:36:10`, **C** to change cameras or **R** to restart. With `--studio "$STUDIO"` pointing to a trusted launcher, press **Ctrl+R** and choose [Place → Middle](../../../studio/README.md#place-a-moment-in-a-clip) for twelve seconds around the takeoff. Choose [Play clip](../../../studio/README.md#play-a-clip-before-saving), press **P** to revisit the turn and use **Save As…** to keep the new recording. **Ctrl+T** starts a live visit at the chosen picture after you select **Open paused**.

Run `python3 -BS check_selections.py --last` to compare both cameras with a separate player and check which scene and frame reach Studio. For the 1080p version, give either command the `last` folder of a [review kit](#keep-the-films-and-studio-together) after `--last`.

Choose **Long evening** with **Occasional** spectacles and the moving camera in Studio. In **Record clip**, set the duration to 30 seconds. Press **Ctrl+G**, select **Include approach** and choose **The Last Bird**. The start reads `13:30:10`. With the time still in place, switch to the fixed camera to follow the flock above the inlet through the same half minute.

The [comparison](render_approach.py) reads that time from the guide, saves a marked scene and checks its first 900 pictures against a separate flight from launch. Use a new folder for each view. Allow at least 8 GB free per running comparison for the uncompressed clip. From here, with the same tools as above and FFmpeg with libx264, run

```sh
python3 -BS render_approach.py "$PLAYER" "$PACK" "$RUN/flight" Moving --continuous
python3 -BS render_approach.py "$PLAYER" "$PACK" "$RUN/shore" Shore --continuous
```

For each camera, `guide.csv` gives the raw RGBA digest at every stop, including those outside the clip. The `stops` directory keeps the corresponding 1920 × 1080 RGBA bytes in row order. Compare these with the rows for that camera in `figures.csv`. In `frames.csv`, frame 0 is flight frame 24,310 and frame 180 is the instant of The Last Bird. The shore view has no stop at that instant. Omit `--continuous` to draw just the selected pictures and the opening.

The recorder makes a 1080p film and a 960 × 540 viewing copy from the marked recording. It checks their timestamps and reports any differences between the **raw** pictures before compression. Even one changed channel gives a nonzero exit. For each differing frame, `pixels.csv` lists every changed channel in the first 64 affected pixels, reading left to right from the top. Coordinates start at zero. The totals and peak differences in `frames.csv` cover the entire picture. Inspect the first differing pair of `.rgba` files, then delete them. The films are silent SDR. Keep the full-size films outside Git. Keep `SHA256SUMS` beside each `original.mp4` and its marked scene. The review kit uses the pair to catch a misplaced film.

### Listen to The Passage

Use mpv with Lua support and ffprobe. The [eight-second films](../native/evidence/sound/2026-12-28-passage/README.md) start paused and silent. From this directory, run

```sh
python3 -BS review_selections.py --passage
```

Press **M**, then **Space**. Try **1** for Flight, **2** for Shore or **3**, **4** and **5** for water, wind and wings alone. **M** turns sound off again. You can choose a track while silent. **C** keeps the mix and changes both the view and the listener. **R** restarts the eight seconds. **P** holds the wingbeat at `0:08:18`, 108 frames into the film. Use **I** to read the camera, time and chosen sound. A regular video player may start the MP4 with sound on.

Add `--studio "$STUDIO"` for a trusted launcher. Press **Ctrl+R** to start a new clip at the picture. The [sound for a new recording](../../../studio/README.md#add-sound-to-one-clip) is a separate choice.

Make the full 1080p comparison in a new folder outside Git with the [native player](../../../engine/README.md#build), matching pack, Vulkan and FFmpeg with libx264 and AAC. The recorder draws the picture once for each camera, then copies only the sound from five separate Studio recordings. Each film contains one picture track and five stereo tracks. Allow room for six temporary recordings.

```sh
python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/Passage" --passage
python3 -BS review_selections.py --passage "$RUN/Passage"
python3 -BS check_selections.py --passage "$RUN/Passage"
```

Omit the folder from the last command to check the included copies. The [check](check_selections.py) uses software decoding and null outputs. It compares paused pictures, active tracks, playback and Studio requests, including a change of sound on the last frame. The [viewer](review_selections.py) verifies the times and order of the AAC packets before assigning keys.

### Compare a live picture with a film

In the [first full comparison](../native/evidence/pair/2026-12-28-flight-void.md#what-reached-the-screen), 39 of 40 live pictures matched the original PNG exactly. The two mirrors and F12 agreed on all 40. In the [29 December check](../native/evidence/pair/2026-12-29-return.md), both builds matched all 78 illustrations through Studio and on the mirrors.

Use the full [Ten flights](#watch-ten-flights), lighting, [weather](#compare-the-weather) or [Passage](#listen-to-the-passage) folders. For each illustration the [comparison](check_marks.py) launches a [paused flight](../../../engine/README.md#continue-from-a-picture) on two private 1920 × 1080 Sway outputs at 60 and 120 Hz. It checks the same RGB bytes on both and in F12. Then it compares this live picture with the uncompressed picture from the recorder.

Use the [Wayland test tools](../../../engine/README.md#watch), grim, wtype and FFmpeg. Run from this directory. To check just one picture, add `--scene 06-crossing-shore` to the Ten flights command. Late pictures steer the full approach before opening any windows.

```sh
python3 -BS check_marks.py "$PLAYER" "$PACK" "$RUN/After rain" --weather
python3 -BS check_marks.py "$PLAYER" "$PACK" "$RUN/ten"
python3 -BS check_marks.py "$PLAYER" "$PACK" "$RUN/light" --light
python3 -BS check_marks.py "$PLAYER" "$PACK" "$RUN/Passage" --passage
```

Each row gives the scene, frame since launch at 30 fps, changed channel count, largest absolute difference out of 255 and SHA-256 of both row-major RGB pictures. A mismatch between the mirrors or F12 stops the check. Differences from the original PNG appear in the table and give a nonzero exit after the last row. Hardware and driver changes can affect the pixels. This checks the first paused picture. It cannot measure physical scanout or the cadence of a moving flock.

### Keep the last second of a live flight

[Watch one second in four](2026-12-28-rewind/README.md). Follow the late crossing from either camera, then look for movement in the last minute of the evening. The study traces both pauses back through the pictures that came before them.

Run the [mirror check](late_picture.py) with a standalone release player, matching pack and the Wayland tools above. Use a new folder for each visit. Allow 400 MB per flight for private readings and uncompressed pictures. Start with the shorter check to confirm both mirrors work.

```sh
python3 -BS late_picture.py "$PLAYER" "$PACK" "$RUN/short" --view moving --after 4
python3 -BS late_picture.py "$PLAYER" "$PACK" "$RUN/interrupted" --view moving --after 4 --stall-ms 250
python3 -BS late_picture.py "$PLAYER" "$PACK" "$RUN/open" --view moving
python3 -BS late_picture.py "$PLAYER" "$PACK" "$RUN/shore" --view shore
```

Watch from the opening, without a seek or a paused start. The moving camera has spectacles off. The fixed view from shore has them scheduled. Both use Long evening with Changing weather, 2,048 steering birds, Balanced and two private 1080p mirrors at 60 and 120 Hz. After the first submission the check waits 1,061.1 or 1,196 seconds respectively before asking the player to pause. `--after` accepts 2 to 1,197 seconds. Allow extra time for the independent approaches.

The check reads both mirrors and steps back thirty times with **,** before pressing **F12**. At each step it waits for a new picture to agree on both mirrors twice in a row. If the first step leaves both mirrors unchanged for four seconds, it goes straight to **F12** to check whether the player lost the time. The [time report](../../../engine/README.md#return-the-time-with-a-picture) must be one world second before the pause actually submitted on both displays. Use the returned flock for both cameras and a one-second recording. Compare the PNG, all thirty frames into FFmpeg, the pause one second later, the opposite camera and the reopened scene against separate approaches from launch.

Use `--stall-ms` to interrupt just the private player halfway through the wait. The compositor continues. The check looks for the gap in submissions on each mirror and reports how far the world advanced across it. Try 250 ms, then 750 ms in a fresh directory. This deliberately stops and resumes a child process. It cannot establish the cause of a hitch on a busy desktop.

The player can lose an exact time after skipping steering ticks. If it returns only the PNG, the check still compares the pixels with both mirrors, reports **PNG only** and exits with status 3. No scene or clip is inferred from the waiting time. Keep these capture visits separate from the [presentation measurements](#measure-playback-on-the-current-desktop).

#### Compare every draw from launch

For a replayable result, check [the raw clip and both ends of the second](compare_rewind.py) against a continuous recording. Give one or more complete visits with the same camera and spectacle schedule. This example draws the moving view once through the later pause, even if the two clips overlap.

```sh
python3 -BS compare_rewind.py "$PLAYER" "$PACK" "$RUN/short" "$RUN/interrupted" > "$RUN/comparison.csv"
```

The player draws at 30 fps from frame zero, including every picture before the mark. Only the requested comparisons are kept. Each visit contributes 30 RGBA frames sent to the encoder and one RGB screenshot at the pause. Frame numbers count from zero. The check returns a nonzero status for a mismatch. It needs no live windows. A late pause can require nearly 36,000 full-size draws.

For the encoded film, use the [decoded comparison](#check-the-saved-mp4-against-a-longer-film) as a separate check. In a quiet shot two neighbouring pictures can be closer to each other than to a second encode of the same picture.

### Watch from the first frame

Watch the [three Encounters](2026-12-29-encounters/README.md) without making a recording. Run `python3 -BS review_selections.py --encounters` from this directory. Press **2**, **P** for the whale and **C** to change cameras. The included films have eight seconds per shot.

In **Openings**, watch a minute with the spectacles off. Press **5**, **C** and **Space** to climb into the cloud through the rain. Press **P** for the wingbeat in Squall. Try **4** for June morning. On shore, the first frame is already the illustration. Switch cameras to see the whole inlet.

In **Seasons**, a bird slips between the winter cliffs. Press **3** to follow the spring waterfall. In **4**, wait for the bird on the ledge to leave. Compare the last two chapters to see the same headland in August and October. Each flight lasts 36 seconds.

**Figures** gives each of the [nine spectacles](../../../studio/README.md#choose-the-spectacles) forty seconds. Choose **1** for The Great Crow, **2** for The Eclipse or **3** for The Passage. Try **5**, **P** to find a moving bird in The Stillness. In **9**, press **C** to leave the view from shore and find the Witness on the rock.

**Encounters** follows three ordinary flights which start just before The Eclipse, The Leviathan and The Awakening. Each chapter runs for 36 seconds. Press **P** to stop at the time in the [Studio guide](../../../studio/README.md#find-a-spectacle). The other six turns in the moving guide occur in [Long evening](#watch-twenty-minutes-from-either-camera).

Use the same tools as for [Water and Ridge](#watch-water-and-ridge). Each recording folder holds two films and the exact opening and illustrated frame of each shot. Choose a fresh folder outside Git. From this directory run the following commands.

```bash
for name in openings seasons figures encounters
do
  python3 -BS render_selections.py "$PLAYER" "$PACK" "$RUN/$name" "--$name"
  python3 -BS check_selections.py "$RUN/$name" "--$name"
done
python3 -BS review_selections.py "$RUN/seasons" --seasons
```

Use the same programme flag with [check_marks.py](check_marks.py) or [check_handoff.py](check_handoff.py) to compare the illustrated frames with live playback. In the [review kit](#keep-the-films-and-studio-together), use **Tab** to choose the programme by name.

### Keep the films and Studio together

The [review kit](selection_kit.py) puts any of the thirteen programmes beside [a local copy of Studio](../../../studio/README.md#make-a-local-review-copy). Start with a trusted build record, its player and pack, and one or more of the full recording folders above. Use the same edition for all the scenes. Allow about 12 GB for a copy with every programme in addition to the recordings. The size depends on the encoder and edition.

From this directory with Python 3.11+, ffprobe and the [staging tools](../../../engine/README.md#stage-a-tested-pair), choose a fresh folder outside Git. Omit any programmes you do not have.

```bash
python3 -BS selection_kit.py "$RECORD" "$PLAYER" "$PACK" "$RUN/Fjord" \
  --ridge "$RUN/Ridge" --water "$RUN/Water" --quiet "$RUN/Quiet" \
  --weather "$RUN/After rain" --ten "$RUN/ten" --light "$RUN/light" \
  --evening "$RUN/films" \
  --last "$RUN/flight" "$RUN/shore" --passage "$RUN/Passage" \
  --openings "$RUN/openings" --seasons "$RUN/seasons" \
  --figures "$RUN/figures" --encounters "$RUN/encounters"
cd "$RUN/Fjord"
./Review
```

For a small kit with just **The Last Bird** and Studio, use only `--last`. Give the [moving and fixed recording folders](#follow-the-last-bird-from-a-mark) in that order. Run `./Review last`, press **P**, then **Ctrl+R** to put the raised wings in a new clip. The kit leaves out the raw frames and comparison files.

For just the sound comparison and Studio, supply only `--passage "$RUN/Passage"`. Start with `./Review passage`. Press **5**, **M** and **Space** for the wings, then **R** and **1** for the full Flight mix.

Move the whole folder together. The kit opens the first included programme in the order above. Use `./Review --help` to see the choices, `./Review quiet` for Before dawn, `./Review evening` for the four long films or `./Studio/Studio` to start with a live visit. Playback needs mpv with Lua support, ffprobe, Python and GNU `sha256sum`. Press **?** for the keys or **I** for minutes, seconds and frames at 30 fps.

With two or more programmes and an mpv build with `mp.input.select`, press **Tab** to choose a film. Use **↑** or **↓**, or type part of the name, then press **Enter**. The next programme opens paused with sound off. Press **Esc** or choose the current film to keep your camera, time, loop and sound. If the film was playing, it resumes. If **Tab** is missing from **?**, use `./Review` with a name from `./Review --help`.

When the kit includes **Long evening**, press **U** in a matching shot to open the uncut film. It starts paused and silent on the same flight frame, with the same camera and spectacles. A chapter repeat ends. Press **Space** to watch past the cut. The short and long films are separate encodes, so fine detail can differ slightly.

- In **Quiet**, choose any chapter and either camera. Try **2**, **P**, **U** to stay with the flock beyond the spruce.
- In **The Last Bird**, try **P**, `.`, **U** for the frame just after the wing rises.
- In **Ten flights**, try **7** or **0** from either camera. For **6**, press **C** to leave the close framing on shore. **U** pauses other shots in place. **Ctrl+T** can continue them live.

The launcher uses `mktemp -d` for one private view number and frame, checks Long evening and removes the temporary position. If **U** is missing from **?**, use **I** for the time and **J** in the uncut viewer where available.

Try **P**, **W**, **W**, **C**, **Ctrl+T** in After rain. **Watch from** should open nine seconds into the clearing, with four hours of weather and the moving camera. Press **↑** for the next frame. Choose **Save scene…** to [share the time](../../../studio/README.md#share-an-opening) with the opening. Choose **Open paused**, then tap `.` to advance a frame or press **Space** to fly on. **Esc** returns to Studio. Close that window to go back to the paused film.

To open the same wingbeat without the film, run `./Studio/Studio Studio/moments/after-rain.json`. The kit also includes marked scenes for Last light, The Stillness and the crossing at `17:40:09` in Long evening.

The builder checks the timing of every picture and chapter, compares each scene with a fresh opening and replays it with the staged player. For each selection made by [the recorder](render_selections.py), keep the pictures, credits and checksum list with the films. The long films from [long_visit.py](long_visit.py) have no source checksum list. The builder creates one for the copy. Compare the original recordings with their known digests before use. Timelines and settings alone cannot identify the pixels in a film.

On each launch and before switching films the viewer checks the tools, Studio and the chosen programme for accidental changes. It takes no scripts or executable paths from the recording folders. Use a trusted copy and keep new captures elsewhere.

To [check the film list](check_programmes.py), run `python3 -BS check_programmes.py "$RUN/Fjord"` from this directory with a trusted multi-programme kit and an mpv build with `mp.input.select`. The check uses private playback with no display or audio output. It compares the decoded picture after cancelling, checks that playback can resume and opens every programme from its neighbour.

To [check the uncut positions](check_uncut.py), run `python3 -BS check_uncut.py "$RUN/Fjord" --edges` with Long evening and one or more matching programmes. The check reads the installed scenes, decodes the uncut recordings separately and compares all four views at the first, illustrated and final frames of each matching shot. Omit `--edges` to check only the illustrated frames. Each switch reads the checksums again.

### Find a saved picture in the films

From the kit, open a [scene saved in Studio](../../../studio/README.md#share-an-opening) with `./Review --scene "My turn.json"`. For the flock above the water, try `./Review --scene Studio/scenes/dark-water.json` in a kit with Ridge. In a kit with Long evening, open the wingbeat on the rock.

```sh
./Review --scene Studio/guide/moving/last-bird.json
```

The film opens paused and silent at `13:36:10`. Press **C** to see the inlet, then **C** again to come back to the rock. **Space** plays and **Ctrl+T** opens that picture in Studio. The saved camera is the first picture decoded, even for a late mark.

The [lookup](review_scene.py) asks the bundled native player to check the file, pack and flight version. It needs a system that can run that player. It uses the [same edits](selections.py) as the recorder, including any close framing, lighting choice and time away. If the same frame occurs in the uncut film, the viewer opens it there. Otherwise it takes the first matching programme in the kit’s order. The launcher verifies the selected film before playback.

A scene without a mark requests the launch frame. Every mark must land on a recorded 30 fps picture. The last frame of Long evening is `19:59:29`. For times between frames, shots outside the recordings or another view, use `./Studio/Studio "My turn.json"` with the matching edition. The live player can take several minutes to advance the flock from launch.

With all thirteen programmes, every Studio file has a place in the films. The [recorded edition](2026-12-29-library/README.md) traces all 104 files and 126 illustrated times to their frames. Try `./Review --scene Studio/guide/shore/awakening.json` for the first look back, or `./Review --scene Studio/scenes/squall.json` for the first frame of the storm.

From here use the [saved scene check](check_saved.py) to compare the first picture and the return from the other camera with an independent decode. The first command saves the 126 illustrated moments as temporary scenes. The second opens Studio’s own 83 scene files, four marks and seventeen guide files. Both checks use private video and audio outputs.

```bash
python3 -BS check_saved.py "$RUN/Fjord"
python3 -BS check_saved.py "$RUN/Fjord" --studio
```

### How much the flock moves between pictures

The [inlet report](inlet_report.py) pairs each presented picture with its world time. `live.csv` measures the interval between presentations. `motion.csv` measures the advance of the world clock over the same interval. A bird can jump ahead in one picture and slow down in the next even when both frames arrive on time. The error columns give the absolute difference between these two intervals in milliseconds. The step columns describe elapsed world time independently of each bird’s speed and distance from the camera.

The steering birds have their own clock. The Stillness can hold them in place, and after a stall the live bank takes at most eight steps per picture. See [how many steps the birds skipped](2026-12-19/README.md#steering-after-a-stall) in the natural visits.

The [visit harness](inlet.py) runs at normal speed. For each panel, both tables skip discarded pictures and compare successive presentations after warmup. Each uses the lower of the panel refresh rate and the requested cap to compute the 1.25× threshold. Only the presentation intervals count towards the [playback target](../../../PERFORMANCE.md#repeatable-run).

To follow the same evening across two virtual 1080p screens, use the same 60 fps cap for both orders. Each run warms for one minute and measures five. The camera stays fixed and spectacles stay off.

```sh
python3 inlet.py "$PLAYER" "$PACK" "$RUN/slow-left" --layout hdpair --refresh 59.94 119.88 --seconds 300 --locked --natural --pressure
python3 inlet.py "$PLAYER" "$PACK" "$RUN/fast-left" --layout hdpair --refresh 119.88 59.94 --seconds 300 --locked --natural --pressure
python3 inlet_report.py "$RUN/pair-report" "$RUN/slow-left" "$RUN/fast-left"
```

Give `--refresh` one rate per panel in hertz, with up to three decimal places. Both `inlet.py` and `windows.py` check the rates reported by the compositor in whole millihertz. Omit the override for the layout’s usual rates. Drop `--pressure` on systems without Linux pressure counters.

For visits spanning multiple outputs the report also writes `separation.csv`. Each row compares the earliest and latest world times on display, including pictures the player submitted separately. A panel holds its previous picture until its next presentation. The [comparison](separation.py) weights each gap by how long it lasted. `same_pct` gives the share of time when every panel showed the same instant. The shared columns in `live.csv` measure the arrival times of pictures submitted together.

### Time a change of camera

Use two release players with the same [Fjord pack](../../../engine/README.md#build). Each must support [holding a shot](../../../engine/README.md#keep-a-shot-for-another-camera). On Linux, set `BEFORE` to the earlier player and choose a new folder for the results.

```sh
python3 preview_times.py "$BEFORE" "$PLAYER" "$PACK" "$RUN/previews" --repeats 4
```

The [first four rounds](2026-12-28-previews/README.md) compare each picture and report the wait and memory cost. The [comparison](preview_times.py) alternates which player goes first. Each visit starts with the fixed viewfinder. It follows the flock, changes to a larger picture from shore and retraces both steps. All five pictures in a visit have the same time. The second visit uses Winter at 19.5 seconds. Retain the PNGs for inspection. The check stops if the same view changes between players, repeats or requests.

In `previews.csv`, view 0 includes process launch and any approach. Views 1–4 start with the next camera request. Each ends when the player reports `shot-ready`. CPU time comes from the player’s Linux process counters. The two memory readings give the resident size at that instant and the reported high-water mark since launch, both in KiB. They exclude dedicated video memory.

### Time a still from a finished clip

In [three pairs per camera](2026-12-28-clips/README.md), keeping the flock after recording reduced the median wait for the first still from 44.56 to 1.32 seconds. The player waited with a median 223 MiB resident.

Use a release player that advertises `held_clip` in `--studio-info`. On Linux with FFmpeg, libx264 and ffprobe, allow space for twelve 1080p films and 36 PNGs. These are offline captures. The renderer needs Vulkan and runs without a desktop.

```sh
python3 -BS clip_times.py "$PLAYER" "$PACK" "$RUN/clip-times" --repeats 3
```

The [comparison](clip_times.py) records twelve seconds of [The Last Bird](../native/evidence/flight/2026-12-28-guide/README.md) from `13:30:10` in both cameras. The same player either exits when the film is complete (`fresh`) or stays ready with the starting flock (`held`). The order alternates. In each case, ask for frame 182, then 180, then 181 from the other camera. Frame numbers here start at one. The fresh run opens a player for frame 182 and keeps it for the next two pictures.

In `timings.csv` each wait includes launch or the pipe request through `shot-ready`, or process exit for a fresh recording. The player’s resident memory in KiB comes from Linux after each request. Zero means the process has exited. The script checks the video timeline and compares each decoded PNG with a [continuous flight](../native/evidence/flight/2026-12-28-guide/README.md#what-matched) after the measurements. It retains every capture, its file digest and the player and pack digests.

### Check the saved MP4 against a longer film

Use the [decoded picture comparison](compare_clip.py) with NumPy, FFmpeg and ffprobe. It checks two 1080p silent H.264 recordings at 30 fps in limited-range BT.709 SDR. Give it the original film and a Studio clip of one to thirty whole seconds, with the same pace, opening and camera. Use `--first` for the clip’s first picture in the reference, counting from zero.

For the twelve-second [clip above](#time-a-still-from-a-finished-clip), the full-size film in the [review kit](#keep-the-films-and-studio-together) begins at the same instant. A [live retake](#keep-the-last-second-of-a-live-flight) marked `17:40:09` would start at frame 31,809 of the uncut film. Substitute the actual returned mark, using thirty frames per second.

```sh
python3 -B compare_clip.py "$KIT/last/Moving.mp4" "$RUN/clip-times/1-Moving-held/clip.mp4"
python3 -B compare_clip.py "$KIT/evening/open-moving.mp4" "$RUN/open/preview.mp4" --first 31809
```

Each row compares the decoded luma plane with the corresponding plane of the reference and its immediate neighbours. Empty cells mean there is no neighbour on that side. **Nearer** means the mean squared error at that instant is strictly less than at either available neighbour. A tie can occur in a quiet stretch. **Farther** warrants checking the timing and the recording settings. PSNR uses a peak of 255. Identical luma gives infinite PSNR. Compression can change these scores. For an exact match compare the original RGBA bytes before encoding.

### First picture

With `grim` installed, run the [opening check](opening.py) separately from the performance trials. It samples only a private, initially black 1080p output. The first non-black picture must match the opening of Blue hour within 1.5 levels of mean absolute RGB error after reduction to 240 × 135. Check the same number of scene pipelines at launch and exit. Keep each first picture for inspection.

```sh
python3 opening.py "$PLAYER" "$PACK" "$GODOT" "$RUN/opening" --unreal "$GAME"
```

The starting engine rotates with each repetition. The first launch uses new XDG directories, an empty NVIDIA shader cache directory and a fresh copy of the built scene for Godot or a new user directory for Unreal. The next launch reuses them. Driver behaviour varies and filesystem caches can be warm. Measure from process launch to the beginning of the last black sample and the end of the first landscape sample. These bounds include the overhead of observation. A brief intermediate picture can fall between samples.

### Hold the gaze

Use [the control check](controls.py) with grim and wtype to compare what arrives on a private 1080p Wayland output with the native still renderer.

```sh
python3 controls.py "$PLAYER" "$PACK" "$GODOT" "$RUN/controls" --unreal "$GAME"
```

The check pauses The Awakening near eye contact. Each player records the precise world time of its own pause. The test captures the turn, dim light, the fixed camera, ordinary sky and gentle flight. It restores the moving view while paused, resumes, visits seven more cues including both dusk lenses and the sunset, rejoins the world clock and exits with Escape. The timing log must show a held instant, the right cue transitions and a return to within two seconds of the clock.

The test reduces both the screen and the corresponding still to 240 × 135. It allows a mean RGB error of 1.5 levels and requires fewer than 1% of pixels with any channel off by more than 12. The held picture and the restored settings must each agree with the first capture within 0.15 levels on average. Check the separate full-resolution stills for fine detail.

### Keep the flock on one screen

Follow the [dusk turn](screening/README.md#the-awakening) from frame 638 through 1004 at 60 frames per second. The [gaze check](gaze_panels.py) uses the world clock, both cameras from the films and a fixed view of the inlet without the rock. It compares the whole canvas with the same layout framed for the panels. Each pass samples 367 instants in the native Vulkan player.

```sh
python3 gaze_panels.py "$RUN/gaze" --binary "$PLAYER" --pack "$PACK"
python3 gaze_panels.py "$RUN/gaze" --check-only
```

For each of sixteen layouts, the check follows all 820 birds in each eye, 2,120 across the brows and 6,680 in the bill. It checks the band seed and twelve sampled identities across all three cameras and both framing choices. It saves the raw [projection counts](../../../engine/README.md#capture-and-measure) as JSON lines, a CSV summary and a record of the geometry, timing and file digests. Use a fresh directory for each run.

For the dusk turn, the moving and fixed inlet cameras must each keep the same sequence of landscape rectangles across framing choices. The camera on the rock can shift to keep the perch on its panel. Both stationary cameras must hold one rectangle throughout each pass. The table gives the number of distinct rectangles in `camera_frames` and a digest of the sequence in `camera_sha256`.

In the table, `whole_panel` is the one-based index of a panel that holds all 10,440 centres for the entire interval. Zero means no panel did. A split across screens counts as an incomplete frame. Only the centres that miss every screen count as lost. Offline verification repeats the count, checks the digests of the table and raw samples and compares the recorded layouts and times with the study. It does not need the player or pack.

This is a projection test. Compare the [join check](../../../worlds/fjord/source/river/join_check.py) for clearance over the mountains, and inspect both films for the expression, the light on the eyes and the passage of individual wings through the turn.

To check the pictures in all three Vulkan players, sample both cameras at frame 840 in each sky and at frame 922 during the blink. The comparison uses the instant at the centre of the shutter. The films integrate several samples around that instant.

```sh
python3 compare.py "$RUN/dusk" --awakening --binary "$PLAYER" --pack "$PACK" --godot "$GODOT" --unreal "$GAME"
python3 compare.py "$RUN/dusk" --awakening --check-only
```

The 3840 × 1600 view splits at column 1729. The 3424 × 2560 layout uses the two rectangles and gap from the film. Each player draws twelve whole views and their twelve tiled counterparts. Check the seams within each player, then compare the engines on the full images and on each covered panel separately. The same limits apply as in [the 1080p comparison](#prepare). The separate EGL reference belongs to the 1080p set.

For [The Answer](screening/README.md#the-answer), keep the same display geometry and move the start to world second 1810528. The moving camera follows the head. Its landscape rectangle can change with the panel layout. Both stationary views must stay fixed. The projection check covers frames 7787 through 8153 inclusive. The engine comparison draws the landing, look, takeoff, open water, first eye, full face, blink and release in both cameras and both layouts. Each player draws 32 whole views and 32 tiled views.

```sh
python3 gaze_panels.py "$RUN/sunset" --answer --binary "$PLAYER" --pack "$PACK"
python3 gaze_panels.py "$RUN/sunset" --answer --check-only
python3 compare.py "$RUN/answer" --answer --binary "$PLAYER" --pack "$PACK" --godot "$GODOT" --unreal "$GAME"
python3 compare.py "$RUN/answer" --answer --check-only
```

For two adjacent 32∶9 screens, follow the camera as it pulls back from the cove. The [flight test](../../../worlds/fjord/source/river/viewpoints.test.mjs) checks the edges, proportions and change in velocity at 60 Hz. The capture comparison draws one 10240 × 1440 panorama and two adjoining 5120 × 1440 panels in each engine. It samples frames 16507, 16593, 16922, 17108 and 17182 from the start of The Answer. At the widest point, frame 16922, it also checks the view from shore and ordinary flight. Use a device that supports the full panorama width in all three players.

```sh
python3 compare.py "$RUN/retreat" --retreat --binary "$PLAYER" --pack "$PACK" --godot "$GODOT" --unreal "$GAME"
python3 compare.py "$RUN/retreat" --retreat --check-only
```

For the approach to the eyes, check the same layouts at 5, 12, 14, 15.37, 16.1, 22 and 28 seconds. These are frames 300, 720, 840, 922, 966, 1320 and 1680 at 60 fps. Each player draws 28 whole views and their 28 tiled counterparts. Compare the birds at the leading edge of the brow, the first glint, the blink and the return to the wide view.

```sh
python3 compare.py "$RUN/eyes" --eyes --binary "$PLAYER" --pack "$PACK" --godot "$GODOT" --unreal "$GAME"
python3 compare.py "$RUN/eyes" --eyes --check-only
```

The [path check](../../../engine/tests/paths.py) also samples the moving wide shot and both approaches on the film canvas, a tall display and the staggered pair. It compares 12 identities and their positions in space at 337 instants per pass. Before the move and after it settles, the full tracking records must agree.

To time the turn on Wayland, start the clock a minute before the film. `desk` sets the same sizes, positions and gap as the film. `odd4k` places a 3841 × 2160 output beside a 3839 × 2160 output. `5k` uses 5120 × 2880 pixels at 125% scale. The harness checks the compositor’s modes and layout before it starts the player.

```sh
python3 windows.py "$PLAYER" "$PACK" "$RUN/dusk-live" \
  --layouts desk odd4k 5k ultrawide --moment 386469.55 \
  --warmup 60 --seconds 300 --feedback --sensors
```

Each layout gets a separate idle baseline and warmup. Add `--cue gaze` or `--cue catchlight` to the command above to time the close views. Keep the same starting time. Each lens follows the ordinary turn after the minute of warmup. For the [sustained run](../../../PERFORMANCE.md#repeatable-run), use a fresh directory and `--seconds 1200` for each finalist.

### Open on a frame

To [test a bookmark in all three players](rejoin.py), start each window paused. This check uses the same private compositor, grim and wtype as the control check.

```sh
python3 rejoin.py "$PLAYER" "$PACK" "$GODOT" "$RUN/bookmarks" --unreal "$GAME"
```

Each 1080p window opens at a specified world time. Eleven bookmarks cover Moonlit passage, a fractional frame time in The Awakening, the two dusk lenses, three instants and camera choices in The Answer, a negative offset before The Great Crow, ordinary flight in dim light, a gentle bank and the distant return in The long watch. The first time in the log must agree within a microsecond. The check requires two identical screen captures half a second apart. Against a native still, mean absolute RGB error must stay below 0.6 of 255 and fewer than 1% of pixels may differ by more than 12 in a channel. On release, the next world time must advance by at most 150 ms. The time spent paused stays out of the flight. A separate check opens gentle flight without a bookmark, visits Blue hour and uses **0** to return. Both ends must follow the world clock at 48% of the usual rate.

### Load and recovery

Run [the native adaptation check](adaptive.py) on its own. It needs wtype, Wayland presentation feedback and a renderer with enough memory for the 8K view.

```sh
python3 adaptive.py "$PLAYER" "$PACK" "$RUN/adaptive"
```

One virtual output starts at 7680 × 4320 and changes to 1280 × 720. It stays at 180 Hz to put the first view under load and leave time to spare in the second. The check looks for a lower frame cap only at low detail, then a return to full speed and detail. The [native thresholds](../../../engine/README.md#background-detail) use the shared frame budget. The first frame and every sixtieth frame report the target. The summary checks world time against elapsed time and measures presentation between those samples. It omits the intervals at the transitions. The experiment needs both overload and recovery to occur on the tested hardware.

## Measure

```bash
measure_fjord_trial() {
  python3 measure.py "$RUN/$1" --binary "$PLAYER" --pack "$PACK" --godot "$GODOT" --unreal "$GAME" --suite "${@:2}"
  python3 report.py "$RUN/$1" --json "$RUN/$1.json"
}
measure_fjord_trial smoke
measure_fjord_trial matrix
python3 windows.py "$PLAYER" "$PACK" "$RUN/windows" --warmup 10 --seconds 60 --feedback
measure_fjord_trial session sustained thermal --sensors --baseline 60
measure_fjord_trial power power --sensors --baseline 60
```

Use Bash for this example. The optional `--sensors` switch requires `nvidia-smi` and samples GPU index zero. Confirm that it is the rendering device. Omit the last two options when unavailable. Use `--engine native`, `--engine godot` or `--engine unreal` with `measure.py` for a single implementation.

Each engine starts in a new process for each shot. The first engine rotates with each shot. To balance repeated matrix runs, use `--rotation 1` and `--rotation 2` in fresh output folders for the next two passes. Each Godot and Unreal job gets a private compositor. Godot draws on its local device with automatic rendering disabled. Unreal runs the same requests on the render thread with engine timeouts disabled for long batches. The runner limits the process lifetime. A timed-out Godot job stays in `incomplete/` and is tried once more with a fresh compositor. [Shot definitions](shots.py) include the seed, start time, frame count, output pixels, panel crops and sample count. The matrix runs uncapped at fixed world-time steps. The sustained tests use 4K at 60 fps, warm for one minute, then restart the shot for three five-minute trials and one twenty-minute trial per engine. The encounter leads into ordinary generative playback. Run no capture or video encoding in parallel.

The short `reflections` suite plays world seconds 1331 through 1361 at 4K60 after two seconds of warmup. The reflection target changes size during this turn. Use it to check memory use in fixed-step rendering. Compare the resulting CSV with the full `thermal` run. Video readback and live presentation use separate paths.

```sh
measure_fjord_trial retirement reflections --engine unreal --sensors
```

The power suite compares a one-minute bank at 60 fps, the same flight at 30 fps, and a slower, smaller flock at 30 fps, with one minute of warmup each. Gentle mode also fixes the camera and covers less world time. Use the first two trials to isolate cadence.

The report checks the requested builds, pack digests, recording lengths and world times. A frame signature compares path counts, draws, detail and internal buffer sizes across engines. Quantiles use linear interpolation over ordered observations. The interval statistics exclude the first frame, include the actual gaps between subsequent completions, count intervals over one and 1.25 budgets, and list those exceeding two budgets. Work time spans the start of a frame to GPU completion. CPU time covers planning and submission, separate from the wait. GPU timestamps cover scene draws when available. CPU submission can include different amounts of graphics work in each engine. Unreal dispatches work to another thread. Its submission timer ends at dispatch and its GPU timer uses Vulkan timestamps on that thread.

`windows.py` records native per-window calls to queue a frame for presentation. The trial budget is the slower of the frame cap and the reported refresh. The shared count records when one submission drew several views at one world time. Use `--layouts mixed pair` for a shorter check. Compare `solo144`, `mixed144` and `unscaled144` to separate the cost of a 60 Hz neighbour from fractional scaling on the faster output. The full suite includes triple 4K, stacked 4K and 8K and needs enough memory for both the compositor and the player.

`--feedback` also records Wayland presentation feedback. For each frame queued in the measured window, the compositor must report a timestamp or a discard. The presentation interval includes the time lost to any intervening discards. For shared submissions with multiple successful reports, skew is the difference between the earliest and latest presentation in the group. The player stays open briefly after measurement to collect pending answers. Omit this option on a compositor without `wp_presentation`. A virtual output has no physical scanout.

For a mixed-rate trial, use `--cap` to change the cap without changing the output modes. Use `--refresh` to set one rate per panel in layout order. Each panel keeps its own budget based on the lower of its rate and the cap. The following command exercises a 4K display at scale 1.5 and a portrait 1440 × 2560 display at scale 1.25. Both use the same clock. Omit both overrides for the standard suite.

```sh
python3 windows.py "$PLAYER" "$PACK" "$RUN/portrait72" --layouts portrait --refresh 60 144 --cap 72 --warmup 60 --seconds 300 --feedback
python3 separation.py "$RUN/portrait72" portrait
```

[Compare the visible world times](separation.py) for any trial with feedback on two or more panels. The script holds each picture from its presentation timestamp until the next one on that panel. A discarded frame leaves the last picture in place. Measurement starts when every panel has presented a picture and ends at the earliest final presentation. This includes pictures submitted separately. The gap runs from the earliest to the latest world time on display. `same_pct` is the percentage of that interval for which every panel shows the same instant. Each percentile gives the smallest gap covering at least that fraction of the measured time. A brief gap counts less than a long one even if both involve the same number of frames. Compare the gap with the speed of the bird crossing the join.

To inspect a particular movement, set a window in world seconds. These commands follow the bank in The Stillness from one second before the turn to one second after.

```sh
python3 windows.py "$PLAYER" "$PACK" "$RUN/bank" --layouts pair --moment 1329.5166666666667 --warmup 30 --seconds 60 --feedback
python3 separation.py "$RUN/bank" pair --window 1388.5166667 1390.5166667 --gap-ms 8
```

The first panel defines both boundaries. Each falls on the first presentation at or beyond the given world time. The interval includes the first boundary and excludes the last. The other panels keep their own presentation times, including a picture already on screen at the start. Choose times inside the common measured period.

With `--gap-ms`, `apart_pct` counts only time when the difference between poses exceeds the chosen threshold. A hold lasts until the difference returns to or below the threshold, even if the pictures change. The report counts holds, counts those longer than 16 ms and gives the longest duration. The 8 ms example is roughly half a frame at 60 fps. Neither value is a visibility limit.

`longest_picture` gives the first set of unchanged pictures held longest above the threshold. The timestamps are in nanoseconds on the feedback clock. Use each panel’s `world_s` with the same layout, seed, pack, camera and settings to render the two poses separately. A reconstruction from the log cannot show when a physical display changed.

### A moving join in real time

Run [the live crossing](live_crossing.py) with a matching sampler and pack. Each camera follows the same Witness as the fixed-step join test. The output is a directory for one pair of rates. The default is two 4K60 views with three passes per camera.

```sh
python3 live_crossing.py "$PLAYER" "$PACK" "$SCENE" "$RUN/join60"
python3 live_crossing.py "$PLAYER" "$PACK" "$SCENE" "$RUN/join144" --refresh 60 144 --cap 60
```

Each flight warms up for five seconds and records two. The sampler projects the centre of the Witness at the world time of each presented picture from 33.25 to 34.25 seconds in Blue hour. It uses the last visible picture on each side until the next presentation. If the right panel crosses first, both halves briefly contain the centre. If the left crosses first, neither does. The report gives the duration and largest distance in pixels between the two projected centres during that interval. The fields `left_s` and `right_s` give the offsets into Blue hour at the largest separation. For a simultaneous handoff they identify the first crossing frames. This is a prediction from the flight path and compositor feedback. The feathers can span both views throughout. The separate [moving seam test](crossing.py) checks actual rendered pixels at matching instants.

### A steering bird on the way back

The [27 December comparison](2026-12-27-join/README.md) follows the same bird out and back through two experimental schedules. Inspect the six strips at the largest splits and compare the presentation intervals with the unchanged player.

The [29 December comparison at 60 and 120 Hz](2026-12-29-join/README.md) measures how long the two screens show different moments of the flight. Watch both crossings at one sixteenth speed and compare each virtual screen’s pacing with the original schedule.

Watch the [59.94 and 119.88 Hz comparison](2026-12-28-fractional/README.md) with each screen on the left in turn. Use the linked measurements to compare the length of a split with its width in the picture. The [longer comparison](2026-12-28-sustained/README.md) measures the time between pictures, hitches, detail and board power over twelve five-minute and four twenty-minute flights.

Follow [one bird across the join in both directions](return_crossing.py) on two virtual 1920 × 1080 outputs. The player caps both at 60 fps, warms for three seconds and measures the next 24. It flies 2,048 steering birds from Last light with Clearing weather and the camera on shore. Spectacles and sound are off.

```sh
python3 return_crossing.py "$PLAYER" "$PACK" "$RUN/outbound" --refresh 60 120 --measure-only
python3 return_crossing.py "$PLAYER" "$PACK" "$RUN/reversed" --refresh 120 60 --measure-only
python3 return_crossing.py "$PLAYER" "$PACK" "$RUN/outbound" --replay --strips
python3 return_crossing.py "$PLAYER" "$PACK" "$RUN/reversed" --replay --strips
```

Use `--refresh 60 60` for a matched pair or `--refresh 60` for the single-screen pacing control. Try `--refresh 59.94 119.88` and `--refresh 119.88 59.94` for the corresponding fractional rates. Either 60 Hz output can use 59.94 Hz, and either 120 Hz output can use 119.88 Hz. The 60 fps cap stays the same. The check requires the compositor to apply the exact requested rates in millihertz. Replay checks those rates again.

Use a fresh directory per visit. Without `--measure-only` the survey runs after the player closes. For a comparison, finish all live visits before starting offline work. Keep both CSV logs and the matching player and pack. The replay checks their build digests.

In `summary.json`, read each panel's `presentation` for what the compositor showed. In `crossing.json`, `world_s_per_s` compares the world clock with elapsed presentation time. An uneven step advances by less than half or more than one and a half 60 fps frames. The pair's `separation` weights gaps by how long the two pictures stayed on screen together.

The [sparse survey](../../../engine/README.md#a-steering-flock) follows bird 1026 at those exact world times from 4.4 to 6.1 and 19.3 to 21.2 seconds after the first submission. The flight begins with that submission, even if the compositor discarded it. A reversed clock, dropped steering steps or a change of detail leaves timing evidence without a reconstructed crossing.

At each handoff, `interval_ms` measures how long the centre falls on both panels or neither. At the largest split, `gap_px` measures the distance between the two projections and `world_gap_ms` gives the time between those poses. A simultaneous handoff has zero split. The bird still travels `step_px` between the last centre on the departing panel and the first on the receiving panel. Terrain, wings and other birds can obscure a centre.

Add `--strips` with NumPy and Pillow to check both poses against whole-frame renders. For each direction the 384 × 216 PNG ending in `held` combines the two views as timed. Compare it with `left` and `right`, each drawn at one common instant. The join lies between columns 191 and 192, counting from zero. A still can exaggerate a brief error. Physical scanout and bezel alignment need a separate test.

#### Watch a crossing in slow motion

Use a completed two-panel visit with the same player and pack. Choose a new folder. The [replay](join_motion.py) needs NumPy, FFmpeg with libx264 and ffprobe. It opens no windows and leaves the measurement and any earlier crops alone.

```sh
python3 return_crossing.py "$PLAYER" "$PACK" "$RUN/outbound" --replay --motion "$RUN/films"
mpv --pause --start=8 "$RUN/films/right.mp4"
```

In `right.mp4` the bird crosses to the right. In `left.mp4` it comes back. The centre view joins the pictures held at the two reported times. Each outside view shows the whole strip at the time of the nearer panel. The lower row enlarges the central 64 × 36 pixels sixfold. Step with **,** and **.** around eight seconds to see the widest split.

The [two films](2026-12-28-join/README.md) slow one second to sixteen. The tables keep nanosecond offsets from the beginning of each excerpt. `centre` counts which views would contain the projected centre before occlusion. A missing or duplicated centre can span several pictures. The MP4 keeps every change on either display, rounding each boundary to the nearest microsecond after slowing the film. A screen can still skip a brief pose. Replay stops if a boundary would be lost, the crossing lies too close to the end of the sample or the flight cannot be reconstructed.

#### Try the join on an existing desktop

Use `--current physical` to watch on the **current Wayland desktop** with a trusted player and pack. The command opens a silent fullscreen panorama on all outputs for 30 seconds. A key or deliberate pointer movement ends it early. It sends no input and changes no display settings. Leave the desktop’s lock and sleep timers in place. Choose a new output directory inside a private folder.

```sh
python3 -BS return_crossing.py "$PLAYER" "$PACK" "$RUN/desk" --current physical --measure-only
python3 return_crossing.py "$PLAYER" "$PACK" "$RUN/desk" --replay --strips
```

Use `--current virtual` if the running compositor is nested or headless. The operator supplies this label. The check needs two 1920 × 1080 screens, scale one, adjoining left and right with the top edges level. It accepts 60/60, 60/120 or 120/60 Hz within 0.5%, using the reported rates in millihertz for the timing calculation. It checks the screen count and pixel sizes before opening a window. It verifies the layout and rates from the finished flight. Use the separate [screen visit](#measure-playback-on-the-current-desktop) for other arrangements.

The first three seconds warm the scene. The next 24 cover both crossings. The final three allow time for presentation feedback. A matching player and pack can reconstruct the held images offline with NumPy and Pillow. These strips come from the renderer. The tool takes no desktop screenshots and records no connector names. Check the actual join separately. Even on physical screens the compositor’s timestamps cannot measure the entire path to scanout.

### The cost of a closer crow

Keep a native executable and its matching pack from each art revision. The comparison needs a Vulkan device with timestamp queries. Run it without any other trial, recording or encoding.

```sh
python3 plumage.py "$TRIAL_PLAYER" "$TRIAL_PACK" "$PLAYER" "$PACK" "$RUN/feathers"
```

[The comparison](plumage.py) alternates which build runs first in six pairs per shot. It follows an undirected crossing under the Moon with both cameras and a dense bank in The Gathering. Each process warms up for 120 frames and draws the next 360 measured frames at 3840 × 2160, uncapped, with a 60 Hz world step. The tool requires full detail, the same frame plan for all twelve runs of a shot and one pair of GPU timestamps per measured frame.

`builds.json` identifies the two executables and packs. `plumage.csv` includes the per-run GPU scene times, serial work and completion intervals. Compare within each pair. The 359 intervals per run exclude the first frame, and a serial interval is separate from the gap between displayed pictures.

For a change to the perched bird, add `--lookout` to compare the [three camera moves](../lookout/README.md#continue-the-visit). Each run warms for 120 frames and draws the entire twelve-second turn at 3840 × 1600. The camera names are `moving`, `fixed` and `detail`. The first two use the Lookout cue and the last uses the profile. The action starts at world second 387108 with seed 9801. Each run measures 720 pictures and 719 completion intervals. Keep the two builds and use a fresh directory.

```sh
python3 plumage.py "$TRIAL_PLAYER" "$TRIAL_PACK" "$PLAYER" "$PACK" "$RUN/lookout" --lookout
```

### Follow the same passing crow

Use the same two pairs of executables and packs as in the [timing test](#the-cost-of-a-closer-crow). Both must use the same paths. The flight working copy supplies the matching baked tracks and sampler.

```sh
python3 -m screening.glance "$TRIAL_PLAYER" "$TRIAL_PACK" "$PLAYER" "$PACK" "$SCENE" "$RUN/glance"
```

Open **The glance.html** in the new folder. Start at **The turn**. Compare the brow, eye and bill at the same instant, then use **Play ¼×** or step with the slider. Choose **Full frame** and **Locate the crow** to find the crop on the 4K picture. **Moonlight** follows an ordinary visitor in the moonlit flight. **From shore** shows another bird during The Passage with a fixed camera. The view opens from shore when the browser requests reduced motion. Both views start paused.

[The recorder](screening/glance.py) samples a body point just behind the bill and follows the same bird by its size and time along the path. The crop follows the body so a head turn remains visible. The sampler must find exactly one subject in every frame. Each of the 96 pairs per shot combines two lossless 224 × 144 crops before video compression. The overview is reduced. Four full-size PNGs preserve frame 86. The build and pack hashes, shot settings and crop positions are in `profiles.json`. All frame numbers in that file start at zero.

For the optional [control test](screening/check-glance.mjs), use the [screening tools](screening/README.md) with jsdom installed.

```sh
cp screening/check-glance.mjs "$TOOLS/check-glance.mjs"
node "$TOOLS/check-glance.mjs" "$RUN/glance"
```

### Hold a panorama

Use [live_wall.py](live_wall.py) with grim and wtype. This check runs separately from the timing trials.

```sh
python3 live_wall.py "$PLAYER" "$PACK" "$RUN/held"
```

The test pauses the native player on virtual Wayland outputs, captures each panel at its output scale, switches to the fixed camera and captures each again. It checks the initial window sizes and requires all the held frames to have the same world time. It renders a single panorama from that instant for each camera. The reference chooses a portrait rectangle from the panel sizes and positions, using the [same rules as the player](../../../engine/README.md#frame-the-witness-across-displays). This keeps a formation on the same course in the joined and separate views. The pair pauses near the moment the Witness crosses the join. Other views include three 4K panels, a vertical join, a rotated panel and fractional scales.

The test compares each captured panel with the corresponding crop. For matching pixel dimensions the mean RGB error must stay below 0.6 of 255. Where one output uses a lower scale, compare both images at one eighth of its output dimensions and allow a mean error below 1.5. In either case, fewer than 1% of compared pixels may differ by more than 12 in any channel. This checks framing and colour after compositing. It cannot establish timing on a moving display.

Add `--native-panels` to also draw each panel directly at its own output size. The [single-panel capture](../../../engine/README.md#capture-one-panel-at-its-own-resolution) keeps the wall dimensions and the camera. This second comparison checks every output pixel, including on displays at a lower scale. A mismatched image size fails the check. The `native` entry for each panel in `summary.json` gives the full-size result. Use a new run directory for a repeat.

### Replay a bookmark

The [bookmark check](test_replay.py) opens a paused native window in a private Wayland session. It saves the same picture before and after a thirty-second jump back and forward. It also renders the two saved times at a common instant and compares each with the original display capture. The test needs grim, wtype and the same private compositor as the panorama check.

```sh
FJORD_NATIVE="$PLAYER" FJORD_PACK="$PACK" python3 -m unittest test_replay
```

### Compare live players

Use [playback.py](playback.py) for the same full-screen Wayland trial in each player on one private output. Each run uses the same cue, seed, world clock rate, pixel dimensions, full detail and cap. Each process starts independently and follows elapsed time. The first player rotates between shots. The default keeps the first three seconds as warmup, then measures a minute so that the opening of The Passage and the close pass in Blue hour both fall inside their trials.

```sh
python3 playback.py "$PLAYER" "$PACK" "$GODOT" "$RUN/playback" --unreal "$GAME"
python3 playback.py "$PLAYER" "$PACK" "$GODOT" "$RUN/wide" --unreal "$GAME" --sizes ultrawide super --cues gathering
python3 playback.py "$PLAYER" "$PACK" "$GODOT" "$RUN/eyes-live" --unreal "$GAME" --sizes uhd --cues gaze catchlight \
  --at -60 --warmup 60 --seconds 300 --sensors --baseline 60
```

The close lenses use the same dusk. Each player starts 60 seconds before the opening shot. A minute of warmup brings the first measured frame to the opening of [Follow the light](screening/README.md#follow-the-light). The signed `--at` offset applies to every cue before warmup. Omitting it starts the player on the cue. Use a fresh destination for each repeat.

The first command uses 4K60 for Blue hour, The Gathering and The Passage. Use `--hz` to change the refresh and cap together. Choose a new destination for every run. Each case checks the opening and closing pipeline counts, world time, dimensions and detail. Native logs the time of its presentation call. Godot logs when the flight texture is ready for the engine to submit. Unreal uses Vulkan FIFO presentation and logs the end of scene commands before presentation. The client timestamps mark different stages. Compare the **presentation** results, taken from the same Wayland protocol in all three players. Only frames from the flight request feedback. Initial window setup is outside the sample. The compositor must account for every measured request, including discards.

### Measure playback on the current desktop

The [five-minute visit and four return flights](2026-12-27-visit/README.md) include the numerical readings and instructions for replaying the two-screen joins, including 59.94 and 119.88 Hz. All five visits used virtual outputs.

The [Mesa visits at 1080p](2026-12-29-mesa/README.md) pair Wayland presentation times with native GPU and CPU diagnostics. [Rebuild the tables offline](2026-12-29-mesa/README.md#check-the-readings-offline) to follow adaptive detail from the first idle picture.

[Screen visit](screen_visit.py) opens a **silent fullscreen panorama on all outputs** of the current Wayland session. A key or deliberate pointer movement ends it early. Use a trusted player and pack. The trial needs Python 3.11+, Linux process counters, Vulkan and compositor presentation feedback. It sends no keystrokes, takes no screenshots, changes no display modes and leaves the normal lock and sleep deadlines alone. Each invocation needs a new output directory. Leave other inputs alone during playback. The player writes logs in a private temporary directory during the visit. To keep those writes in memory on systems with sufficient free space, set `TMPDIR=/dev/shm` for this command.

Begin with a short check. Set `PLAYER` and `PACK` as above. Choose an existing private directory as `RUN`. This example is for a laptop on battery with integrated graphics.

```sh
python3 -BS screen_visit.py "$PLAYER" "$PACK" "$RUN/check" \
  --display physical --gpu integrated --power battery
```

Use `--display virtual` inside a test compositor. Choose `--gpu discrete` if appropriate. These labels describe the operator’s setup. The caller also identifies the power source. **AC** and **unknown** include no wattage estimate. On battery, the first five seconds sample the desktop, then the film warms for five seconds. The trial measures ten seconds of playback and allows another three seconds for feedback. The player’s [own timer](../../../engine/README.md#watch) closes the flight.

For the [longer checks](../../../PERFORMANCE.md#repeatable-run), use `--length five` for five minutes and `--length twenty` for twenty minutes. Both have a minute of warmup and, on battery, a minute to sample the desktop before launch. Run three short pairs in alternating order and one long pair. Repeat on the other power source with the same screen modes, brightness and desktop load. Start at 1080p on integrated graphics or 4K on discrete graphics. Record any interventions separately. For example, on AC use the following command for one visit.

```sh
python3 -BS screen_visit.py "$PLAYER" "$PACK" "$RUN/balanced-five" \
  --display physical --gpu integrated --power ac --profile balanced --length five
```

**Eco** uses a 30 fps cap and 1,024 steering birds. **Balanced** uses 60 fps and 2,048 birds. Both use adaptive detail, seed 9801, a fresh temporary weather checkpoint and world second 165900 at the start of measurement. Add `--natural` to skip spectacles or `--locked` to keep the camera still. No shared scene or saved weather changes.

Read `tables/live.csv` for each panel’s reported size, scale, refresh rate, detail changes, discards and pacing. Check `hitches.csv` even if the percentage within budget looks good. `motion.csv` compares the world clock with compositor time. `separation.csv` compares multiple outputs when present. `resources.csv` covers the player’s CPU and memory when process sampling stayed on time. Hotplug, changing modes, a missing callback or early dismissal can invalidate a visit. Keep partial data apart. A run in a nested compositor measures its virtual outputs. Even on a physical desktop, Wayland presentation feedback cannot show the exact moment a panel scans out a wing.

On Linux with [pressure stall information](https://docs.kernel.org/accounting/psi.html), add `--pressure` to a visit. Both `screen_visit.py` and the portable `Check visit` accept it. Once a second the check saves the change in each system-wide `some` counter since the first reading, in microseconds. It omits the absolute counters. The flight and number of steering birds stay the same.

Read `cpu_some_pct`, `memory_some_pct` and `io_some_pct` in `tables/resources.csv` or use **System pressure** in the report or comparison. Each is the percentage of elapsed time after warmup with at least one task waiting for that resource. They can overlap. A high reading cannot identify the task or establish what delayed a picture. When mixing visits with and without pressure readings, the missing percentages appear as unavailable. If the kernel lacks these counters, omit `--pressure`.

The `readings` directory contains numerical logs and `visit.json`. The latter includes the two file digests, declared setup and flight arguments. With `--power battery`, [discharge](discharge.py) adds a reading per second from the Linux power supply interface. It sums the rates from the present system batteries, using microwatts or microamps times microvolts. It ignores peripherals. The calculation requires the same discharging batteries and sensors throughout and rejects missing, zero or late readings. The mean excludes warmup. The incremental estimate subtracts the prelaunch desktop mean. Multiply each mean by the measured hours for watt-hours. This measures whole-machine discharge including any panel supplied by the battery. External displays can draw power elsewhere. Short samples can be misleading with slowly updating sensors. When the readings are complete, `tables/battery.csv` lists the discharge rates and energy separately from graphics board power. Rebuilding the tables recomputes the estimates from the readings. The timing-only report omits them.

Keep the results local until reviewed. For a public record add the GPU class and driver, CPU class, compositor and version, colour path, desktop activity, power settings and any separate temperature or external meter readings. Avoid personal device details. No data is sent anywhere. To regenerate the tables, use `python3 -BS inlet_report.py "$RUN/recomputed" "$RUN/check/readings"`. Add `--timing-only` to omit CPU and memory estimates for late process readings.

#### Carry the checks to another desktop

With a trusted [build record](../../../engine/README.md#stage-a-tested-pair), assemble the player, pack, notices and [measurement scripts](screen_kit.py) in one new private folder. The build host needs the same staging tools as the player. Use a build compatible with the destination system.

```sh
python3 -BS screen_kit.py "$RECORD" "$PLAYER" "$PACK" "$RUN/Fjord checks"
cd "$RUN/Fjord checks"
./Check
```

Move the folder as a unit. `./Check` verifies all the included files with GNU sha256sum and prints the available commands without opening any windows. Trust the source of the copy independently. The destination needs the player’s host libraries and driver, a Wayland compositor with presentation feedback, and Python 3.11 or newer. No Rust, GTK or build checkout is needed there.

Use `./Check visit physical "$RUN/desk"` for a short visit or `./Check crossing physical "$RUN/pair"` to [check a join](#try-the-join-on-an-existing-desktop). Choose `virtual` instead inside a test compositor. Use a new directory outside the kit each time. The kit also supports `./Check replay "$RUN/pair"` after a crossing. Add `--strips` for the three views of each crossing when NumPy and Pillow are available. Use `./Check replay "$RUN/pair" --motion "$RUN/films"` to [see the crossings in motion](#watch-a-crossing-in-slow-motion).

#### Compare two crossings

Run the same crossing twice, or change the refresh rate or the order of the two screens between flights. Keep the player, pack, hardware, driver and desktop load the same. In the portable folder use

```sh
./Check compare --crossings "$RUN/pair" "$RUN/second"
```

From this source directory use `python3 -BS screen_compare.py "$PLAYER" "$PACK" --crossings "$RUN/pair" "$RUN/second"`. Supply two separate measurements of the same kind. The command keeps physical, existing virtual and private test desktops separate. It reads the original timing logs, checks them against each summary and uses the supplied player and Vulkan to reconstruct bird 1026 offline. There is no need to run **Replay** first. It leaves both directories alone.

Read each column down the page. The first rows compare the world times on display, weighted by the time each pair of pictures stayed up. Each panel has its own presentation intervals. An uneven step moves the world by less than half or more than one and a half frames at 60 fps. **Split** is how long both screens showed the centre or neither did. **Widest split** measures the greatest distance between the two projected centres during that interval. **Step across join** measures the movement from the last centre on the departing screen to the first on the receiving screen. If the live flock skipped steering ticks or dropped detail, keep the timing figures and leave that flight’s projection unavailable. Check the join by eye to judge the effect on real screens.

#### Review repeated visits

To see three five-minute visits and a twenty-minute visit together, run

```sh
./Check report "$RUN/a" "$RUN/b" "$RUN/c" "$RUN/long" --hitches
```

The [report](screen_report.py) accepts any number of completed visits, including individual `readings` directories. From source, use `python3 -BS screen_report.py "$PLAYER" "$PACK"` followed by the same list. It reads the original logs, leaves them alone and numbers visits in the order supplied. Use one player, pack, display type, set of screen modes, GPU class, power source, profile, camera and spectacle setting. Keep the driver, brightness and desktop load steady. A copied set of timing logs cannot count as another visit.

Read across each screen’s row for the fraction of intervals outside the allowance. The [99% trial target](../../../PERFORMANCE.md#repeatable-run) uses exact counts for each screen and visit. A setup check lasts ten seconds and earns no score. A sustained visit counts toward the total only when every screen reaches the target. Check **Hitches**, **Discards**, the Medium and Low frame counts and the longest reported target alongside it. **World s/s**, **Uneven** and **p99 error** use the [same definitions as Compare](#compare-two-screen-visits).

Add `--hitches` for each interval longer than two frame budgets. **End (s)** gives the time of the new picture on the world clock, in seconds from the measured opening. **Gap** measures the real time since the preceding presentation on that screen. **Step** and **Next** give the advance of the world at the new picture and the one after it. The last hitch can have a dash in **Next** if measurement ends there. A discarded submission leaves the preceding picture on screen.

Look for a long gap with a small step, then a large step. In [one flight at 60 fps](2026-12-28-fixed/README.md#when-the-pictures-arrived), the wait was 158.30 ms. The next picture advanced by just 17.07 ms and the one after it jumped 158.36 ms. Only a viewing can establish whether the join and the birds look right.

#### Find a rough stretch

A visit can meet the target and still pause for a moment. Look for the longest waits in the same set of readings by minute and by turn.

```sh
./Check report "$RUN/long" --sections minutes
./Check report "$RUN/long" --sections moments --hitches
```

Each screen gets its own rows. **Minutes** names the start of each minute on the world clock. **Moments** uses the [six reference turns](2026-12-28-fixed/README.md#around-the-six-scheduled-events) of Long evening, rounded to the nearest second. Each 30-second window includes the 15 seconds before the centre and the 15 seconds starting there. **Between** covers the rest of the flight. The windows stay put with spectacles off or a fixed camera, even though [The Last Bird](../native/evidence/flight/2026-12-28-guide/README.md) only visits the moving view. A ten-second setup ends before the first turn.

**Outside/all** gives the number of late intervals and the total. The later picture determines where to count each interval. The first and last minutes include any overrun. A row with no intervals shows a dash. **Max** gives the longest interval in milliseconds. **End (s)** gives the first time a wait that long ended. For a hitch, use that time to find the step in the list. Use **J** in the [uncut films](#watch-twenty-minutes-from-either-camera) and type the **End (s)** value to see the nearest recorded picture within the twenty minutes. You can also [visit the same stretch](../../../studio/README.md#watch-from-a-picture) in Long evening. The screen check steers the birds through a warmup before that opening and uses its own weather. The flock can differ. The films show the composition at that time and cannot reproduce a live hitch.

#### Time a split across screens

Use `--gap-ms` on a visit, a series of visits or either comparison. For example, to study a gap of more than eight milliseconds on two or more screens, use

```sh
./Check report "$RUN/a" "$RUN/b" --gap-ms 8 --hitches
./Check compare "$RUN/eco" "$RUN/balanced" --gap-ms 8
./Check compare --crossings "$RUN/pair" "$RUN/second" --gap-ms 8
```

A **hold** begins when the earliest and latest world times on display differ by more than the chosen threshold. A new picture can keep the hold going. It ends when the gap falls to the threshold or below, or when common coverage ends. A discarded picture leaves the previous one on screen. Use `--gap-ms 0` to count every disagreement.

**Apart %** gives the share of common presentation time in holds. **>16 ms** counts holds lasting longer than 16 milliseconds of real time. **Starts at** locates the first longest hold in seconds from the first common presentation after warmup. A dash means there were no holds. That clock can differ from the world time in the hitch list. **Unchanged** gives the longest time above the threshold while no panel changed its picture. It can fall outside the longest hold or well away from the measured bird crossing. These thresholds are useful for comparison. Check the join by eye on physical screens.

#### Check one join in a panorama

If the bird crosses from screen 1 onto screen 2, the picture on screen 3 can hide what happened at the join in the full report. Choose two numbers from the screen headings and read the recorded visit again. The player numbers screens by logical position, first across and then down when left edges coincide. Check the actual layout when choosing neighbours.

```sh
./Check report "$RUN/a" --between 1 2 --gap-ms 8
./Check report "$RUN/a" --between 2 3 --gap-ms 8
./Check compare "$RUN/a" "$RUN/b" --between 1 2
```

**Common s** counts from the later of the two first presentations to the earlier of their last presentations. **1 ahead %** is the share of this time when screen 1 showed a later moment than its partner. The two lead percentages and **Same time %** add to 100% before rounding. Changes on a third screen cannot break a hold or shorten an unchanged picture on the chosen pair. The report still checks pacing and hitches on every screen.

Omit `--between` for the spread across the whole panorama. A [crossing](#compare-two-crossings) always uses both of its screens.

#### Compare two screen visits

Compare the visit folders in the order you ran them. The [comparison](screen_compare.py) works offline. It checks the actual player and pack against both visits, reads the original logs and prints one column per visit. It leaves the folders alone. In a review copy run

```sh
./Check compare "$RUN/eco" "$RUN/balanced"
```

From this source directory use `python3 -BS screen_compare.py "$PLAYER" "$PACK" "$RUN/eco" "$RUN/balanced"`. Either command also accepts the two `readings` directories directly. Use the same duration, display type, screen modes and GPU class. Compare repeats or change one setting at a time. **Profile** changes the bird count and cap together. The other choices are **Camera**, **Spectacles** and **Power**. The check knows only the recorded modes and labels. Keep the actual device, driver, panel arrangement, brightness and desktop load consistent.

Each screen uses the lower of its reported refresh rate and the original frame cap. The allowance is 1.25 times that frame interval, even when adaptive playback slows. A hitch exceeds two intervals. **Beyond 1.25×** and **Beyond 2×** total only the time past each threshold. A 50 ms wait at 60 fps adds 29.17 and 16.67 ms respectively. Both reports use the same calculation. Check the longest gap and the detail counts alongside the percentage within budget.

Read **World s per second** for the speed of the flight between the first and last pictures actually shown. **Uneven steps** counts advances of less than half a frame or more than one and a half at that screen’s requested rate. **World step error p99** compares each world advance with its presentation interval. A steady average can hide a series of short and long steps. On several screens, the world gap spans the earliest and latest pictures on display. The mean and p99 weight each gap by its duration.

Missing or late process readings leave the CPU and memory fields unavailable. The comparison recomputes battery drain from complete samples and omits the estimates if the sensor methods differ. The same methods cannot establish that the same batteries were used. An AC visit gives no discharge measurement.

### Power during live playback

Both `playback.py` and `windows.py` accept `--sensors`. Before each flight, the harness sets the output modes and samples the black desktop for a minute. Use `--baseline` for another length in seconds. It starts a second log after the player reports the first picture. Warmup contributes to the flight but stays out of the energy estimate. There can be a small offset between the readiness message and the first logged frame. Check the sample count against the measured seconds. The compositor continues to work during the trial.

For twenty minutes in each player on the same virtual 4K60 output, use the following command. Add `--engine native`, `--engine godot` or `--engine unreal` for a single run. Keep separate output directories. Each flight starts in Blue hour and continues through warmup, so measurement starts one world minute later than in the serial completion test.

```sh
python3 playback.py "$PLAYER" "$PACK" "$GODOT" "$RUN/live" --unreal "$GAME" --cues encounter --warmup 60 --seconds 1200 --sensors
```

To compare the two caps at 8K, keep the virtual output at 60 Hz. Each invocation below measures five minutes from the opening of The Awakening after one minute of warmup. The numbers in the directory names keep the pair order. Use a clean parent directory.

```sh
visit=0
for cap in 60 30 30 60 60 30; do
  visit=$((visit + 1))
  python3 windows.py "$PLAYER" "$PACK" "$RUN/8k-$visit-$cap" \
    --layouts 8k --cap "$cap" --moment 386469.55 \
    --warmup 60 --seconds 300 --baseline 60 --feedback --sensors || break
done
```

To repeat with the close view, add `--cue catchlight`, reverse the cap order and change the output directory. Compare the difference in watts above each visit’s own idle baseline within each pair. Also check the unadjusted board draw and the reported detail levels. The interval limits at 30 and 60 fps are 41.67 and 20.83 ms respectively. Neither cap changes the speed of the flock.

### Open flight

Use `--moment` to let the world choose the route. The default test stages The Gathering. The following two trials open the same stretch of sky across a pair of 4K outputs. The clock keeps running through warmup. The second flight omits spectacles. Compare the quiet intervals, the gaps at the joins and the shared presentation times across both runs.

```sh
python3 windows.py "$PLAYER" "$PACK" "$RUN/open" --layouts pair --warmup 60 --seconds 1200 --feedback --moment 4820
python3 windows.py "$PLAYER" "$PACK" "$RUN/quiet" --layouts pair --warmup 60 --seconds 1200 --feedback --moment 4820 --natural
```

Run `node rhythm.mjs` for a seven-day sample of the director. It checks the world at every principal event, verifies ordinary flight at the same times and reports intervals between signature events. These are scheduled opportunities. They do not measure how long a formation was visible. The screening links start at second 4880, one minute after launch in these trials.

Run `node minutes.mjs` to look for repeated motion across the same week. Use `node minutes.mjs 180` for a short check in seconds. At one-second steps, the [survey](minutes.mjs) rounds the horizontal and vertical changes in framing to pixels using the starting view height. It rounds the change in log zoom times output height to the nearest integer and the distant path count to the nearest hundred. It excludes lighting, event seeds, near passes and camera travel through the landscape.

The survey compares every whole-second start for a minute of camera movement, path counts and both together. A repeat counts a start with at least one earlier match a minute or more away. The view from shore should repeat every time. Different counts can mask similar flight paths, and a repeated count does not imply the same birds. Compare the recordings as well as the [clock previews](screening/README.md#build-the-screening).

To examine [matching minutes](minute_pairs.py), render the examples from the survey. Use a view whose combined motion and path counts have matches. The survey saves the first twelve example pairs for each view.

```sh
node minutes.mjs > "$RUN/minutes.json"
python3 minute_pairs.py "$PLAYER" "$PACK" "$RUN/minutes.json" "$RUN/portrait-minutes" --view portrait
python3 minute_pairs.py "$PLAYER" "$PACK" "$RUN/minutes.json" "$RUN/shore-minutes" --view shore
```

Each minute includes an initial frame for measuring movement and 60 further frames, one per second. Compare hashes of the 60 full-size RGBA pictures at matching offsets. Reduce RGB to one tenth of each dimension by area. Measure the root mean square difference between the pictures and between their one-second changes. A constant brightness shift can affect the first measure while leaving the second at zero. The contact sheets show seconds 1, 30 and 60 of both minutes.

### Twenty minutes across two displays

To follow [The Long Return](screening/README.md#the-long-return) past the end of the film, start a minute earlier for warmup. The measured visit starts near world second 267. It uses two adjacent 4K60 virtual outputs. Start with the same pack and player for all four runs.

```bash
measure_long_return() {
  python3 windows.py "$PLAYER" "$PACK" "$RUN/visit-$1" \
    --layouts pair --moment 207 --warmup 60 --seconds 1200 \
    --feedback --sensors --baseline 60 --cap "$2" "${@:3}"
}
measure_long_return full-60 60
measure_long_return quiet-30 30 --natural
measure_long_return full-30 30
measure_long_return quiet-60 60 --natural
```

Use Bash for the commands above. Run each visit separately and keep rendering and encoding jobs idle. The 30 fps cap gives the same wingbeat fewer pictures. Compare visible world times on the two outputs, frame intervals, quality changes and the board energy above each idle baseline. `--natural` suppresses spectacles while keeping the world clock and the moving camera.

Run [the trace reader](visit_trace.py) after the trials. It divides a paired run with presentation feedback and power readings into ten-second intervals. Change `full-60` to read a different visit.

```bash
python3 visit_trace.py "$RUN/visit-full-60" > "$RUN/full-60.csv"
```

Agreement starts at the first instant both panels have shown a measured picture. A discarded submission leaves the prior picture visible. The trace splits each hold across the intervals it overlaps. `common_ns` counts the shared time, `same_ns` counts the time on matching poses and `different_pct` gives the share on different poses. Each frame gap goes to the interval of its later presentation. The outer intervals include any presentations beyond the shared range. `peak_ms` is the longest gap on either panel, blank if no gap ends in the interval. `outside` counts gaps over 1.25 frame budgets on the two panels together. Each panel uses the lower of its refresh rate and the player cap. Power readings use a separate clock from the end of warmup, so their alignment to a picture is approximate.

To see the middle of a ten-second interval, add five to `begin_s` and use that many seconds into the visit. This example renders a single sample at 02:15 on the visit clock. Add `--natural` for Open Sky.

```bash
"$PLAYER" still --pack "$PACK" --moment 0 --at "$((267 + 135))" \
  --size 7680x2160 --panels 3840x2160+0+0,3840x2160+3840+0 \
  --portrait-area 3840x2160+0+0 --output "$RUN/visit-135.png"
```

### Density

Use an isolated copy for the [density trial](density.py). The [trial patch](density.patch) adds an input to the shared QuickJS director and leaves the shaders and original flight intact. It applies only to this build. One bank has the original three streams, with 100,000 paths between them. Each additional bank draws the same turn with three new seeds. The scouts and foreground cast keep their paths. This measures the cost of paths with heavy overlap, including planning and draw calls. It cannot tell us how many birds a person can distinguish.

Start at the repository root with `RUN`, `GODOT`, `GAME` and `PACK` as above. The archive and both build directories should be new.

```bash
mkdir "$RUN/load"
git archive HEAD engine worlds studies/fjord | tar -x -C "$RUN/load"
cd "$RUN/load"
patch -p1 < studies/fjord/trial/density.patch
export CARGO_TARGET_DIR="$RUN/load-target"
cargo build --manifest-path engine/Cargo.toml --locked --release
bash studies/fjord/godot/build.sh
cargo build --manifest-path studies/fjord/unreal/bridge/Cargo.toml --locked --release
cp -R "$(realpath "$(dirname "$GAME")/../../..")" "$RUN/load-game"
DENSITY_GAME="$RUN/load-game/FjordTrial/Binaries/Linux/FjordTrial"
install -m755 "$CARGO_TARGET_DIR/release/libfjord_unreal.so" "$(dirname "$DENSITY_GAME")/"
cd studies/fjord/trial
measure_density() {
  python3 density.py "$CARGO_TARGET_DIR/release/fjord" "$GODOT" "$PACK" "$RUN/density" "$@" --unreal "$DENSITY_GAME"
}
measure_density sweep 1 2 4 8 16
```

For a two-player test, omit the Unreal bridge build, game copy, bridge install and `--unreal` argument. Begin with one bank. Each uncapped probe warms for 120 frames and measures 360 at world second 628. The native survey checks 25 projections over six seconds, including the original bank and scouts, distinct seeds and sampled identities. The report checks frame plans between engines. Use further `sweep` calls with fresh counts to narrow the limit. The harness checks the same builds and pack throughout. It keeps a timed-out Godot attempt in a separate folder and retries once in a fresh compositor.

To test a promising count and the next heavier one, set `N` to the number of banks. Run `measure_density hold-1 "$N" "$((N+1))"`, then repeat with `hold-2` and `hold-3`. The starting engine rotates with each repetition. Each take warms for one minute and measures one minute at 4K60, world seconds 600 to 660. Require at least 99% of the requested rate and 99% of intervals within 1.25 budgets on all three takes at full detail. Add `--sensors` for the board readings described below. Report the individual rates and misses, including failures. The result is a limit on that particular one-minute bank. Test long sessions and screen presentation separately.

### Sensor readings

The one-second samples include process RSS, total graphics memory in use on the board, temperature, reported thermal slowdowns and estimated board power. The sensor window starts when the runner sees the first flushed frame. The first and last subsets each contain up to a minute of samples. Energy estimates multiply the mean watts by the measured duration. Subtracting the ambient mean estimates incremental GPU power. These readings include other GPU clients and exclude displays and the rest of the computer.

Keep raw logs local. They may include paths and system details. Publish only checked summaries with explicit hardware class, build identifiers, conditions, missed budgets and limitations.
