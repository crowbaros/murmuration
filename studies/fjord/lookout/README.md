# The Fjord · Lookout

A crow on wet stone tips its bill, turns towards a sound and shifts its weight. In the close view, watch the line of the brow as the pale membrane passes over the eye. Switch to the shore view for the single cyan secondary.

This [Phase II study](../../../ROADMAP.md#ii--prove) asks how much of the Blender reference survives separate lighting and material treatments in Unreal and [Godot](#direct-the-same-shot-in-godot). The three scenes share a rig, lens positions and gestures. Each renderer lights its own geometry. These twelve-second recordings are offline work. The [continuous flight](../FLIGHT.md) and [Vulkan comparison](../trial/README.md) draw the inlet with a different renderer.

## Watch

Open **Lookout.html** in the generated review directory. The camera buttons keep the selected instant. Choose **Compare** and drag across the picture. The default pair has Unreal on the left and Cycles on the right. If the native recording is present, use the menu beside the title to compare any two treatments. The first name is on the left. **Follow eye** crops both pictures around the same point projected from the moving head. Switch it off to see the original camera.

| View | Lens and movement |
| --- | --- |
| Approach | 66 to 84 mm, rising 18.67 cm and advancing 92 cm in depth |
| Shore | Fixed 66 mm, including the feet and tail |
| Close | Fixed 98 mm, aimed at the head |

Play or pause with Space. The arrow keys step one frame. **C** changes camera, **V** changes rendering, **E** follows the eye and **F** fills the screen. The movie stops after frame 719. A link such as `Lookout.html#detail/339/split` opens on the turn. The five marks load original 3840 × 1600 pictures. During playback a single decoder reads both views, each 2400 × 1000, in the same frame. For the full-resolution movies, use the links below the player.

The optional third treatment uses Rust, wgpu and the Vulkan flight shaders. Open `Lookout.html#detail/339/split/native-cycles` or `Lookout.html#moving/190/split/native-unreal` to inspect it. The frames line up by time, camera and gesture. Look for differences at the brow and along the bill, in the sharpness of moving plumage and in the effect of light from the inlet. Expect different skies, backgrounds and grades.

## Continue the visit

Build the [native player](../../../engine/README.md) or the [WebGL study](../FLIGHT.md#build). The portrait uses the same mesh, deformations, gestures and camera path for the first twelve seconds. Look for the warm point of light and the broken line of sky reflected in the dark eye. The [flight shader](../../../worlds/fjord/source/river/witness.frag) models the reflection with a ridge profile, two openings and a band of cloud. As the crow turns, the reflection moves across the iris and a narrow highlight follows the rim of the lid. The bill catches more light along its cutting edge. Wear on the bill and the fine barbs over the nostril soften with distance. The third eyelid passes over the eye twice. The sky, water, coast and weather come from the running world. The foreground and background use different projections. The ledge stays in place when the camera is locked.

| Camera at 3840 × 1600 | Native options | WebGL fragment |
| --- | --- | --- |
| Moving | `--cue lookout` | `#lookout` |
| Fixed | `--cue lookout --locked` | `#lookout&locked` |
| Detail | `--cue profile` | `#profile` |

The fixed version of the profile leaves extra room above the head for later visits. At other aspect ratios the camera reframes for the desk. The [native player](../../../engine/README.md#frame-the-witness-across-displays) can use the actual panel edges to keep the bill, eye and crown together. [Continue past takeoff](../FLIGHT.md#from-the-ledge) to see how the directed moment gives way to the ongoing flight.

After building the flight assets, run `python lookout/check_river.py` from the [working copy](../README.md#rebuild-the-scene). This needs the flight environment, Node, EGL, the flight meshes and the Lookout scripts together. It compares projected points on the moving mesh against the Python action on all three cameras at 60 fps, checks the pullback for jumps and measures the space around the eye, crown and bill on selected layouts. It also checks a rewind through the entrance and the exit of the foreground rock on selected virtual walls of up to eight panels. Judge the lighting and materials in the pictures.

The camera can also find the Witness during [a long rest](../FLIGHT.md#a-return-on-the-clock). In those shots the bird keeps its own movements. The flight check projects the eye, bill and crown and tests whether the ledge reaches the lower edge of the frame during seven such moments.

### Check the light

Run `python lookout/check_light.py` in the same working copy. This renders each of the three camera paths at 1920 × 800 and 3840 × 1600. It follows the cornea using the rig, finds both blinks and leaves the moving membrane out of the brightness checks. The measurements use weighted red, green and blue levels in the eight-bit image. They describe this exposure and shot.

- Look for a dark brow and a moving reflection. The median difference between the average inner eye and brow must exceed five levels. The median peak inside the eye must exceed 80 and every open-eye peak must stay below 240. A change of ten levels in the average inner eye between adjacent open frames calls for inspection.
- Check both [ordinary visits](../FLIGHT.md#a-return-on-the-clock) as the feet reach the rock and as they lift off. The check draws each moment with and without the bird on a 1920 × 540 panorama and in both panel positions. It measures how much brighter the uncovered sky is across the half containing the bird. The mean positive difference must exceed one level, including the unchanged pixels. Look at the outline against the ridges as well.

For the complete departure, [The Witness](../trial/screening/README.md#the-witness) follows the living scene past the portrait. Compare a moving shot with the view from shore, study the first stroke in slow motion or continue in the live player.

## Choose a live view

The optional [GTK 4 launcher](watch.py) opens a native flight. Put the trusted `fjord` executable and its matching `Fjord.pack` in one directory. Use Python 3.11 or newer, with PyGObject and GTK 4 for the window. From this directory run these commands, substituting the player folder for `$PLAYER_DIR`.

```sh
python3 watch.py "$PLAYER_DIR" --prepare
python3 watch.py "$PLAYER_DIR" --check
python3 watch.py "$PLAYER_DIR"
```

Preparation renders 48 previews into a new `views` directory. Each shows 5.65 world seconds into a 1536 × 640 portrait. The launcher checks the settings and SHA-256 digests of the player, pack and pictures before opening. These checks detect mismatches. Obtain the program and art from a trusted source.

Choose a sky with **1** to **4**. **Watch** begins the selected visit. **Join the clock** or **0** uses the present world time and lets the birds choose their own entrance. **Fixed** holds the shore. **Gentle** keeps the Witness perched in the directed visit and slows the world. **Ordinary flight** leaves out spectacles. These choices, the brightness, the display mode and the frame limit apply when joining the clock too. All live choices allow the player to [adapt detail and pace](../../../engine/README.md#background-detail). The menu closes as the flight opens.

Press **H** in flight to keep a [bookmark](../../../engine/README.md#keep-a-moment) in `murmuration/lookout` beneath `$XDG_STATE_HOME`, normally `~/.local/state`. Keep that folder private. **Last moment** or `python3 watch.py "$PLAYER_DIR" --latest` opens the most recently saved moment paused. Press Space to continue or Esc to close. Keep compatible bookmarks together. The player checks the scene and pack before opening one.

### Begin before the landing

Add `--returns` to each of the three launcher commands in a fresh folder. This prepares sixty pictures. **1** and **2** select the two [ordinary visits](../trial/screening/README.md#the-return). **3** through **6** choose the four directed portraits.

- **The return** starts seventeen seconds before touchdown. The preview catches the glance at 25.25 seconds.
- **Moonlight** opens on a darker shore. The preview is 23.65 seconds in, as the bird lifts its bill from the wing.
- **Follow** lets the bird’s rest draw the camera in. **Fixed** waits at the rock and keeps the same lens through the departure. **Gentle** holds the inlet at a distance. These two starting times set their own lens. **Join the clock** still opens the current world.

In this mode the launcher keeps bookmarks from all six choices in `murmuration/clock` under the same state directory. Include `--returns` with `--latest` to recall a moment from that collection.

### Watch the flock gather

Use `--formations` on the prepare, check and launch commands in a new player folder for all ten visits. The launcher prepares 104 pictures, including the two close views of the eyes in normal and dim light and quiet alternatives for all four choices below.

- **7 · Great Crow** opens fifteen seconds before the face above the ridge at [02:16.23 in The Long Return](../trial/screening/README.md#the-long-return). Watch the brow and the angle of the bill.
- **8 · Stillness** opens twelve seconds before the bank at [18:42.52](../trial/screening/README.md#the-stillness). Find the single cyan secondary on the moving wing.
- **9 · Awakening** opens fourteen seconds before the flock looks straight at you in the last amber light. Watch both eyes blink. In the [browser flight](../FLIGHT.md#watch) start at `#from=386529.55`.
- **A · The Answer** opens ten seconds before a landing at sunset. Watch the crow turn to look down its bill. Just over two minutes in, the flock takes on the same expression. In **Ordinary flight** the preview shows the single crow at 00:18.40. Both versions start on the same stretch of water. Once the player opens, **6** starts [this sunset](../../../engine/README.md#the-answer) again.

With **9 · Awakening** and **Follow** selected, choose a lens. **Wide** holds the whole face above the water. **Both eyes** follows the brow through the blink. **Catchlight** moves close enough to see the wings reflect the light. All three start at the same instant. **Fixed** watches from the rock. **Gentle** and **Ordinary flight** leave out the turn. After the player opens, **4** and **5** restart the visit with the two [close lenses](../../../engine/README.md#follow-the-light-in-the-eyes).

The first two turns follow the same landing. Awakening and The Answer each have their own evening. All four visits continue on the world clock. **Follow** moves with the camera and **Fixed** watches from shore. Select **Ordinary flight** to see a preview and play the same moment without a formation. **Gentle** already omits the formations. **Span displays** fits the live scene to the current layout. The menu previews use one wide frame.

Bookmarks in this edition stay in `murmuration/live` under the user state directory. Use `--formations --latest` for the last held moment. **0** always joins the present weather.

When keeping several builds, give each its own private directory with `--bookmarks DIRECTORY`. Use the same option with the menu, `--latest` and any direct launch of that player. A bookmark belongs to the scene and pack that made it. Keep the matching build to revisit it.

## Inputs

Use Linux x86-64, Python 3.12, Blender 5.3, FFmpeg with libx264 and ffprobe. Unreal capture needs a Vulkan SM6 device, Sway with a headless backend and swaymsg. Use the [Linux Unreal 5.9 source build](../unreal/README.md#build) and review the terms there before obtaining the engine. Build UnrealEditor, UnrealEditor-Cmd and ShaderCompileWorker. Keep engine sources and binaries outside the project.

The generated sources come from [One Beat](../README.md#rebuild-the-scene) and the [perched bird](../FLIGHT.md#build). An existing working copy with those assets can supply both. For the smaller set needed here, start in a fresh copy of `worlds/fjord` with a virtual environment and the seven checked [Poly Haven inputs](../../../worlds/fjord/inputs/files.json). These steps write into the working copy. Visibility baking requires EGL and OpenGL 4.3.

```bash
uv pip install -r source/river/requirements.txt
python source/check_inputs.py
mkdir drafts
python source/topography.py --fine
python source/surfaces.py --sky 16384
python source/spruce.py
python source/plumage.py
python source/river/feathers.py
python source/river/roost.py
python source/river/visibility.py
export DRAFTS="$PWD/drafts"
```

Run the following commands from this directory in the repository. Keep the virtual environment active. Set `UE` to the engine root and `WORK` to an absolute path for working files outside the checkout and engine. Use a fresh directory per build. Allow tens of GiB for the six image sequences in addition to engine and cache space. When the bird and landscape are built separately, add `--river "$RIVER"` to the reference and project builds, pointing at the directory with roost.bin, ledge.bin, their .ao files and rock.webp.

## Build the Cycles reference

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P reference.py -- "$DRAFTS" "$WORK/reference"
scene="$WORK/reference/Lookout.blend"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  "$scene" -P render.py -- --verify
```

Open **Lookout.blend** and use F12. The scene packs the six image textures. The three cameras, blink materials and rig have keyframes. No startup scripts are necessary. Blender frame 1 corresponds to film frame 0. The last pose at Blender frame 721 defines the endpoint. Render the first 720 frames at 60 Hz.

The waterline is 5.3 metres below the local origin. The bird uses centimetres below a scaled parent. The six bones control the anchor, body, head, tail and two wings. The marked flight feather stays on the right. The reference keeps the full landscape, graded sky, moving water, two broad sun lights and five area sources. It uses AgX with Medium High Contrast and +0.1 exposure. A 36 mm sensor width gives both renderers the same horizontal field of view.

```bash
for track in moving fixed detail
do
  blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
    "$scene" -P render.py -- "$WORK/cycles/$track" --track "$track" --samples 96 --gpu-denoise
done
```

Replace `--gpu-denoise` with `--cpu` for CPU rendering. To inspect a few pictures first, append `--frames 99 190 339 559 700`. Rerunning the same command without the frame list keeps verified images. The manifest checks the packed source digest, camera, Blender version and render settings.

## Build the Unreal scene

```bash
python build.py "$UE" "$WORK/stage" "$DRAFTS" --jobs 6
python shoot.py "$UE" "$WORK/stage" "$WORK/warm" --prepare --size 1440x600
```

The builder copies the editor module, exports FBX from Blender, prepares the light and surface maps, and uses Unreal Python commandlets to import assets, create materials and save a level. The editor has a separate home directory and local cache for these commands. First-time shader compilation can take many minutes. The log files stay local.

Open **stage/Lookout/Lookout.uproject**. **Vigil/TheShore** contains the camera, lights, terrain, water, stone and skeletal mesh. **Listen** is the twelve-second action. The material parameters for the third eyelid, water and sky and the moving lens are driven by the shot table during capture. **stage/assets/Vigil.blend** contains the transfer rig. Use the packed Cycles scene for the lit Blender reference.

The Unreal level samples eleven ridges and 422 spruces. It uses software Lumen, virtual shadow maps, temporal antialiasing and a fixed exposure. The water shader traces the sky against three precomputed groups of ridge heights and samples three bands of moving wave slopes. It approximates the reflected landscape. The rock and snow materials use separate colour, relief and occlusion channels. The importer preserves those maps as BC7 colour textures. The feather and bill materials add fine surface variation from procedural grain.

```bash
for track in moving fixed detail
do
  python shoot.py "$UE" "$WORK/stage" "$WORK/stage/$track" --track "$track" --count 720
done
```

The viewport renders on a private Wayland compositor. By default it holds the first pose for 180 draws and draws two animation samples per saved interval, allowing temporal history to advance. It saves one instant at each frame time. Motion blur is off in both renderers. Each capture needs a new directory. For a short check of the head movement, run the following commands.

```bash
python shoot.py "$UE" "$WORK/stage" "$WORK/pose" --track fixed --at 1.65 \
  --rate 0.25 --count 2 --steps 240
python check_motion.py "$WORK/pose/000000.png" "$WORK/pose/000001.png"
```

## Edit the shots in Unreal Sequencer

Build the Unreal scene first. The [shot builder](author.py) makes an independent project in a new directory. It needs the Sequencer Scripting and Level Sequence Editor plugins for the same engine build. It copies the project module and content, leaving the capture stage and the original films intact.

```bash
python author.py "$UE" "$WORK/stage" "$WORK/cut" --scrub
FJORD_LENS=Approach "$UE/Engine/Binaries/Linux/UnrealEditor" \
  "$WORK/cut/Lookout/Lookout.uproject" -vulkan -sm6 -nop4 -NoAnalytics \
  '-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorLoadingSavingSettings]:RestoreOpenAssetTabsOnRestart=NeverRestore' \
  "-ExecCmds=py $WORK/cut/first_light.py"
```

Use a path without spaces for the console command. The [opening script](first_light.py) waits for the editor, opens the timeline on frame 339 and locks the view to the original 2.4∶1 frame. It turns on Game View to hide the grid and actor icons. Set `FJORD_LENS` to **Approach** for the moving portrait, **Shore** for the fixed camera or **Close** for the eye.

To open a shot by hand, find **Content → Vigil → Shots**, double-click a sequence and lock the viewport to **Camera Cuts**. Scrub the ruler to follow the turn. Duplicate a sequence before experimenting.

- **Watch** carries the transform. Expand its camera component for focal length, manual focus distance and aperture. The [curve builder](timeline.py) fits the camera to a small set of keys with editable tangents.
- **Perch** carries the **Listen** skeletal animation and the **Blink** track on the eye material. Try frames 190 and 515. At 339 the head has turned into the light.
- **Horizon** and **Firth** have separate **Elapsed** curves for sky and water. The light sources belong to the level.

Each take lasts twelve seconds at 60 fps. The five marks correspond to the stills in the comparison player. The builder reopens the saved assets in a second process, resolves their bindings in **TheShore** and samples the lens, pose of the camera and material curves every half frame. With `--scrub` it also opens all three timelines in an offscreen editor, visits the two blinks, checks the actual camera and material values and returns to earlier poses. These checks run without rendering pixels.

To repeat the checks on an untouched copy, append `--check` to the first command. The checks compare with the authored performance. The recording commands use the original [choreography](choreography.py) and do not pick up edits to the copy. Keep the editor project and the local logs outside the screening.

## Test live presentation

This separate path uses a monotonic clock in the Unreal 5.9 Development editor with `-game`. It interpolates the camera, focus and membrane at the time of each draw, advances the skeleton and water, and makes one continuous pass through the action. It saves no screen images. The editor and the [packaged Vulkan player](../unreal/README.md#watch) have different workloads.

Supply the absolute path to **libfjord_unreal.so** from a trusted local [bridge build](../unreal/README.md#build) as `OBSERVER`. Only the live test loads it. The library observes the editor’s Wayland surface on the RHI command stream. It needs a compositor with `wp_presentation`. The harness uses a private headless Sway output at 60 Hz.

```bash
python live.py "$UE" "$WORK/stage" "$OBSERVER" "$WORK/live" --track moving --threaded
```

Both the graphical Linux editor and the game load the Cascade runtime binary before the render thread starts. The plugin still initializes in its usual phase. This keeps its graphics resources out of a race between the Linux loader and the first render heartbeat. Rebuild the project module and keep the matching project descriptor when testing a different revision.

For a Development build, run `python check_startup.py "$WORK/cut/Lookout/Saved/Logs/Lookout.log" "$WORK/live/game.log"` after closing the editor and completing a live test. The [check](check_startup.py) looks for both loads in order and for completed engine initialization. Use a single launch per log. Commandlets and offscreen timeline checks with `-nullrhi` do not exercise this path.

Use a new output directory each time. Prepare the shader cache and make a short capture before measuring. Let other renders and encoders finish. The default is a minute of settling on the first pose, followed by the twelve-second action and a short hold to collect callbacks. Omit `--threaded` for the capture path’s single rendering thread setting. Use `--cap 30` to try a lower cap, `--size 1920x800` for a smaller viewport or `--ambient 10` to sample the first NVIDIA board with nvidia-smi. The latter records ten seconds of baseline before launch and samples once a second during the run. The reading covers the whole board. Power at the display and the wall is outside the test.

**live.json** reports the editor and scene digests, settings, camera, measured head rotation, and separate submission and presentation intervals. **timing/windows.csv** identifies the draws by their shot time. Negative times and times at or after 12 seconds belong to the holds. **timing/feedback.csv** records presentations and discards. The blink counts refer to presented poses where the membrane weight exceeds half. Inspect the recorded views to check its appearance. Virtual compositor timing measures this short shot only. Sustained playback and physical scanout need their own trials.

### Follow the same gesture in native flight

Point `PLAYER` and `PACK` at the [native executable and pack](../../../engine/README.md#build). Run the two live tests separately. Use the same camera, viewport, cap and settling time for both.

```bash
python native_live.py "$PLAYER" "$PACK" "$WORK/live-native" --track moving
```

The player draws the lead-in to the shot for one minute at full detail. The editor holds the opening pose during that minute. Each test uses its own lighting, materials and scenery. Choose `--track fixed` for the stationary view or `--track detail` for the close lens. The native test accepts the same `--cap`, `--size`, `--settle` and `--ambient` options. Both use a 60 Hz virtual output even at the 30 fps cap.

In the native **timing/windows.csv**, subtract 387108 from the world time to recover seconds into the shot. Both tests count the same twelve seconds and match each draw to a presentation or discard. The first and last times in **live.json** are relative to the shot. The blink sample counts test delivery at the intended times. Neither timing run examines the pixels.

## Record the native cameras

With the [native player and pack](../../../engine/README.md#build) built from the same sources, set `PLAYER` to the path of the executable and `PACK` to the path of Fjord.pack.

```bash
python native_take.py "$WORK/native" --binary "$PLAYER" --pack "$PACK"
```

The player draws one sample per frame at moment 387108 plus the frame index divided by 60. It uses seed 9801 and the default four foreground samples per pixel. FFmpeg strips alpha and writes top-first RGB PNGs. Each camera directory appears after 720 distinct pictures have been checked. A second run checks the sequence and both input digests before reusing a take. The recording clock measures no live performance.

## Check and assemble

```bash
python -m unittest
python finish.py "$WORK/review" --unreal "$WORK/stage" --cycles "$WORK/cycles"
(cd "$WORK/review" && sha256sum -c SHA256SUMS)
```

For the three-way screening, add `--native "$WORK/native"` to the full command. Choose a fresh review directory when changing the set of renderers. This version writes nine full-size films and nine synchronised comparisons.

Use `--track fixed` to process one camera first. Supplying only one renderer records its individual films. The complete command checks existing movies against their sources, builds missing pairs, verifies timing and decodes every frame. Use the same codec for each invocation. The default is libx264. A working NVENC installation also supports `--codec h264_nvenc`.

The three cameras must share a packed scene, render settings and sampling plan. The full build writes the source digest and checked lighting and sampling settings to **checks/conditions.json**. Each comparison record gives the highest mean absolute difference between the stacked and separate decodes, the lowest and median change between neighbours, the frame with the largest change and the two bright intervals at the projected eye. The measurements use RGB pictures at 960 × 400. The four rows are the first renderer, the second renderer and the corresponding halves of the paired film. In the default comparison these are Unreal and Cycles. In the optional comparisons the filenames give the order. Differences are on an eight-bit scale. A change in brightness alone can distinguish two frames. Inspect the movement as well.

To carry on beyond the recording, add `--flight "$DRAFTS/../The Fjord.html"` to the complete `finish.py` command, pointing to a trusted [WebGL build](../FLIGHT.md#build) from the same scene. The builder includes that page in the screening and its checksum list. The four-renderer gallery carries the same page forward. Use a fresh directory to change the flight.

Choose **Continue live from here** during playback or on a still. The browser opens the flight renderer at the selected frame’s world time and lens. Shore keeps the camera fixed. Close follows the profile. The comparison crop, split and slow motion stay in the viewer. The weather and birds keep moving after the twelve seconds are up. The live lighting comes from the WebGL study, whichever two recordings were on screen.

With Node and jsdom available to the test, run `node check-viewer.mjs "$WORK/review"` to check the player controls, assets and saved positions. Add `--native` to require all three pairs and `--flight` to require the live links. The test simulates video events. Open the movies in a local H.264-capable browser to check decoding. Keep the whole review directory together.

## Direct the same shot in Godot

Godot 4.8 stable can open an editable Forward+ version of Lookout on Linux. The [flight player](../godot/README.md) uses RenderingDevice and a Rust extension. This scene uses Godot’s scene tree, AnimationPlayer, lights and spatial shaders. It has no extension or Unreal dependency.

Use the [inputs](#inputs) above. Set `GODOT` to the absolute path of the Godot 4.8 stable executable. Use the `assets` directory from the [Blender export](sculpt.py) if available. To make an independent set from the prepared landscape, set `RIVER` to the working directory containing the ledge, roost, visibility and rock files. Start with a new destination.

```bash
assets="$WORK/transfer"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P sculpt.py -- "$RIVER" "$assets"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P shore.py -- "$DRAFTS" "$assets"
python air.py "$DRAFTS" "$RIVER" "$assets"
python loft.py "$GODOT" "$assets" "$WORK/godot"
"$GODOT" --editor --path "$WORK/godot/Lookout" res://Lookout.tscn
```

The builder copies five FBX files and eight maps. It imports them with the built-in ufbx importer, keeps the animated keys, and saves a scene, five meshes, twelve materials and three takes. It refuses an existing destination. Keep a separate working copy for edits. The builder opens the scene in a fresh headless process, checks all six bones, both blinks, lens, focus and the water and cloud clocks at 60 Hz, then seeks between the five marks out of order. The errors in `check.json` compare those samples with the analytic gesture. Blender keys every other frame and interpolates the in-between frames.

On first launch, the editor opens Cinematic Preview with **Takes** selected. Choose **Approach**, **Shore** or **Close** in the Animation panel. Enter 5.65 in the time field to reach the **Turn** marker at frame 339. If the editor layout changes, select **Lens**, turn on **Preview**, then select **Takes** again. Try moving **LastBreak** to see how the light travels along the nape. The shared **Eye** material drives the third eyelid. The two fixed cameras have a single lens key each. All three takes have their own copies of the body movement.

Press F6 to play. **1**, **2** and **3** switch views at the same frame. **Space** pauses or resumes. Use the arrows for one frame and Page Up or Page Down for the next marked gesture in either direction. Home and End hold the first or last picture. **R** starts the selected view again. Esc closes the player.

### Compare four treatments

Start with the [three-way screening](#check-and-assemble), an unchanged Godot scene, FFmpeg, Vulkan, Sway with its headless backend, and swaymsg. Use a new folder for each take. The capture uses a private compositor and streams at most four raw pictures at a time via the temporary directory. Allow space for four full-size frames, the movies, the marked stills and a copy of the earlier screening. Capture time does not measure live frame delivery.

```bash
for shot in Approach Shore Close
do
  python loft_take.py "$GODOT" "$WORK/godot/Lookout" "$WORK/takes/$shot" "$shot"
done
python loft_gallery.py "$WORK/review" "$WORK/takes" "$WORK/four"
node check-viewer.mjs "$WORK/four" --native --godot
```

Both tools default to libx264. For a supported NVIDIA encoder, append `--codec h264_nvenc` to the Python commands. The gallery checks the original files against their manifest, preserves the full-resolution recordings and adds three pairs per camera. The new pairs come from the individual encoded movies. Each pair is decoded and checked for motion, left and right image agreement and the timing of both blinks.

Open `Lookout.html#detail/339/split/godot-cycles`. Change the menu to compare Godot with Unreal or native Vulkan. **Follow eye** keeps the crop on the same spot on both sides. Use the still links for fine detail in the cornea and the small feathers above it.

### Measure the live Godot camera

Use the same Linux and Wayland tools as for [live presentation](#test-live-presentation). Build the [Rust extension](../godot/README.md#build-and-run) with the player’s build tools. The observer uses the main window’s Wayland surface. Keep the instrumented copy separate from the project used for editing or recording.

```bash
cargo build --manifest-path ../godot/bridge/Cargo.toml --locked --release \
  --target-dir "$WORK/observer"
python loft_live.py prepare "$WORK/godot/Lookout" \
  "$WORK/observer/release/libfjord_godot.so" "$WORK/test"
python loft_live.py trial "$GODOT" "$WORK/test" "$WORK/first-look" \
  --camera Approach --size 3840x1600 --cap 60 --settle 60 --ambient 30
```

Run once with a short settling period and no sensors to check the setup. Use fresh output directories for the measured runs. Stop all other rendering and encoding. For the other views choose **Shore** or **Close**. The cap can be 30 or 60 fps. The virtual output stays at 60 Hz. The optional `--ambient` argument requests a baseline in seconds and samples the board during the run.

Before timing begins, the observer checks the window and Vulkan texture dimensions against the virtual output. The study holds the first pose during settling, seeks the animation from a monotonic clock for twelve seconds and holds the last pose while collecting presentation feedback. The report checks the head rotation, eyelid, water, focus, lens angle and position at each draw. Match `timing/windows.csv` to `timing/feedback.csv` by panel, frame and submission. The gesture samples describe the values sent to the renderer. In `live.json`, `presented_blink_samples` counts presented poses where the analytic gesture puts the eyelid more than halfway across the eye. The `presented_lid_samples` field counts the same threshold using the actual eyelid values at those draws. The two counts can differ near an interpolated crossing. Inspect the films for visible movement. This test runs the scene in Forward+ with one rendering thread and no frame capture. It does not measure the shared flock renderer or an exported game.

## Rights

See the [production notes and credits](credits.txt), [source records](../../../art/PROVENANCE.md) and [asset policy](../../../ASSETS.md). Original code and documentation are [MIT licensed](../../../LICENSE). Rendered media, editor projects built from the template, caches and full-resolution sources stay out of Git. Keep the engine, authoring tools and working logs separate from the screening.
