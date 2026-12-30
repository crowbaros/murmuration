# The Fjord in Unreal Engine 5.9

A Linux [Phase II study](../../../ROADMAP.md#ii--prove) with a playable Wayland window and a separate fixed-step capture path. The packaged game runs the same flight as [native](../../../engine/README.md) and [Godot](../godot/README.md). It contains a C++ viewport, a Rust shared library and Vulkan shaders. No Unreal Engine code or binaries are included in this repository.

## Build

Use a Linux x86-64 source build of [Unreal Engine 5.9.0](https://github.com/UnrealEngine/UnrealEngine/tree/3eff67728f3af055923319b71972e86b39cc77bd). Read the [licence for this revision](https://github.com/UnrealEngine/UnrealEngine/blob/3eff67728f3af055923319b71972e86b39cc77bd/LICENSE.md) before obtaining it. Follow [Epic's source guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/downloading-source-code-in-unreal-engine) and prepare the dependencies and bundled Linux toolchain. The trial uses v26 with Clang 20.1.8 and the bundled .NET SDK. Allow several hundred GiB for source, dependencies, builds and caches.

Use the [native build tools and asset pack](../../../engine/README.md#build), plus spirv-as. Set `UE` to the configured engine root, `PACK` to the generated Fjord.pack and `BUILD` to a separate directory dedicated to this project. Use absolute paths. Run from this directory.

```bash
bash "$UE/Engine/Build/BatchFiles/BuildUBT.sh" quiet
bash build.sh "$UE" "$BUILD"
export GAME="$BUILD/FjordTrial/Saved/StagedBuilds/Linux/FjordTrial/Binaries/Linux/FjordTrial"
```

The script copies the project template to the build directory. It builds the bridge, shaders, ShaderCompileWorker, UnrealPak, editor and Linux Development game. It cooks the Engine Entry map with NullRHI and a local filesystem cache, then stages the game and runtime files together. Set `FJORD_JOBS` to limit concurrent engine compilation jobs and the number of cores available to the cooker. The default is six. The cooker reserves some cores for other work, so it may start fewer shader workers. Its log gives the actual count. Keep the staged tree intact. Use a fresh build directory after removing or renaming source files. Build with checks enabled. The trial uses Development assertions for the shader interface, file writes and capture contract.

The editor target enables Cascade for the renderer settings needed by the cooker. The game target omits Cascade and disables Unreal Trace TCP control. Use the staged game to see the flight. The project does not place the birds as actors in the editor. The [Blender and flight sources](../FLIGHT.md#build) remain the editable scene. Rebuild after changes to the pack, shader sources or choreography.

## Watch

Use a Vulkan device with four-sample colour and depth targets and 8192-pixel textures. The renderer opens one ordinary SDL3 Wayland window. A Wayland session and a trusted local scene pack are required.

```bash
SDL_VIDEO_WAYLAND_SCALE_TO_DISPLAY=1 "$GAME" -sdlvideodriver=wayland -vulkan -sm5 -NoSound -NoAnalytics -NoTraceServer \
  -NoSplash -NoLoadingScreen -NoScreenMessages -windowed -ResX=1280 -ResY=720 -FjordFullscreen \
  -VSync -vulkanpresentmode=2 \
  "-ini:Engine:[SystemSettings]:r.PSOPrecache.GlobalShaders=0" \
  "-FjordPack=$PACK" -FjordCue=encounter -FjordFPS=60
```

The live fullscreen launch starts with a 1280 × 720 window. It requests fullscreen through SDL after Wayland places the window. The player watches for SDL’s window position to change and falls back to a request after twelve game ticks if the position stays the same. This gives the compositor a chance to choose the output. Placement and focus still depend on the compositor. The SDL setting asks for output pixels at fractional and integer scales. Unusual modes can round to different pixel dimensions. For a window, omit both `-FjordFullscreen` and the SDL setting. For a panorama spanning multiple outputs use the [native player](../../../engine/README.md).

Omit `-FjordCue` to join the world clock. Use `-FjordAt=34.3` to advance to the Witness in Blue hour. **1** starts Blue hour, **2** The Gathering, **G** The Great Crow, **O** The Awakening, **E** The Eclipse and **P** The Passage. **Space** freezes the shot. **Esc** closes the game. **0** returns to the clock. The camera, motion, light and spectacle controls are **C**, **M**, **D** and **N**, or `-FjordLocked`, `-FjordGentle`, `-FjordDim` and `-FjordNatural` at launch. Freezing the shot keeps drawing the held picture.

The interactive launch skips precaching Unreal’s global shader pipelines. The viewport prepares its own Vulkan pipelines. **Esc** finishes the scene and asks Unreal to hide the window. The player lets the engine process the deferred Wayland hide before requesting shutdown, with a half-second fallback if the window stays visible. Process cleanup can continue after the picture disappears. Fixed-step recording keeps the engine’s normal shader settings.

Press **4** or start with `-FjordCue=gaze` for **Both eyes**. Press **5** or use `-FjordCue=catchlight` to follow the individual wings in the first glint. The two [dusk lenses](../../../engine/README.md#follow-the-light-in-the-eyes) start at the same time. Use `-FjordLocked` for the wide view from the inlet.

Press **6** or start with `-FjordCue=answer` for [The Answer](../../../engine/README.md#the-answer). Add `-FjordAt=18.4 -FjordPaused` for the turn on the rock or `-FjordAt=133.15 -FjordPaused` to meet the flock. For the fixed camera beside the rock, use `-FjordCue=lookout -FjordMoment=0 -FjordAt=1810528 -FjordLocked`.

To open on the Witness against the Moon, replace `-FjordCue=encounter` with `-FjordMoment=91280 -FjordAt=812 -FjordPaused`. Press **Space** to continue. The moment sets the start in world seconds. The offset can be negative or fractional. Use both with a cue to repeat a directed shot under the same light.

For a [presentation trial](../trial/README.md#compare-live-players), supply `-FjordFeedback=DIR` with a new directory on a compositor supporting `wp_presentation`. The bridge observes SDL's Wayland surface on the RHI thread and records the end of the scene commands in windows.csv. The compositor supplies presentation timestamps or discards in feedback.csv. The window has no desktop privileges or lock integration.

## Capture and check

Use the [same JSON jobs](../godot/README.md#capture) as Godot. Give absolute paths to trusted files only. A job can overwrite its outputs. PNG contains the last measured frame. Raw output is top-first RGBA8 and can go to a named pipe. Capture waits for 16 engine frames at startup, outside the shot clock. The render thread then records up to 24 simulation steps per engine frame. Between groups the engine can retire render targets and staging buffers. The shot clock, CSV and video stream continue across those boundaries. Use the [trial harness](../trial/README.md) for time limits and a private Wayland compositor.

```bash
python3 -m unittest
FJORD_PACK="$PACK" cargo test --manifest-path bridge/Cargo.toml --release --locked -- --include-ignored
cd ../trial
FJORD_GAME="$GAME" FJORD_PACK="$PACK" python3 -m unittest test_unreal
```

The shared director sends meshes, texture data, draw lists and uniforms into the viewport. The shader compiler maps the common GLSL to the descriptor sets, vertex formats and entry points used by the Vulkan RHI. The game builds its own graphics pipelines, runs the shared scene passes, resolves the foreground, generates mip levels and blits the image to the back buffer. The comparison measures this rendering path. It does not exercise Lumen, Nanite or an Unreal material recreation of the fjord.

The project sets `r.Vulkan.CpuWaitForFence=1` so the CPU waits for the swapchain image before the first write. A one-frame Vulkan deletion delay keeps the last resources in the device queue until it drains at shutdown. The flight supplies its own lighting and movement, so the project disables static lighting and the engine physics field. With the Khronos validation layer available, set `FJORD_VULKAN_VALIDATION=1` for the staged test above to check synchronization, storage image formats and outstanding objects through device shutdown.

The fixed-step trial waits for each GPU submission. A Vulkan query pool brackets the scene commands and converts ticks using the device timestamp period. The RHI completion query serves only as a fence. Saving video includes readback and transfer costs, so record motion separately from the timing trials.

### Photograph a wing stroke

The capture job accepts `exposures` from 1 to 32 and a `shutter` angle greater than zero through 360 degrees. The defaults are one instant per picture and 168 degrees. The angle has no effect with one instant. The separate `samples` setting controls spatial antialiasing.

For several exposures, give the job a `raw` destination or request a single frame as a PNG. Omit the timing table and leave pacing and warmup off. For a still of the Witness over the headland, use the following job with your own absolute PNG destination.

```json
[{
  "cue": "", "moment": 387108, "at": 40.25, "seed": 9801,
  "width": 3840, "height": 1600, "fps": 60, "frames": 1,
  "exposures": 7, "shutter": 54, "png": "/absolute/path/wing.png"
}]
```

Each picture is centred on its original world time. The exposure lasts `shutter / (360 × fps)` seconds of playback. The game draws the whole scene at the midpoint of each equal subdivision, decodes the sRGB samples to linear light, averages them and encodes one sRGB picture. The first subdivision may precede the requested instant. Gentle motion scales the world interval along with the rest of the shot. A partial accumulation carries across engine frames.

This is an offline operation. It multiplies the drawing and readback work by the number of exposures and adds a 16-byte accumulator per output pixel. It has no effect on the live window or the comparison films.

## Credits and use

*The Fjord*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [scene and input credits](../FLIGHT.md#credits). Vulkan viewport and comparison tools assisted by OpenAI GPT-6.3-astra in Codex. Original code and documentation under [MIT](../../../LICENSE).

Murmuration uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.

Unreal® Engine, Copyright 1998 - 2026, Epic Games, Inc. All rights reserved.

Epic's terms and third-party notices apply separately. The local screening contains rendered media. Keep the engine, object code and staged game outside the viewing copy. Review the terms for seats, distribution, the language bridge and any authoring tools before publishing a build.
