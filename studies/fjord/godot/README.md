# The Fjord in Godot

This [Phase II study](../../../ROADMAP.md#ii--prove) uses Godot's Vulkan RenderingDevice to draw the same flight as the [native player](../../../engine/README.md). It includes a Wayland window and a separate synchronous renderer for comparisons. It runs offline and has no authority over the desktop.

## Build and run

Use Linux x86-64, the [native build tools and asset pack](../../../engine/README.md#build) and [Godot 4.8 stable](https://godotengine.org/download/archive/4.8-stable/). The extension targets the 4.7 API. Run from this directory with `PACK` set to the absolute path of the generated `Fjord.pack`. Set `GODOT` to the executable if it is outside the search path.

```sh
export GODOT="${GODOT:-godot}"
bash build.sh
"$GODOT" --path . --display-driver wayland --rendering-driver vulkan \
  --render-thread safe --audio-driver Dummy --max-fps 60 -- "$PACK" --cue=encounter
```

Omit the cue to join the world clock. Press **1** for blue hour, **2** for the dense bank, **G** for The Great Crow, **O** for The Awakening, **P** for The Passage and **E** for The Eclipse. **Space** pauses. **C** fixes the camera, **M** reduces motion, **D** dims the light and **N** keeps ordinary flight. **0** rejoins the world. **Esc** exits.

Press **4** or launch with `--cue=gaze` for **Both eyes**. Press **5** or use `--cue=catchlight` to follow the light across the flock. Both [dusk lenses](../../../engine/README.md#follow-the-light-in-the-eyes) start on the same evening. Add `--locked` to stay at the inlet.

Press **6** or start with `--cue=answer` for [The Answer](../../../engine/README.md#the-answer). Add `--at=18.4 --paused` for the turn on the rock or `--at=133.15 --paused` to meet the flock. For the fixed camera beside the rock, use `--cue=lookout --moment=0 --at=1810528 --locked`.

For the Witness in moonlight, replace `--cue=encounter` with `--moment=91280 --at=812 --paused`. Press **Space** to fly on. The moment sets the start in world seconds. The offset can be negative and can include a fraction of a second. For a directed shot, combine both with the cue. Add `--locked`, `--gentle`, `--dim` or `--natural` for the corresponding viewing controls. Use the equals sign for options with a value.

Run the build before opening the scene in the editor. It prepares the local shader files and shared library in `runtime/`, writes the extension list on first use and checks the main script without opening a window. The project needs 8192-pixel textures and the default foreground uses four samples. Use a single rendering thread with the main scene. The live window shows one view. Independent presentation, sleep and hotplug are exercised separately in the native trial.

The live view opens on black. It prepares the same set of scene pipelines as the native player before starting the flight clock. See the [opening check](../trial/README.md#first-picture) to compare the first visible landscape with a fresh shader cache and on a second visit. The separate capture path creates pipelines on demand.

For a [Wayland playback trial](../trial/README.md#compare-live-players), append `--feedback=DIR` after the cue. Use a new directory under an existing one. The bridge uses Godot's main Wayland display and surface and requires the compositor's `wp_presentation` protocol. It writes one row in `windows.csv` after painting each flight frame and records the compositor's answers in `feedback.csv`. The ordinary player leaves this observation off. The bridge releases its event queue when the scene exits, while the display is still open.

## Capture

Pass a local JSON file as the second argument after `--` in place of the cue. Use trusted files only. Jobs can write to the requested paths, including overwriting existing files. Use absolute paths for the request and its destinations. For example, this creates two full-resolution stills in the current directory.

```sh
python3 - <<'PY'
import json
from pathlib import Path

shots = []
for name, fixed in (("moving", False), ("shore", True)):
    shots.append(dict(cue="encounter", moment=691, at=34.3, seed=9801,
                      width=3840, height=2160, locked=fixed,
                      png=str(Path(name + ".png").resolve())))
Path("shots.json").write_text(json.dumps(shots))
PY
"$GODOT" --path . --display-driver wayland --rendering-driver vulkan \
  --render-thread safe --audio-driver Dummy -- "$PACK" "$PWD/shots.json"
```

- `moment` sets the cue origin in seconds. `at` is a world-time offset. A multi-frame job advances by one step at `fps`, with the 48% clock in gentle mode. `frames` defaults to one. `png` saves the last image. `raw` writes all measured frames as top-first RGBA8. Budget four bytes per pixel per frame and split large jobs into short segments.
- `panels` is an array of non-overlapping [left, top, width, height] rectangles inside the common canvas. A capture includes black gaps. `samples` accepts 1 or 4. The flags `locked`, `natural`, `gentle` and `dim` match the native shot controls.
- `portrait_area` is an optional [left, top, width, height] rectangle for the camera to keep the subject inside. Supply the same rectangle in canvas pixels to the whole picture and to each crop. For the [landing comparison](../trial/README.md#prepare), set `cue` to `""`, `moment` to 267, `at` to 25.25 and `portrait_area` to `[817, 90, 1103, 900]` on a 1920 × 1080 canvas.
- `csv` records per-frame measurements. `warmup` advances the same scene before starting again at the requested offset. `paced` sleeps between submissions. See the [measurement plan](../../../PERFORMANCE.md#repeatable-run) for the matched runs. Avoid recording images or video while measuring.

## How it works

The Rust GDExtension opens the scene pack, exposes the original meshes and texture data, and calls the shared director. It passes a draw list and packed uniform blocks to GDScript for each instant. Godot allocates the textures, builds mip levels, runs the render passes, resolves the foreground and displays the result through a Texture2DRD. The capture path uses a separate local device with an explicit submit and sync. Godot and wgpu use the same GLSL source with different viewport conventions.

Changing flight or shader source requires a rebuild in each player. The Godot editor can inspect the scene and scripts. The procedural coast and bird rigs still come from the [Blender and flight tools](../FLIGHT.md#build). Editing a mesh in the scene tree cannot change this pack.

## Check the flight

The bridge tests check the vertex streams for the perching and flying birds and the identity of each flock instance in the shadow pass. With a built pack, also verify that a pair of 4K views shares one flock and that a directed bank returns to ordinary flight. These checks run without drawing a window.

```sh
FJORD_PACK="$PACK" cargo test --manifest-path bridge/Cargo.toml --locked --release -- --include-ignored
```

See the [matched trials](../trial/README.md) for captures, timing, power and display tests.

## Credits

*The Fjord*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. [Scene, landscape and Moon credits](../FLIGHT.md#credits) apply. RenderingDevice adaptation and comparison tooling assisted by OpenAI GPT-6.3-astra in Codex. Code and documentation under [MIT](../../../LICENSE). The [Godot licence and third-party notices](https://godotengine.org/license/) and the [godot-rust licence](https://github.com/godot-rust/gdext) apply separately. The engine and compiled extension stay outside Git.
