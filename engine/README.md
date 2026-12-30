# The Fjord on Vulkan

This is Murmuration’s production player for Linux, including the renderer side of the [desktop session](#desktop-idle-session-v1). It grew out of the [Phase II study](../ROADMAP.md#ii--prove). [The Fjord’s sources](../worlds/fjord/README.md) are compiled into it. Watch the inlet indefinitely, direct a passage or record it at a known instant. The executable draws the sky, water, terrain, crows and reflections locally. It opens ordinary Wayland windows. CrowbarOS retains control of idle, sleep and authentication.

## Build

Start with the [flight study build](../studies/fjord/FLIGHT.md) through `source/river/make.sh`. Keep its working copy of the [Blender scene](../studies/fjord/README.md) outside Git. The packer reads the exported images, meshes, tracks and cloud volume in `drafts/river`.

Use a current stable Rust toolchain, C and C++ build tools, Python 3, glslc and the SPIR-V Tools executables spirv-opt, spirv-dis and spirv-val. The player needs Vulkan with 8192-pixel textures, 4× MSAA for the default foreground and the Wayland client libraries for a window. The build compiles the shared flight modules and shader sources into the executable. No browser, Node, Blender or network access is needed to play.

Run from this directory, with `SCENE` set to the working copy that contains `drafts`.

```sh
export CARGO_TARGET_DIR="$PWD/target"
cargo build --release --locked
cd target/release
python3 ../../assets.py "$SCENE/drafts/river" Fjord.pack
./fjord inspect
./fjord --cue encounter
```

That command is a host build for standalone playback. A player intended for CrowbarOS must use the Void root that supplies the desktop libraries. Set `VOID_SYSROOT` to a populated x86_64 Void root with its GCC, headers, pkg-config files and runtime libraries. The CrowbarOS checkout's `.lab/base/buildroot` is the reference root for its Base image.

```sh
export VOID_SYSROOT=/path/to/crowbaros/.lab/base/buildroot
export CARGO_TARGET_DIR="$PWD/target-void"
./build-void.sh
target=x86_64-unknown-linux-gnu
python3 assets.py "$SCENE/drafts/river" "$CARGO_TARGET_DIR/$target/release/Fjord.pack"
"$CARGO_TARGET_DIR/$target/release/fjord" inspect
```

[`build-void.sh`](build-void.sh) passes `VOID_SYSROOT` to the C and C++ compilations as well as the Rust linker. It clears the host’s `PKG_CONFIG_PATH` and searches the root for package metadata. The [runtime check](void_runtime.py) requires the loader and every directly linked library to resolve inside the root. It compares the highest required glibc symbol version with the supplied libc. Use a fresh build directory for each root.

Keep the executable beside its matching pack or supply `--pack PATH`. The decoder checks sizes, bounded decompression, names and individual asset digests. Check both files against a trusted build record before use. Embedded digests detect damage and cannot authenticate a publisher.

The Witness and the near rock use centroid interpolation. At a partially covered pixel, the lighting and feather coordinates come from inside the triangle. Naga 31.0.1 can reset that choice to the pixel centre when it infers perspective interpolation from SPIR-V. The build checks the locations on both sides of each shader pair. The native loader restores them before wgpu validates the program.

### Offline Fjord packs

The [packer](assets.py) writes manifest version 2 for the first Fjord edition. Use `--legacy` to rebuild the Phase II version 1 pack. Keep old packs with their bookmarks because a bookmark identifies the complete file by digest.

The `FJORD01` container starts with the eight bytes `FJORD01\n`, a little-endian 32-bit JSON length and the UTF-8 manifest. Each entry identifies one zlib stream, in list order, by name, compressed and uncompressed byte counts and the SHA-256 of the uncompressed bytes. Budgets are 64 KiB for the manifest, 96 MiB for the container, 32 MiB per inflated entry and 160 MiB across entries. The player checks image dimensions and mesh ranges separately before upload.

Version 2 requires the world ID `murmuration.fjord`, pack version `1`, exactly the capability `fjord.v1`, an empty dependency list and every name in [the inventory](../worlds/fjord/fjord.assets) exactly once. The pack retains original art credits, treatment, and the source records for the [landscape](../worlds/fjord/inputs/files.json) and [Moon](../worlds/fjord/inputs/lunar.json). The `licence` field covers original art where rights exist. Third-party contributions retain the terms in their source records. Attribution links are inert text. No network service, executable extension or external dependency is involved. Use `fjord inspect --pack Fjord.pack` to read the checked manifest offline. A usable installation still needs a trusted whole-file digest and matching player.

### Stage a tested pair

Run `./fjord --studio-info` on its own to list long option names in `options` and the maximum capture start in `max_lead_seconds` as JSON. `paused_step_fps` gives the number of steps per world second. `paused_back_frames` gives the maximum number of steps back. This query opens no pack, graphics device or window. The [Studio bundler](../studio/README.md#make-a-local-review-copy) checks these values in the staged player before replaying the gallery.

## Player option index

This index is generated from the player interface. Flags in command examples,
packaging commands and test scripts do not count as player options.

| Purpose | Options |
| --- | --- |
| Player CLI | `--list-screens` `--forecast` `--studio-info` `--pack` `--state` `--weather` `--weather-minute` `--sky` `--season` `--bookmarks` `--snapshot` `--snapshot-mark` `--ready` `--stop-after` `--replay` `--mark` `--spectacle-times` `--at-mark` `--size` `--panels` `--portrait-area` `--panel-size` `--cue` `--moment` `--at` `--from-launch` `--hold-shot` `--seed` `--flock` `--locked` `--framing` `--paused` `--natural` `--exclude` `--gentle` `--speed` `--dim` `--soft-light` `--highlights` `--fps` `--follow-power` `--exposures` `--shutter` `--uncapped` `--frames` `--sample-at` `--warmup` `--single-sample` `--detail` `--adaptive` `--output` `--mp4` `--clip-mix` `--fullscreen` `--span` `--mirror` `--show-on` `--screen-mm` `--idle` `--ignore-pointer-motion` `--audio` `--mix` `--desktop-v1` `--stats` `--timings` `--diagnostics` `--feedback` |

The player reports the following fields. In the pack manifest, `files` lists the streams in order. Each `size` counts uncompressed bytes and `packed` counts compressed bytes.

| JSON object | Fields |
| --- | --- |
| `fjord --studio-info` | `options`, `max_lead_seconds`, `watch_from_launch`, `held_advance`, `held_rewind`, `held_snapshot`, `held_clip`, `held_clip_fps`, `clip_mix`, `pause_after_playback`, `paused_step_fps`, `paused_back_frames`, `paused_half_steps`, `paused_history_keys`, `mark_subframes` |
| `fjord inspect` | `version`, `id`, `pack_version`, `required_capabilities`, `dependencies`, `title`, `licence`, `attribution`, `credits`, `treatment`, `landscape`, `moon`, `files` |
| `files[]` | `name`, `size`, `packed`, `sha256` |

Use [stage.py](stage.py) on the native Linux build host, with Python 3.11+, the matching Rust toolchain including its documentation, and the offline Cargo registry cache. Start from a **trusted build record** obtained separately from the files being checked. A locally computed digest alone cannot establish where an executable came from.

For the [18 December test build](../studies/fjord/native/evidence/pair/2026-12-18.json), set `PLAYER` and `PACK` to the two measured files and `DESTINATION` to an unused directory name. Run in this directory with a new destination under private storage.

```sh
python3 -B stage.py ../studies/fjord/native/evidence/pair/2026-12-18.json "$PLAYER" "$PACK" "$DESTINATION" &&
    (cd "$DESTINATION" && sha256sum --strict -c pair.sha256)
```

The player was built at [13c3d20](https://github.com/crowbaros/murmuration/commit/13c3d20329db3a3a10e0c3b8fbe799942a7048b8). In [PR #11](https://github.com/crowbaros/murmuration/pull/11), only the native README changed between that revision and the [merged player](https://github.com/crowbaros/murmuration/commit/83014bb52dc32d4000ac088a631376669a587965). Executable bytes can vary across builds. For another build, test it with the intended pack and record its source commit, native target, compiler version, registry package count, Void root and glibc version, and the three SHA-256 digests in the same format. Count non-root packages from `cargo metadata --offline --locked --format-version 1 --filter-platform TARGET` on this single-crate project. Keep earlier records and working directories for rollback.

Staging checks the lockfile and both copies before it runs the player. It reads the adjacent pack with `inspect`, saves the checked manifest and art credits in `Fjord.json`, waits for the [desktop greeting](#desktop-idle-session-v1) and closes the pipe before playback. The new directory also keeps the source record, code licence, lockfile, Rust library copyright and [dependency notices](notices.py). After flushing the staged files to disk, the last step publishes `pair.sha256` in the order `fjord`, `Fjord.pack`. An existing directory is never replaced. Discard any interrupted staging directory without the completed pins. Installation, permissions and activation belong to the host.

The private test copy contains 91,274,612 bytes across nine files, including the 20,458,248-byte player and 67,491,823-byte pack. Staging matched all 172 registry archives to the lockfile, including build tools. It retained nested notices for QuickJS, WebP and the Wayland protocols, used the same-version rquickjs licence for its core and system crates, and included Apache 2.0 terms for spirv and profiling.

The [libwebp-sys 0.9.6 manifest](https://github.com/NoXF/libwebp-sys/blob/4007a323c1dcc4ad11d70ddadffc51ecfa1dbb5e/Cargo.toml) names XianYou and Kornel Lesiński as authors and declares MIT. The crate supplies no separate wrapper licence file. Staging credits those authors and the contributors in the MIT terms from the build toolchain. The bundled WebP library keeps its own authors, licence and patent notice.

The Wayland window frame embeds [Cantarell Regular 0.05](Cantarell-OFL.txt) as a fallback font. Staging adds its SIL Open Font License 1.1 and credits to `THIRD-PARTY.txt` alongside the MIT licence for `sctk-adwaita`. Generated Wayland protocol sources retain their `LICENSES` terms and XML copyright credits there as well. Review the font again when the crate digest changes. Check the complete package against the [asset rights](../ASSETS.md) before redistribution. Keep the build and generated notices out of Git.

### Package a Void build

Start with the [Void build](#build) and its independent [build record](../studies/fjord/native/evidence/pair/2026-12-29-v1-void.json). Export the same `VOID_SYSROOT`. Set `RECORD`, `PLAYER` and `PACK` to the three inputs and `DESTINATION` to a new directory in private storage outside Git. Run from this directory with the matching Rust toolchain and offline Cargo cache.

```sh
python3 -BS stage.py --void-release "$RECORD" "$PLAYER" "$PACK" "$DESTINATION" &&
(
    set -e
    cd "$DESTINATION"
    sha256sum --strict --check archive.sha256
    cd pair
    sha256sum --strict --check ../files.sha256 pair.sha256
)
```

Before running the copied player, staging checks its loader, libraries and glibc requirement again and compares the Void versions and target with the record. The nine files in `pair/`, including `pair.sha256`, go at the root of `fjord-void-x86_64.tar.xz` in name order. USTAR headers use the Unix epoch, numeric owner and group zero, mode 0755 for the player and 0644 for everything else. XZ uses preset 6. The two lists `archive.sha256` and `files.sha256` stay beside the archive.

The two printed digests serve different purposes. `murmuration_sha256` covers the archive. For `murmuration_files_sha256`, [Base](https://github.com/crowbaros/crowbaros/blob/main/base/murmuration.py) hashes the UTF-8 bytes of `json.dumps(hashes, sort_keys=True)`, where `hashes` maps each filename to its lowercase SHA-256. Hashing the text of `files.sha256` gives a different value.

The [Fjord v1 candidate](../studies/fjord/native/evidence/pair/2026-12-29-v1-void.md) remains local. Publishing an archive and changing [Base’s configuration](https://github.com/crowbaros/crowbaros/blob/main/base/config.json) are separate steps. The [earlier prerelease](https://github.com/crowbaros/murmuration/releases/tag/fjord-void-2026.12.21) carries the [Waterfall build](../studies/fjord/native/evidence/pair/2026-12-20-waterfall-void.json).

The later [SDR highlight check](../studies/fjord/native/evidence/pair/2026-12-27-highlights-void.md) repeats packaging and compares 448 pictures from the unpacked Void player with a standalone build. That review archive remains local. The [weather build](../studies/fjord/native/evidence/pair/2026-12-28-rain-void.md) compares three simulated absences and all 29 Studio illustrations on both players. The [marked flight build](../studies/fjord/native/evidence/pair/2026-12-28-flight-void.md) checks the live picture against 40 frames from three film programmes. The [F12 comparison](../studies/fjord/native/evidence/pair/2026-12-28-frames-void.md) follows the flock from a paused picture into a clip at 17:40:09 and 7:40:16.

### Waterfall review builds

The [standalone build](../studies/fjord/native/evidence/pair/2026-12-20-waterfall.json) and [Void build](../studies/fjord/native/evidence/pair/2026-12-20-waterfall-void.json) share the same pack. Both passed staging with 172 registry packages. The Void player needs glibc 2.39 and the checked root supplies 2.41. On the build host, the two players produced identical 960 × 540 RGBA frames at one-second intervals through 150 seconds of Squall. This checks rendering on that host. It leaves installed CrowbarOS playback and physical displays for separate review.

The standalone executable matched byte for byte between a source archive and the checkout on the same host. Both used Rust 1.99.1 and fresh build directories. To repeat the path mapping used in this comparison, set `BUILD` to a new absolute directory under your home directory and run from the native crate.

```sh
(
  : "${BUILD:?Set BUILD to a fresh directory}"
  export CARGO_TARGET_DIR="$BUILD/target" CARGO_BUILD_BUILD_DIR="$BUILD/work"
  export RUSTFLAGS="--remap-path-prefix=$HOME=home"
  export CFLAGS="-ffile-prefix-map=$HOME=home -ffile-prefix-map=$CARGO_BUILD_BUILD_DIR=build"
  cargo build --offline --release --locked --bin fjord
)
```

Use separate output directories for the two builds. For the Void build, set `VOID_SYSROOT` as above, export `CXXFLAGS="$CFLAGS"` inside the subshell and replace the Cargo command with `./build-void.sh --offline --bin fjord`. Toolchains and build environments can change the bytes. Keep each record with its tested pair.

## Watch

Without a cue, the player picks up the inlet clock. A cue can stage a local event or choose a lens and starting time. Weather and ordinary flight continue afterward. Use **0** to catch up with the world. The seed defaults to 9801. An explicit `--moment` sets the start in world seconds. `--at` adds an offset.

Use `./fjord --moment 91280 --at 812 --paused` to open on the Witness in the moonlight. **Space** releases the hold and lets the flight continue. Add `--locked` to watch from shore. The camera stays there when the birds move.

| Keys | Direction |
| --- | --- |
| Space, F, Esc | Pause, toggle fullscreen on one window, leave |
| F2, −, + | Mute, lower or raise the volume with [sound enabled](#listen-from-shore) |
| `,`, `.` | Previous or next frame while paused (1/30 of a world second) |
| `<`, `>` | Previous or next half frame while paused (1/60 of a world second) |
| Backspace, End | First or last available frame in the [paused second](#continue-from-a-picture) |
| ←, → | Move back or forward thirty seconds of playback, including while paused |
| ↓, ↑ | Slow down or speed up within the [flight speed limit](#slow-the-flight) |
| H | Keep the last picture sent to this window when `--bookmarks` is enabled |
| C, M, D, N | Fixed camera, gentle motion, dim light, ordinary flight only |
| 1, 2, 3 | Blue hour, The Gathering, The Hanging River |
| 4, 5 | Both eyes, Catchlight |
| 6 | The Answer |
| G, O, E, P | The Great Crow, The Awakening, The Eclipse, The Passage |
| A, W, R, L | Fly alongside, meet the Witness, perch, land |
| Z, Q | Approach the lookout, study the profile |
| B, K, J, S, X, Y, U | Last Bird, Leviathan, Cove, treeline, crosswind, Narrows, Divide |
| V, T, I | Feather, Stillness, Inversion |

```sh
./fjord --fullscreen --cue awakening --at 7
./fjord --locked --cue gathering --seed 2
./fjord --gentle --dim --fps 30
./fjord --adaptive --cue gathering
./fjord --span --idle
```

Gentle mode caps the clock at 48%, holds the camera, omits spectacles and thins the bank. An idle preview exits on a key, pointer travel, click, scroll or touch. Use `--idle --ignore-pointer-motion` to keep watching when the pointer moves. Clicks, scrolling, touch and keys still end the preview. It neither installs a screensaver nor grabs input. A desktop adapter must stop the process at lock. A renderer failure simply ends this client.

In `watch --idle` and a [desktop visit](#desktop-idle-session-v1), the first landscape is already visible. It brightens smoothly over 1.2 seconds, even at quarter speed. All screens follow the same change in light. The [highlight limit](#limit-highlights) still applies. Input can end the visit throughout. A paused preview goes straight to the selected light. Offline pictures, flight recordings and saved scene files omit the transition.

For a visit with a definite end, try `./fjord watch --span --stop-after 1200 --moment 165900 --flock 2048 --adaptive`. The timer counts twenty real minutes from the first picture. Speed, pause and display changes leave its deadline in place. **Esc** still ends the flight immediately. Use 1 to 86400 whole seconds. Standalone `--idle` previews can use the timer. The desktop protocol keeps its own stop signal.

With `--stats` and `--stop-after`, the player reports each view’s film rectangle, pixel size, scale and refresh rate in millihertz alongside the ordinary periodic reports. A zero rate means the compositor did not supply one. No connector names enter the log. Use the [screen visit](../studies/fjord/trial/README.md#measure-playback-on-the-current-desktop) to collect timing and available battery readings on the current Wayland desktop.

Before opening the first window, the player prepares the scene pipelines for the chosen sample count while it loads the coast and the birds. The packer’s size bounds and asset digests are checked before the scene can run. On four or more available cores, the two large terrain maps load together in one sequence while a second worker takes the other maps. The flight clock starts after preparation.

With `--stats`, `decoded_ms` measures startup through pack and world loading. The `prepare_ms` timer covers renderer creation, uploads and pipeline preparation. Compare the pipeline count at startup and exit to check for first-use work during the shot. Recording and measurement create pipelines on demand. Use the [opening trial](../studies/fjord/trial/README.md#first-picture) to measure the wait for the first landscape.

### Slow the flight

Try a half-speed turn at Last light. Follow a bird on the leading edge as the flock turns across the gap. Press **C** to watch the same flight from shore.

```sh
./fjord watch --moment 383600 --weather clearing --flock 2048 --natural --speed 50
```

Set `--speed` to a whole percentage from 25 to 100. The default is 100. **↓** and **↑** step through quarter speeds up to the limit you chose. At 63% the available speeds are 25%, 50% and 63%. Gentle keeps the lower of that speed and 48%. Changes take effect at the current instant, even while paused. The keys affect only this visit.

The chosen opening, camera, flock size and frame cap stay the same. At 50%, a ten-second recording shows five seconds of the flight. The sky and weather follow the slower clock. After an absence, persistent weather still catches up to the calendar. The sound follows each swell and wingstroke at its original pitch.

`--at`, `--from-launch` and `--sample-at` measure world seconds. At 50% and 30 fps, frame 600 is ten world seconds into the flight. **→** moves forward fifteen world seconds at that speed. The [desktop protocol](#desktop-idle-session-v1) still has its original Gentle setting. Version 1 study bookmarks cannot save a speed.

### Frame a fixed view

Use [Studio’s viewfinder](../studio/README.md#frame-a-fixed-view) or give `--framing ZOOM,LEFT,TOP` with `--locked` or `--gentle`. All three values are whole percentages. Zoom ranges from 100 to 200. Left and top give the share of the spare width and height to leave outside the picture on those sides. Use 0 to touch an edge, 50 to centre and 100 to touch the opposite edge. At 100% zoom the whole inlet is visible.

```sh
./fjord watch --sky fjord --moment 5376900 --weather fair --flock 2048 \
  --natural --locked --framing 200,40,30
```

At 960 × 540 the example selects the rectangle starting at (384, 162) from the upper left of 1920 × 1080 film. The player draws the foreground at the output resolution. Zoom can increase the cost of the shared background up to the [buffer limits](#capture-and-measure). The position follows resizes and applies to the entire panorama before [panel selection](#compose). The crop can exclude a bird or part of a formation. **C** releases the frame when the camera moves and restores it on return. Gentle keeps the view fixed.

### Soften light changes

Add `--soft-light` to spread the shadow of The Eclipse over the slow gathering of the flock. At full cover the shadow is just as deep. In daylight less light reaches the wings, mist and water as the corridor opens in The Passage. Try each flight with and without the option.

```sh
./fjord watch --cue eclipse --weather fair --flock 2048 --soft-light
./fjord watch --cue passage --weather clearing --flock 2048 --locked --soft-light
```

The [lighting adjustment](src/soft_light.rs) gives four fifths of the eclipse shadow to the wide spiral and one fifth to the short crossing of the disc. In The Passage the shade changes over the full crossing and the daylight shaft has half its usual strength. The effect fades through twilight, leaving the moonlit glints intact. The flock, camera and ordinary sky keep their timing. Wings can still cross bright parts of the sky. This setting gives no guarantee about flashes or the brightness of a display.

The option works for scheduled and directed flight, standalone idle previews, captures and shared scenes. It leaves the desktop protocol and study bookmarks alone. On replay either a saved `soft_light` choice or the local option enables it. With the option off, the field is absent and existing scenes keep their flight digest. You can set the [highlight limit](#limit-highlights) independently.

### Limit highlights

Use [Studio’s slider](../studio/README.md#limit-highlights) or add `--highlights PERCENT` to `watch`, `still`, `record` or `scene`. Choose a whole number from 1 to 100. The default 100 leaves the picture unchanged. **D** still toggles the separate `--dim` setting for the whole picture.

```sh
./fjord watch --sky fjord --moment 5244600 --weather fair --natural --highlights 61
```

At 61%, the maximum red, green or blue value in a raw 8-bit SDR picture is 155. Pixels whose brightest channel is 93 or less stay unchanged. Above that, a [smooth curve](src/highlights.rs) scales all three channels together. The same table applies after shutter integration in captures and after display sampling in the [presentation shader](src/blit.wgsl), before conversion for sRGB surfaces. A driver can round surface values differently. Video compression and subsequent display processing can change the levels. The setting cannot specify physical luminance or control HDR.

The lower of the local and saved limits wins on replay. Scenes with a limit below 100 include `highlights` and add the curve and presentation shader to the flight digest. The player omits the field at 100, keeping earlier flight identifiers. Study bookmark creation and the desktop v1 protocol retain their existing controls.

With a Vulkan adapter, run `cargo test --locked --test highlights -- --ignored --nocapture` to compare the presentation shader against capture on RGBA and BGRA surfaces. [Studio’s capture check](../studio/check_capture.py) compares the slider example’s curve with the native output, including a five-exposure view across two panels.

### A steering flock

Open [Flight over the fjord](../studies/fjord/native/evidence/flight/index.html) locally in a browser with H.264 support. The 30 silent excerpts play straight from the checkout. Press **Space** to play or pause, **C** to change cameras, **←** and **→** to step one frame, or **F** for full screen. Pausing saves the shot, camera and frame in the address. The clock counts from the launch of the flock, including the time before the cut.

The page opens on Waterfall from shore, paused. Choose [The low turn at 01:27](../studies/fjord/native/evidence/flight/index.html#waterfall/2610/shore) to follow the flock down to the spray. Press **A** for the panorama and **J** to mark the join. A very wide window opens on that panorama. Headland and The split have panoramas too. Changing width holds the same moment where the cuts overlap. Outside the overlap the other film starts at its first frame.

For the [evening on the ledge](../studies/fjord/native/evidence/flight/index.html#ledge/4050/moving), start on the moving camera. Watch the feathers above the legs as the crow looks up. Press **C** to stay with the flock over the ridge. In [Climb](../studies/fjord/native/evidence/flight/index.html#climb/1920/moving) the nearest birds clear the cloud. In [Overlook](../studies/fjord/native/evidence/flight/index.html#overlook/1560/moving) watch the flock pass across the Moon, then jump to [The glide](../studies/fjord/native/evidence/flight/index.html#overlook/3390/moving). At [10:38 in the sunset flight](../studies/fjord/native/evidence/flight/index.html#gathering/19140/moving) a hundred thousand distant birds rise behind the smaller flock. The [recording notes](../studies/fjord/native/evidence/flight/2026-12-20-waterfall/README.md) pair the views and give the launch commands.

In [Squall at 00:48](../studies/fjord/native/evidence/flight/index.html#squall/1440/moving) a crow spreads its outer feathers beside the camera. The rain clears by [High pass at 02:12](../studies/fjord/native/evidence/flight/index.html#high/3960/moving). Change cameras to see the second flock turn over the trees. [Through the rain](../studies/fjord/native/evidence/flight/2026-12-20-squall/README.md) gives the launch and the checks for cloud light and framing.

Watch [the crest from shore](../studies/fjord/native/evidence/flight/2026-12-19-return/west.mp4) or [move with the birds](../studies/fjord/native/evidence/flight/2026-12-19-return/headland.mp4). The first few roll west above the headland while the tail is still climbing. In [a smaller flock](../studies/fjord/native/evidence/flight/2026-12-19-return/turn.mp4) the birds low over the rock meet the ones coming back through the pale sky. [Watch the smaller turn from shore](../studies/fjord/native/evidence/flight/2026-12-19-return/shore.mp4).

The first command opens the westbound flight. The second starts the smaller flock. Press **C** for the other camera. The offline clips begin 24 and four seconds into the respective flights.

```sh
./fjord watch --flock 8192 --moment 383741 --weather clearing --seed 1 --natural --locked
./fjord watch --flock 2048 --moment 383600 --weather clearing --seed 9801 --natural
```

Add `--span` to follow the flock across the desk. In [The split across two screens](../studies/fjord/native/evidence/flight/2026-12-20-span/README.md), watch the two streams meet over the gap in the hills. That moment comes 15 seconds into the panorama and 27 seconds after launch.

Stay with the smaller flock until the Witness leaves the ledge at about 02:24. A little over a minute in, the birds cross in front of the waterfall. Watch the far edge rise while the lower line follows the water. Press **C** to see the two streams from shore. On later turns the flock can disappear behind the cape. Headland and The split preserve the earlier flight, before the longer crossings and travelling gusts.

See [the approach to The Great Crow, capture instructions, credits and twenty-minute survey](../studies/fjord/native/evidence/flight/2026-12-19-return/README.md). Compare [the first travelling turn](../studies/fjord/native/evidence/flight/2026-12-19/README.md) or the original steering bank in fair weather in [the lift](../studies/fjord/native/evidence/flight/lift.mp4) and [the shore](../studies/fjord/native/evidence/flight/shore.mp4). Use the [earlier player and recording instructions](https://github.com/crowbaros/murmuration/tree/83014bb52dc32d4000ac088a631376669a587965/studies/fjord/native#a-steering-flock) with those [checksums](../studies/fjord/native/evidence/flight/SHA256SUMS).

`--flock N` adds 1 to 8,192 steering birds to the authored flights. Omit it or use zero to see the original study. The bank turns in the wind and each bird follows its neighbours at 60 steps per world second. Gentle mode slows the whole flight and keeps the requested steering count.

As a figure takes shape the steering birds give way in small groups. Watch the lower edge of the flock as The Great Crow comes in from either shore. The birds nearest the incoming wing start to disappear first. Each bird keeps flying while hidden, and the leaders return first. The bank holds still with the others in The Stillness and disappears during The Last Bird.

By default, the bank starts at the first sampled instant. The seed and count set the opening. `--at` alone chooses the inlet time and starts a fresh flock there. Seeking or choosing a cue during playback keeps the existing birds. Pausing holds them. After a stall the player advances at most eight ticks per picture and drops the backlog. Offline recording takes every step. Weather checkpoints store no bird positions. Study bookmarks exclude `--flock`. A [Studio scene](#share-a-flight) stores its own count.

To capture a turn already in progress, add `--from-launch` to `still`, `record` or `track`. The player advances the flock from the first exposure of the opening through the selected `--at` offset, from 0 to 1,200 world seconds. It samples the wind at each steering tick and skips drawing the intervening pictures. For a matching frame, keep the same moment, seed, weather, flock count, camera, comfort settings and shutter. During Gentle flight the world advances by at most 0.48 seconds per second of footage. The [Studio comparison](../studio/check_capture.py) checks the following Last light turn from both cameras.

```sh
./fjord still --moment 383600 --seed 9801 --weather clearing --flock 2048 \
  --natural --from-launch --at 19.5 --output Turn.png
```

A marked clip uses the same exposure times as the corresponding frames of a recording from launch. For example, at 30 fps and full speed, start at `13:30:10` (frame 24,310). Frame 205 of the clip is frame 24,515 of the flight. At 37% speed, frame 20,700 of a 30 fps recording reaches `4:15:09` in world time. Keep the recording speed and frame rate the same when comparing a sequence. A mark can also fall between the frames of a film.

To revisit [the crossing at 17:40.3](../studies/fjord/trial/2026-12-27-crossings/README.md), use the long evening with spectacles off. Add `--locked` to stay on shore. The progress reports count steering ticks. A dense flock can take several minutes to reach the far end of a flight.

```sh
./fjord still --moment 165900 --seed 9801 --weather changing --flock 2048 \
  --natural --from-launch --at 1060.3 --stats --output Crossing.png
```

With `watch --stats`, `steering` counts simulated birds even when hidden and `tick` identifies the earlier of the two poses being interpolated. In `track`, look for the band with `kind` 9. Its samples and shadow use the same positions as the visible birds. The `visibility` counts (`full`, `partial`, `hidden`) describe the transition across the entire bank. The `centres` count tests framing alone. Neither count accounts for terrain or overlap. During the hold at the peak the band drops out of the survey.

Use `--sample-at 0,5.12,5.137,20.14` in `track` or raw `record` to inspect a few exact instants in one flight. Give increasing world seconds starting at zero, up to 1,200. Each value produces one survey line or RGBA picture. The flock steers through every intervening tick. These irregular samples take the place of a frame rate, frame count and shutter.

To revisit a steady flight from its timing log, set `--at` to the first submitted `world_s` minus the launch moment. Subtract that first `world_s` from every selected picture to get the sample offsets. Keep the original moment, camera, weather, seed, flock and panel geometry. Gentle already runs more slowly in the log. A seek, a change of controls or steering steps dropped during live playback can invalidate the reconstruction.

To check close passes, run `cargo run --locked --release --example spacing -- "$PACK"` from this directory. Append `--dense` for [two twenty-minute flights with 8,192 birds](../studies/fjord/native/evidence/flight/2026-12-20/README.md#close-passes-at-8192-birds). The [survey](examples/spacing.rs) compares the paths of the steering birds between ticks, independently of their neighbour search. The closest pass occurs at `(tick + fraction) / 60` seconds after launch. The gap measures the distance between centres. Wings can extend into that space.

Add `--poses` to either survey to [compare a whole flight](../studies/fjord/native/evidence/steering/2026-12-20/README.md#did-the-birds-move) after a steering change. The last column gives one SHA-256 per flight, covering launch and every completed tick in bird ID order. Each pose contains seven little-endian 32-bit floats in order of position (x, y, z), velocity (x, y, z) and wing phase. Use the same pack, target and compiler for comparisons. The digest covers the simulation before the player adds roll and draws the birds.

### Continue from a picture

Open [After rain](../studies/fjord/native/evidence/flight/2026-12-28-rain/README.md) nine seconds and one frame into flight. From this directory with the [built player](#build) in `PLAYER` and the pack in `PACK`, run

```sh
"$PLAYER" watch --pack "$PACK" \
    --replay ../studies/fjord/native/evidence/flight/2026-12-28-rain/after-rain-moving.json \
    --paused --from-launch --at 9.033333333333333
```

Change cameras with **C**. Tap `,` for frame 270 and `.` to return to 271, then press **Space** to fly. Try `--mirror` on two screens. For the [late crossing](../studies/fjord/trial/2026-12-27-crossings/README.md), use `--moment 165900 --weather changing --flock 2048 --natural` in place of `--replay` and its file, and `--at 1060.3`.

With `watch --paused --from-launch`, the player steers from the opening to the chosen time before showing a window. The approach can take several minutes. A terminal interrupt or Cancel in Studio can stop it. While paused, each press of `.` advances the picture by 1/30 of a world second at any playback speed. Tap `,` to go back over the last 30 frames. With `--from-launch` these include the second before the selected picture, up to the start of the flight. Even if several presses arrive before a redraw, the flock makes each turn in sequence.

For the pictures between frames, use `<` and `>` (**Shift** with comma and period on a US keyboard). Each step takes 1/60 of a world second. In After rain, tap `<` once at frame 271. The [time on an F12 picture](#return-the-time-with-a-picture) is now `0:09:00.50`. Tap `>` to return. A whole step from a half frame keeps the half.

Press **Backspace** to see the earliest available frame and **End** to return to the latest. In After rain above, the first jump takes you from frame 271 to 241. Step to 242 and try the other camera. **End** returns to 271 in that camera. Going forward past 271 moves the one-second window with you.

Pausing a moving flight lets you retrace the steps taken since that pause. With a [replayable time report](#return-the-time-with-a-picture), you can also return through the last second that played. Resuming starts a new history. Seeking, changing Gentle or Natural and calling a spectacle clear it. Switching cameras, zooming, dimming or adjusting speed keep it. Once you resume, live playback has the usual limit of eight steering ticks per frame. The clock, weather, camera, flock and light are the same choices as for a still. Keep picture size, detail and sampling the same to compare pixels.

`--from-launch` accepts up to 1,200 world seconds. In live playback it requires a paused, interactive flight without `--state` or a study bookmark. The option stays outside idle sessions. `--at` by itself keeps its original behaviour.

The [private Wayland check](tests/snapshots.py) covers F12 and both cameras at the mark above, single and repeated steps in both directions at 37% speed, jumps to both ends across a camera change, a zoomed step and a twenty-minute approach with 16 steering birds and a 4 KiB status pipe.

Just before the hold in The Stillness, the steering clock advances by less than a microsecond from frame 242 to 243. Older recordings could reuse the earlier wing position. [Studio’s capture check](../studio/README.md#checks) compares the recorded frame with a separate still at `0:08:03` from each camera.

### Keep a shot for another camera

In [Studio](../studio/README.md#save-a-still-or-a-clip), a late preview can lend the steered flock to another view anywhere in the same flight. To try the [pipe](src/retake.rs) directly, start in a fresh private directory with the checked player and pack together. The first command-line request writes the small viewfinder. The three JSON lines choose a moving still at that instant, another one frame earlier and an eight-second clip from shore starting one frame after the original picture. Use absolute paths for the new files.

```sh
python3 -B - <<'PY' | ./fjord still --hold-shot --from-launch --at 1060.3 \
    --moment 165900 --seed 9801 --weather changing --flock 2048 --natural \
    --locked --size 960x540 --output Finder.png --stats
import json
from pathlib import Path

print(json.dumps({"size": "1920x1080", "locked": False,
                  "output": str(Path("Moving.png").absolute())}))
print(json.dumps({"size": "1920x1080", "locked": False,
                  "output": str(Path("Earlier.png").absolute()),
                  "rewind_to": "17:40:08"}))
print(json.dumps({"size": "1920x1080", "locked": True, "framing": [160, 60, 70],
                  "output": str(Path("Shore.mp4").absolute()), "seconds": 8,
                  "advance_to": "17:40:10"}))
PY
```

`--hold-shot` requires a steering flock. Use `--from-launch` for a single-exposure still or a short MP4 preview. For a [paused F12 picture](#return-the-time-with-a-picture), use `--snapshot-mark`. It excludes idle, replay, bookmarks, panel crops, portrait regions and `--sky local`. Use a trusted private pipe. Each line is at most 8 KiB including the newline. Give `size`, `locked` and a new `output`. Optional `framing` uses the usual [fixed view](#frame-a-fixed-view). A PNG leaves the player waiting for another request. A `seconds` field from 1 through 30 records a 30 fps MP4 and ends the session. Add `"fps": 60` for twice as many pictures over the same interval. Check `held_clip_fps` in `--studio-info` or look for `shot-60` on the pipe first. The rate applies to that movie alone. To [include sound](#record-the-sound-of-the-fjord), add `"clip_mix": [30,30,100]` to that request. Look for `clip_mix` in `--studio-info` or `shot-mix` on the held pipe first. The next request starts silent again.

To keep steering after a preview, start with `record --hold-shot --from-launch --fps 30 --frames 360 --mp4 preview.mp4` and the same opening choices. Use one exposure and limit the recording to 30 seconds, or 900 frames at 30 fps and 1,800 at 60 fps. For the same twelve seconds at 60 fps use `--fps 60 --frames 720`. Or send `"keep_clip": true` alongside `seconds` on an existing pipe. The player finishes the MP4 and restores the birds to its first exposure. The next request can ask for that picture, a moment in the film or a different view. Use `held_clip` in `--studio-info` before launch or look for `shot-clip` in the reply before asking an existing session to keep a preview.

After each held picture or film the player releases the renderer and pack. It prints `shot-60`, `shot-mix`, `shot-clip`, `shot-rewind`, `shot-forward` and `shot-ready` on separate lines on standard error. Wait for `shot-ready` before sending the next request. The next view reloads the pack and checks its digest against the first one. Closing the pipe ends the wait. The held flight stays in memory and never enters a checkpoint or scene file.

The first picture also prepares the shaders for that view. On a driver with Vulkan pipeline caching, [another camera](../studies/fjord/trial/README.md#time-a-change-of-camera) can reuse up to 16 MiB of compiled data in the same process. The first wait keeps no Vulkan instance. Once you request another view, the player keeps one instance for the remaining requests. This avoids repeatedly loading the driver, which can exhaust static thread-local storage. The player still releases the device, textures and pack between pictures. On glibc it also asks the allocator to return unused pages. Time each request through `shot-ready` to include that work.

Choose one [time mark](#share-a-time-in-the-flight) from `0:00` through `20:00`. Use `rewind_to` for an earlier picture or `advance_to` for a later one. Omit both to stay at the current time. Count from launch at 30 frames per world second, even for a slow clip. Older players can change time only in the directions they report. Use a fresh launch for other directions or different weather.

In a slow clip, a picture can fall between both a millisecond and a world frame. After `shot-clip` the private pipe also accepts an integer count of 1/3000 seconds from launch. For example, at 37% speed the second picture of a 30 fps clip starting at 19.5 seconds uses `"advance_to": {"ticks": 58537}`. The [shared scene](#share-a-time-in-the-flight) stores that instant as `0:19:15.37`. At 60 fps the second picture comes halfway there. After `shot-60`, send `"advance_to": "0:19:15.185"` for this earlier picture. The twenty-minute limit applies to both forms.

The [player](src/flight/rewind.rs) remembers the flock near the start of each minute on the birds’ clock and about two seconds before a long approach ends. When you go back it restores a pose and steers forward to the new mark. If you move ahead again, it can use a later pose from the first approach. A final recording without `keep_clip`, resuming the flight or closing the player releases these poses.

### The first fifteen seconds

Some idle visits open on a pan across the outer coast. Look above the snow for a fold of birds coming over the ridge. It passes while the steering flock is still out over the inlet. Compare [two moving and fixed views](../studies/fjord/native/evidence/flight/2026-12-27-arrival/README.md) and check the first fifteen seconds of 48 openings.

```sh
./fjord watch --idle --moment 209076 --flock 2048 --seed 9801 --natural
./fjord still --idle --moment 209076 --flock 2048 --seed 9801 --natural --at 9 --from-launch --output ridge.png
```

The [idle opening](../ARCHITECTURE.md#birds-and-air) needs a moving camera and a nonzero steering flock. The extra birds follow an authored path. Fixed camera, Gentle, Calendar, a directed cue, a replay and ordinary Studio playback keep their own choreography. In `watch`, input dismisses the idle preview.

Use `--idle` with `still`, `record` or `track` to sample the same crossing offline. Choose the start with `--moment` and advance from it with `--at` and `--from-launch`. These commands keep the steering seed you choose. A [desktop visit](#desktop-idle-session-v1) also varies the steering seed with the launch minute.

Watch [the first light](../studies/fjord/native/evidence/flight/2026-12-27-light/README.md) on a live Wayland output. Compare the moving and fixed cameras, try the same sunset in Studio and check the rise on two mirrored screens.

```sh
./fjord watch --idle --moment 386529 --flock 2048 --seed 9801 --natural --stop-after 16 --fps 30
```

### An ordinary evening

Start with `./fjord watch --moment 165900 --seed 9801 --flock 2048`. For the same twenty minutes with the spectacles switched off, add `--natural`. The banks still turn and the Witness can glide past. Visitors tied to a formation leave with it. The Last Bird no longer empties the inlet. Press **N** during playback to switch between the two. During a directed spectacle, switching to ordinary flight cuts straight to the inlet schedule. Switching back restores the cue at its current time.

To keep the Great Crow but skip the corridor of birds and the suspended flock, add `--exclude passage,still`. The banks turn normally at those times. The other opportunities keep their places. Choose any combination of `great`, `eclipse`, `passage`, `plume` (The Feather), `still`, `inversion`, `leviathan`, `awakening` and `last`. Omit spaces and use each name once.

Exclusions stay in effect through **N**, Gentle, camera changes and shortcuts. Skipping the Great Crow also skips Encounter. Skipping the Awakening covers Gaze, Catchlight and Answer. An excluded opening cue keeps its starting light and leaves the flight undirected. This setting applies to standalone playback and capture. The desktop v1 protocol still has a single switch for all spectacles.

In the first minute the camera looks across the Divide. Watch the high flock cross the Moon as another bank turns below it. On the descent, the snow ridge comes back into view through breaks in the cloud. In daylight the camera leaves room for the cloud bank below the peaks. The fixed camera stays at the inlet.

In [the moonlit turn](../studies/fjord/native/evidence/flight/2026-12-20/README.md), watch the two cameras part company after 08:14. Press **C** to stay with the flock while the moving camera follows the Moon. At 14:36, watch birds climb over the gap between the ridges. [Measure the same flights live](../studies/fjord/trial/README.md#measure-the-filmed-flights).

Omit `--flock 2048` for the earlier study. [Compare The Last Bird and ordinary flight](../studies/fjord/native/evidence/natural/last.webp) at 13:36.322. The left view follows the lone crow. The right shows the same world second with `--natural`. Then [follow an ordinary glide](../studies/fjord/native/evidence/natural/glide.mp4) or [watch from shore](../studies/fjord/native/evidence/natural/locked.mp4) at 15:40.896.

These are offline Vulkan review captures at 960 × 540 per view with seed 9801. ImageMagick joined the two stills at world second 166716.322 and encoded the comparison as WebP. Both six-second SDR clips start at 166840.896 with `--natural`, the second with `--locked`. FFmpeg encoded them at 30 fps with libx264. The [Fjord credits](#credits) apply to all three files. [Checksums](../studies/fjord/native/evidence/natural/SHA256SUMS) cover the review copies.

### Listen from shore

Sound is off by default. With PipeWire running and `pw-cat` on your path, try `./fjord watch --audio --cue encounter --at 29`. Listen for wingbeats as the Witness comes close, then for the water as the bird glides. Gusts move across the stereo field as the wind turns. Rain and runoff make the wash on the shore louder.

Use `--audio --mix 30,30,100` for the **Flight** preset from [Studio](../studio/README.md#mix-the-sound) or `--audio --mix 100,40,30` for **Shore**. The three whole percentages control water, wind and wings in that order. The original levels are `100,100,100`. At `0,0,0` the player opens no stream. **F2** mutes or resumes. **−** lowers the whole mix by ten percentage points down to 10%. **+** or **=** raises it back to 100%. These keys only work during a visit that started with sound enabled and at least one layer above zero.

[Compare the two presets and three isolated layers](../studies/fjord/native/evidence/sound/2026-12-27-mix/README.md). Listen to the same seven seconds in [fair weather](../studies/fjord/native/evidence/sound/fair.ogg) and [rain](../studies/fjord/native/evidence/sound/rain.ogg). These are the first seven seconds of stereo PCM sent to a private playback sink at 48 kHz during the shot above with `--span` and `--weather fair` or `--weather rain`. FFmpeg fades the last quarter second and encodes Opus at 80 kb/s without level adjustment. [Checksums](../studies/fjord/native/evidence/sound/SHA256SUMS) and [credits](#credits) accompany the excerpts.

One stereo stream serves the whole panorama. **Space** pauses the picture and fades the sound over 10 ms. The worker allows up to 120 ms for a visible pause to drain. Dismissal, hiding and a quick resume interrupt the fade. Suspension and loss of the last visible output stop the stream. If Wayland withholds frame callbacks without reporting visibility, sound stops after two frame periods or 250 ms, whichever is longer. Fresh pictures bring it back. The player queues at most 40 ms of sound in its pipe. A stalled reader can resume on the same stream. Device buffering adds its own delay. If the helper is missing or exits, the player continues silently.

`--idle` always stays silent. Only `watch` accepts `--audio`. There is no music, network access, microphone or system audio capture.

### Record the sound of the Fjord

For a short MP4 with the **Flight** mix, use a new file and a local FFmpeg with libx264 and AAC. Add `--locked` with a different filename for the view from shore.

```sh
./fjord record --cue passage --weather rain --at 5 --from-launch --flock 2048 \
  --fps 30 --frames 240 --clip-mix 30,30,100 --mp4 Passage.mp4
```

`--clip-mix` sets water, wind and wings for this recording. Use three whole percentages from 0 to 100, with at least one above zero. Choose up to thirty seconds of video. The [track](src/audio/clip.rs) follows the centre of each exposure at the chosen speed and fades at both ends. The player generates stereo at 48 kHz from the same inlet and nearby birds as the picture. It needs no PipeWire connection.

Hear [this recording from either camera](../studies/fjord/native/evidence/sound/2026-12-28-passage/README.md). The [review player](../studies/fjord/trial/README.md#listen-to-the-passage) starts silent. Press **M** and **Space**, then try **5** for wings alone. The five review tracks come from separate exports of this scene.

Recordings without this option stay silent. Idle, raw frames, PNGs and scene files cannot carry a mix. A clip with only wings can be quiet for a long time away from a close pass.

### Desktop idle session v1

Launch `fjord watch --desktop-v1` directly with a fresh anonymous pipe for stdin and another for stdout. Keep the only writer to stdin in the host. Use `--pack PATH` for a separate pack, `--state DIRECTORY` to [remember weather](#persistent-weather-and-clock) and `--stats` for diagnostics. Idle sessions always stay silent. Drain or redirect stderr independently. Other playback and capture switches are excluded. Standalone `--idle` needs no pipes.

1. Read exactly `murmuration/1 ready\n` from stdout with a short host deadline. This is the only reply and indicates protocol support. The player has yet to load the pack or open Wayland. If the greeting is missing or different, close the pipe and continue ordinary desktop behaviour.
2. Recheck that playback is still wanted. Send one ASCII line on stdin within two seconds of the greeting. For example, send `murmuration/1 start eco fixed=1 gentle=1 dim=0 natural=1\n`. Here `\n` represents a single LF byte. Use the exact order, case and single spaces shown. The longest valid line is 62 bytes including LF.
3. Keep stdin open and quiet. Close the writer to cancel at any point, including during loading. After start, `stop\n` also works. **Any further byte ends the session**, even a partial or repeated command. To change settings or return after sleep, start a fresh process.

Both profiles enable [adaptive detail](#background-detail) and [spanning](#compose). Use `eco` for a 30 fps cap and 1,024 [steering birds](#a-steering-flock), or `balanced` for 60 fps and 2,048 birds. All four settings are required and take `0` or `1`. In order they select the fixed camera, gentle choreography, dim light and ordinary flight without spectacles. The camera setting has no desktop lock meaning. Geometry comes from Wayland.

On a desktop visit the steering flock can arrive from either shore. The player [chooses a course](../ARCHITECTURE.md#birds-and-air) once at launch. Two launches of the same profile in one calendar minute start those birds in the same positions. Later visits can begin with different birds without losing the weather. The flock keeps flying when the minute changes. This applies only to `--desktop-v1`. Standalone playback and captures keep the opening selected by `--seed` and `--flock`.

During startup the player checks the pipe between pack reads, image decoding steps, texture transfers, shader builds and mesh uploads. A withdrawal lets the workers finish the current operation and release their resources. A driver call already in progress can still take time. The host must continue with lock or sleep without waiting for the player.

For idle sessions, the player opens the weather checkpoint after graphics preparation and a fresh cancellation check. Reap the previous process before starting another one with the same state directory. The single-writer lock rejects overlapping visits to the same pack and seed.

Input already waiting at launch, a malformed or incomplete start, timeout or a closed pipe cannot start playback. A protocol error or startup failure can produce a nonzero exit. Treat every exit as final.

The [host](../ARCHITECTURE.md#desktop-idle-session-v1) must cancel on a wake event, lock, display sleep or suspend. Input delivered directly to a player window also dismisses it as in `--idle`. On CrowbarOS, Fulcrum handles input itself and applies **Wake on mouse** to both manual and timed visits. The player receives no input events.

Pipe cancellation wakes a waiting event loop. Synchronous pack and graphics work can take time to return, and an already submitted frame can still arrive. Never wait for the player to exit before securing or blanking the desktop.

### From the ledge

```sh
./fjord --cue lookout --moment 387022
./fjord --cue lookout --moment 387022 --locked
./fjord --cue profile --moment 45694
./fjord --cue profile --moment 8308 --gentle
```

[Lookout](../studies/fjord/lookout/README.md) begins with the same twelve seconds of gestures as the Blender, Unreal and Godot cameras. The shot continues in [the living inlet](../studies/fjord/FLIGHT.md#from-the-ledge). The fixed view shifts focus as the crow departs. The first two commands meet a bank on its own schedule. Expect The Great Crow at about 1 minute 50 seconds, with a close pass sixteen seconds later. Use `--natural` to leave out the transformation.

A longer landing or rest can become a close view on the [ordinary clock](../studies/fjord/FLIGHT.md#a-return-on-the-clock). Try the first command for a landing, a glance towards the water and a departure. The second sets a stationary lens on the same ledge before the arrival. Change `267` to `25409` in either command to follow the turn into the wing by moonlight. Each visit continues into the ongoing flight.

```sh
./fjord --moment 267
./fjord --cue lookout --locked --moment 0 --at 267
```

For [The Awakening](../SPECTACLES.md#the-awakening) in amber light, start fourteen seconds before the flock turns to look at the shore. Use the second command to watch from the rock. Add `--span` to follow the birds across the desk, or `--natural` for the same evening without the transformation.

```sh
./fjord --moment 386529.55
./fjord --cue lookout --locked --moment 0 --at 386529.55
```

### Follow the light in the eyes

[Watch all four views](../studies/fjord/trial/screening/README.md#follow-the-light) or start directly in the player. Use **4** for the low brow and both eyes. Use **5** to see the crows that carry the first reflection. When the eyelids close, the lens draws back to include both eyes. Start again with the other key for the same evening at the same speed.

```sh
./fjord --cue gaze
./fjord --cue catchlight --span
./fjord --cue catchlight --at 12 --paused
./fjord --moment 386529.55 --locked
```

The last command holds a wide view at the inlet. All four commands use the same weather and flock. The camera moves in and out over 24 seconds and leaves the view wide until the next Awakening. The choice of lens persists when the weather changes and in a saved moment. Use **0** to let the world choose its usual cameras. Fixed, gentle and ordinary flight settings take precedence over both close views.

As the face fills the screen, the player draws up to 38,170 articulated birds into one shared colour and depth buffer. Each bird changes its drawing method once on the way in and once on the way out. The distant flight path still controls the position, wingbeat and shadow. The extra depth and colour samples can raise the cost of the shot, especially on a large canvas.

### The Answer

Press **6** for a sunset on the world clock. A crow touches down at 00:10.17. Look for the brief turn towards you at 00:18.40. When the flock gathers at 02:13.15, look for the same line from the brow to the bill. At 02:14.50 both eyes blink. The evening continues past the turn.

```sh
./fjord --cue answer --fullscreen
./fjord --cue answer --span
./fjord --cue answer --at 18.4 --paused
./fjord --cue answer --at 133.15 --paused
./fjord --cue lookout --moment 0 --at 1810528 --locked
```

The last command puts a stationary camera beside the rock. Locking the moving view with **C** gives the wider inlet without the perch. **N** leaves the landing in the moving view and keeps the birds in ordinary flight. **M** holds a quiet, slower view over open water. For a browser, see [the flight controls](../studies/fjord/FLIGHT.md#watch).

### Share a flight

Save a [Studio scene](../studio/README.md#share-an-opening) or use `scene` with a [weather choice](#persistent-weather-and-clock) and an explicit light or cue. It writes JSON to standard output. Reopen the same launch in a window or follow the birds to a still. Use a new file for the first command.

```sh
./fjord scene --weather clearing --moment 383600 --seed 9801 --natural --flock 2048 > Turn.json
./fjord scene --replay Turn.json
./fjord watch --replay Turn.json --paused
./fjord still --replay Turn.json --from-launch --at 19.5 --locked --output Shore.png
```

The second command checks the file and prints the settings without opening a window or using Vulkan. Version 2 [scenes](src/opening.rs) carry the Fjord identifier, pack digest, flight digest, seed, opening world seconds, weather choice, steering count, cue and comfort choices. The flight digest covers the choreography, shaders, steering and weather presets. A [framed scene](#frame-a-fixed-view) includes the three percentages and adds the framing code to the flight digest. The file cannot choose a path, display, sound device or program. The reader accepts regular files up to 8 KiB and rejects unrecognized fields and incompatible content. A person supplying a custom time can choose a value that corresponds to a real date.

The native player can direct any supported cue and steering count. Studio opens the choices available in its controls. A version 1 [study bookmark](#keep-a-moment) still describes a single submitted picture with its own framing.

The optional `speed` field stores the [flight speed limit](#slow-the-flight) as a whole percentage. A shared flight can slow down a local choice. It cannot speed it up. At 100% the field is absent.

The optional `exclude` array lists the [spectacles to skip](#an-ordinary-evening). Add local exclusions to a replay with `--exclude`. The player honours both lists. Use a Studio scene to save this choice. Study bookmarks cannot record it.

### Find a spectacle

Look up the turns in the first twenty world minutes of [an ordinary evening](#an-ordinary-evening). Use the same opening to watch or take a picture. Choose a new file for each scene.

```sh
./fjord scene --moment 165900 --weather changing --seed 9801 --flock 2048 > Evening.json
./fjord scene --replay Evening.json --spectacle-times
./fjord scene --replay Evening.json --spectacle-times --locked --exclude still
./fjord scene --replay Evening.json --mark 0:56:29 > Passage.json
./fjord watch --replay Passage.json --at-mark
```

The [guide](script/moments.js) returns JSON with `fps` set to 30 and a `moments` array of names and [time marks](#share-a-time-in-the-flight) in order. The first entry here is `{"name":"passage","mark":"0:56:29"}`. The player checks the scheduled turn at the closest frame. Weather, zoom and the shape of the screen can change what you see there.

Use `scene --spectacle-times` with a chosen light and weather or a checked Studio scene, without a directed cue. A mark in the file leaves the start of the guide alone. The fixed view stays over the inlet during The Last Bird. A calendar sky omits The Eclipse. The guide honours exclusions and returns an empty list for Gentle or `--natural`. The query reads the pack without starting a flock, opening a window or touching a weather checkpoint.

### Share a time in the flight

To send the turn with the opening, add a [time mark](src/mark.rs). Use new output files.

```sh
./fjord scene --replay Turn.json --mark 0:19:15 > At-the-turn.json
./fjord watch --replay At-the-turn.json --at-mark
./fjord still --replay At-the-turn.json --at-mark --output Wing.png
```

The optional `mark` string gives a time since launch, up to 20:00. Use `m:ss`, `m:ss.sss` with one to three decimal places, or `m:ss:ff` with frames 00–29. For a fraction of a frame, add two digits as in `0:12:00.50`. The `.50` is half of a 30 fps frame, or 1/60 second. Slow motion at 60 fps can place a picture halfway between two hundredths of a frame. Append a final `5` for that instant, as in `0:19:15.185`. All frame forms keep frame stepping in Studio even at a whole second. Check `mark_subframes` in `--studio-info`. A value of 200 supports all these marks and 100 supports two digits after the frame number. Use whole frames or decimal seconds for earlier players. Scene validation checks both the opening and the marked time. Repeating `scene --replay` preserves the mark. Add `--mark` to replace it.

With `--at-mark`, `watch` opens paused and `still` or `record` begins at the marked picture. The flock [steers from launch](#continue-from-a-picture), which can take several minutes. Plain `--replay` starts at the opening as usual. To visit a different time, use `--at` and `--from-launch` instead of `--at-mark`. Time marks are for Studio scenes. Idle playback, study bookmarks and `--sample-at` have their own timing.

### Keep the picture on screen

Launchers can add `--ready` to a standalone flight or idle preview. The player writes `ready` once on standard error after submitting the first picture on any lit panel. A [paused approach](#continue-from-a-picture) with `--from-launch` can first write up to 101 lines of `lead=N total=M` in steering ticks. The last progress line precedes drawing the picture. Wait for the separate `ready` line. The launcher can then hide its controls. This says nothing about physical scanout. For recurring frame reports use `--stats` instead. The desktop protocol has its own greeting and does not accept `--ready` or `--ignore-pointer-motion`.

Start an interactive flight with `--snapshot`. Press **F12** to end the flight and send one clean SDR PNG to standard output. Press **Esc** to finish without sending an image. The normal [weather checkpoint](#persistent-weather-and-clock) still applies. The shortcut is off unless requested and unavailable in idle or desktop sessions.

In Bash, use a new filename and keep only a nonempty result. The shell opens the file before the player starts.

```bash
(
  set -C
  ./fjord watch --weather changing --moment 165900 --flock 2048 --snapshot > Fjord.png
)
```

The picture comes from the player's own last submitted render target. It can be a frame ahead of the compositor. Pause with **Space** first for a precise choice. Capture keeps the camera, adaptive detail, flock and [highlight limit](#limit-highlights) in that picture, even late in a visit. No second flight is simulated. Driver colour management and the desktop stay out of the PNG.

While paused, press **Page Up** or **Page Down** to zoom in or out. Each step changes the magnification by 25 percentage points, up to twice the current view. Hold **Shift** and press an arrow to move across the picture. Use `,` and `.` to [step through the wingbeat](#continue-from-a-picture) at the same magnification. **Home** clears the crop at the current instant. **Space** resumes with the original framing. These controls need `--snapshot` and are off with `--bookmarks`. A study bookmark has no field for the temporary crop.

In a [panorama](#compose), F12 saves the focused panel at its native pixel size. In Mirror it saves the latest shared film at its own resolution without the fitting bars. A black output cannot take a picture. If the picture exceeds the device’s readback limit the player reports an error.

### Return the time with a picture

A launcher that knows the opening can request `--ready --snapshot --snapshot-mark`. Choose weather and light or a directed cue with weather. Start in motion from zero or use `--paused --from-launch` with a [time mark](#share-a-time-in-the-flight) expressed in seconds. A Studio scene with `--at-mark` also works. The option excludes saved weather, private sky positions, study bookmarks, idle playback and desktop visits.

For example, in the [portable Studio folder](../studio/README.md#make-a-local-review-copy) open After rain. Tap `.` once, wait for the wings to move and press **F12**. Use a new output file.

```sh
./player/fjord watch --replay moments/after-rain.json --at-mark \
    --ready --snapshot --snapshot-mark > Step.png
```

After writing the PNG the player can write one line on standard error. The mark and camera belong to the submitted texture, even when the next key arrived before the next redraw. The five fields below are the whole report. A fixed frame replaces `null` with `[zoom,left,top]` in percent.

```text
snapshot={"mark":"0:09:02","fixed":false,"framing":null,"dim":false,"speed":100}
```

After an interruption the camera, light and replayable flock catch up together across redraws. The player recovers up to one world second, taking at most eight steering steps per redraw. A longer wait acts like a pause for the remaining time. This leaves the visit timer, persistent weather and idle flight on their usual clocks.

With this option, press **Space** in motion to draw the next whole 30 fps frame on the flight clock. The pause restores the requested picture detail, even if adaptive playback had reduced it during the flight. Give the frame time to appear before pressing **F12**. Tap `,` to return as far as the most recent start or one world second, whichever comes first. Press **Space** again to fly on. The launcher can check for `pause_after_playback` in `--studio-info`.

A valid PNG can arrive on its own. A picture submitted in motion has no time report. Seeking, redirecting the flight, changing Gentle or Natural or skipping steering ticks ends time reporting for that visit. A temporary crop needs a fixed camera with no existing frame. **Home** clears it. The time must still fit a scene mark through 20:00. A step from `0:00.001` reaches `0:00:01.03`. Three steps reach `0:00.101`. You can save either picture with its time. The PNG contains no time or settings.

To keep the flock after F12, pass the opening choices directly to `watch` with `--snapshot --snapshot-mark --ready --hold-shot` and a steering flock. For a late start, add `--paused --from-launch --at` and the time in world seconds. Use a private pipe for standard input and an open picture file for standard output. Read standard error throughout. The player closes its windows, stops audio and finishes the PNG before it offers the flock. Only `shot-ready` means a [camera request](#keep-a-shot-for-another-camera) can be sent. Expect capture progress and diagnostics on standard error during exports.

If an extra step moved the birds away from the picture, the player returns the mark and exits. Start a fresh capture at the reported time. If there is no mark, keep the PNG alone. `--hold-shot` excludes `--replay`. A launcher opening a scene should first check the file with `scene --replay` and then supply the validated choices, as Studio does.

### Keep a moment

Watch with `--bookmarks DIRECTORY`. If a wing catches the light, press **H**. The flight keeps going. To see the approach immediately, press **←**. The arrows move by thirty seconds of playback at the current speed, which is at most 14.4 world seconds in Gentle mode. **0** rejoins the current world clock.

For a repeatable example, start with an empty `moments` folder or let the player create it. Press **H** while the Witness is paused, then **Esc**. The second command starts thirty world seconds earlier. The last two commands open the saved instant and render a still.

```sh
./fjord --bookmarks moments --moment 387108 --at 40.25 --paused
./fjord --replay moments/Fjord-387148.25-1.json --at -30
./fjord --replay moments/Fjord-387148.25-1.json --paused --span
./fjord still --replay moments/Fjord-387148.25-1.json --output wing.png
```

The player writes a bookmark only when you press **H**. If a file already has the same name, the new one gets a different suffix. Keep the matching scene pack and player. The [bookmark](src/bookmark.rs) records a world time, cue and seed, camera and comfort settings, canvas dimensions, rendering detail and digests of the pack, choreography and shaders. An undirected flight omits the session start time. A world time can still correspond to a real date. When a view uses the selected panel to frame the Witness or a flock formation, the file includes that rectangle on the canvas. That can reveal the size and position of one panel. The file omits desktop pixels, paths and monitor identifiers. Idle previews always dismiss on a key and cannot save bookmarks.

The saved time belongs to the last picture submitted to the focused window. The compositor may still be presenting an earlier one. For a precise choice, pause and wait for the picture to settle before pressing **H**. Live replay fits the current displays. `still` and `record` default to the saved canvas as one continuous view. They keep a saved portrait rectangle on that canvas. A different canvas size resets the framing. Use `--size` for another framing or [select a panel](#capture-one-panel-at-its-own-resolution). On a different GPU the pixels may vary.

`--at` shifts the saved time in world seconds. Playback runs forward from the chosen instant. The file supplies `--cue`, `--moment`, `--seed` and `--detail`. You can still add `--locked`, `--gentle`, `--dim` or `--natural` when reopening a flight. See the [private Wayland replay check](../studies/fjord/trial/README.md#replay-a-bookmark).

### Background detail

`--detail full` is the default. Medium increases the cloud sampling stride by one pixel and scales the reflection dimensions to 75%. Low increases the stride by two, halves the reflection dimensions, scales the distant buffer to 80% per axis and uses one foreground sample instead of four. The population, near geometry and output dimensions stay the same.

The bank of cloud below the peaks has a separate resolution. At Low, neither dimension can exceed its value at Full detail. At 3840 × 2160 this keeps 1280 × 720 cloud samples as the terrain drops to 3072 × 1728. All panels use the same cloud. On descent, the mountain can disappear before the cloud. Once the ridge contributes neither colour nor depth, the player stops drawing its terrain and keeps the cloud over the inlet. When the ridge altitude blend is at most 0.0001 and mountain opacity is at most 5%, the [faint tail](../studies/fjord/native/evidence/performance/2026-12-27-mountain-exit/README.md) clears. At both ends of the flight, [ease the cloud](../studies/fjord/native/evidence/performance/2026-12-29-veil/README.md) between 11% and 5% opacity so it reaches zero before the cutoff. The cloud ends at the nearest surface along each line of sight. The far shore and water use depth from the Blender scene. The two nearer layers use the same rock and tree outlines as the foreground. Compare [both cameras at Low](../studies/fjord/trial/2026-12-28-shelf/README.md) and [the original waves](../studies/fjord/trial/2026-12-28-ridge/README.md#the-high-cloud).

With `--adaptive`, two consecutive seconds of frame budgets above 93% load lower detail by one step. Eight below 57% raise it again. Live playback compares CPU preparation with GPU scene time when timestamps are available and uses the longer time. Recently active windows share the budget. The benchmark measures serial work through GPU completion and keeps its requested rate. The detail column records each frame’s setting.

If low detail still exceeds that threshold, live playback doubles the shortest frame interval, down to 30 fps. A slower requested rate or panel keeps its own limit. To step back up, the work must fit within 76% of the *faster* budget for eight consecutive seconds. The player restores cadence before detail. A change to the fastest available rate resets the interval limit. The world clock keeps running throughout. These thresholds are experimental. They do not set a power policy.

Use `--stats` to see `target_ms` per panel. The [load and recovery check](../studies/fjord/trial/README.md#load-and-recovery) changes the cost of a frame during a single flight.

### Follow power

Run `./fjord watch --adaptive --follow-power --fps 60 --flock 2048`. This is the quality setting Studio calls **Automatic**. A discharging system battery limits the visit to 30 fps. When discharge stops, the requested cap returns. The display refresh rate and [adaptive limits](#background-detail) still apply. The birds, weather, camera and visit timer continue across the change.

The player reads the type, scope and status of Linux power supplies while preparing graphics. It starts conservatively at 30 fps until the first reading. A missing status or a peripheral battery does not count as discharge. The player asks for another reading about every five seconds of active playback. Checks add no wake timer. A visit capped at 30 fps or less needs no readings.

Omit `--follow-power` for a fixed ceiling. This option also works with a standalone `watch --idle`. In a [desktop visit](#desktop-idle-session-v1) the host chooses the profile.

## Compose

With `--fullscreen`, the compositor chooses the display for one window. If the desktop has one output or all available outputs share a size and scale, the player uses that geometry for its first picture, including rotation and fractional scale. If the outputs disagree or the geometry is unavailable, the requested window size is the starting point until the compositor configures the surface.

`--mirror` shows one complete composition on each output. Try `./fjord watch --mirror --size 1920x1080 --moment 383600 --flock 2048 --natural`. Every screen shows the full 16∶9 picture with black bars where needed. Omit `--size` to use the screen with the most pixels, preferring the wider one in a tie. The player updates that choice when the screens change. Screens ready together share a single render. Different refresh rates can present the flight at different instants.

While paused, the player holds each panorama view or the single mirrored picture. It copies those pixels to returning screens when the composition still fits. These copies have zero paths in `--timings`. Changing the panorama layout, automatic film size or camera draws a new picture.

Use `--show-on` with `--span` or `--mirror` to leave some outputs dark. For example, `./fjord watch --span --show-on DP-1,DP-2` composes the panorama on the two named outputs. Run `./fjord --list-screens` on its own to see local Wayland connector names and pixel dimensions in JSON. This query accounts for rotation and fractional scale. It opens no playback window and needs no pack or Vulkan device. The names are local launch arguments and never enter a shared scene. Without a list every output participates.

Unselected outputs get a black fullscreen picture. They stay out of the panorama, rendering loop and sound mix. Connecting another display leaves it dark unless its name is on the list. If none of the selected displays is present at launch, playback cannot start. If the last one leaves during a visit, drawing and sound stop until a selected display returns. **Esc** still works on a dark display. The desktop controls display sleep and locking. Black windows offer no protection against exposure of the desktop during layout changes.

`--span` opens a fullscreen view per advertised output. Before the first frame it reads the active modes, orientations and logical output sizes. It estimates the initial scales in 120ths from the longer axis. If the compositor omits the logical size, the integer output scale is the fallback. Surface scale changes take precedence as soon as they arrive. Logical positions and surface scales estimate a common view. Each window renders its own buffer pixels. Each has a deadline based on its reported refresh rate and the playback cap. Views ready at the same instant share one set of distant birds, shadows and reflections. The view with the shortest frame budget goes to the compositor first. When a display leaves, the remaining windows keep their frame counters and flight clock. Each requests fullscreen on its own output again, and the player fits the panorama to the surviving views. All screens share one world.

For a manual layout, give the full virtual canvas and one crop per monitor in left-to-right order, then top-to-bottom for equal horizontal positions. Coordinates start at the upper left. Uncovered areas stay black in a capture. A changed monitor count falls back to automatic layout.

```sh
./fjord still --cue great --at 9.6 --size 7680x2160 \
  --panels 3840x2160+0+0,3840x2160+3840+0 --output pair.png
./fjord still --cue gathering --at 40 --size 5336x2560 \
  --panels 3840x2160+0+200,1440x2560+3896+0 --output mixed.png
```

At native scale, shaders sample neighbouring pixels in groups of two by two. A crop starting an odd number of columns from the left or rows from the bottom can change which pixels share a group. The player draws an extra column or row on those edges, then removes it before display. A panel at the texture limit skips the extra pixel on that axis. Panels with different pixel densities keep their own sampling grids.

### Measure a flat panorama

To keep a bird the same size across screens with different pixel densities, measure from the lit edges of the picture. Give each screen’s Wayland name, left edge, top edge, width and height in whole millimetres. Use the same origin for all screens. Right and down are positive. Measure in the orientation you watch.

```sh
./fjord --list-screens
./fjord watch --span --moment 383600 --weather clearing --flock 2048 --natural \
  --screen-mm DP-1,-500,40,480,270 --screen-mm DP-2,0,0,200,320
```

In this example the landscape picture starts 40 mm below the top of the portrait picture. A bird travelling right disappears behind 20 mm of frame and gap before it reaches the other screen. At 1920 × 1080 and 900 × 1440 the common film is 3150 × 1440. Its two crops are `2160x1215+0+180` and `900x1440+2250+0`. The player draws each at its own screen resolution. Add `--stats` to check the fit and the film dimensions when the layout changes.

Measure two to eight non-overlapping screens. Edges may touch. Offsets run from −65536 to 65536 and lengths from 1 to 65536. The densest panel sets the grid, up to 65536 film pixels on either axis. If a lit screen has no matching name, or its aspect differs by more than 2%, the whole panorama follows the desktop layout. Measurements take effect again when at least two lit screens match and every lit screen fits. Use `--show-on` to exclude other screens. Check your numbers after moving or replacing a display.

This option is for standalone `watch --span` with flat screens in one plane. It leaves the desktop layout alone. It cannot correct for tilt, curved screens or different presentation times. A standalone `--idle` preview can use the same measurements. Omit `--size`, `--panels` and `--bookmarks`. For an offline capture, specify the corresponding canvas and pixel crops explicitly.

### Frame the Witness across displays

With `--span`, spontaneous close views, **Z** and **Q** put the portrait on the panel with most room for the 2.4∶1 camera. The player compares the width available at each panel’s height in common canvas units. For a tie, it prefers the panel nearest the centre of the desk, then the one farther left, then the upper one. All outputs use this choice even if only one is ready to draw. The shore and the rest of the flock continue across the desk.

For `still`, `record` and `track`, choose the rectangle explicitly with `--portrait-area`. It can frame a scheduled visit at any point in a recording, even long after a directed shot ends. Use the same rectangle for every crop. Keep `--panels` for the part of the picture to draw or count.

The Great Crow turns with its eye and bill in the sky above the ridge. In The Awakening the flock adjusts its distance and height to keep both eyes, the brow and the bill together. On an uneven pair, if the wider panel starts below the flight, the flock can take the high line on the tall side. On a stack with a gap the flock takes the upper sky. The Witness banks on the selected panel in The Stillness. The camera can stay fixed through all three passages. Birds still cross from panel to panel as they enter and leave. A bookmark keeps the panel for the whole affected flight, including the approach and departure.

For example, these two commands frame the head on the wider panel and record the whole composition and the narrow panel separately.

```sh
./fjord still --cue profile --at 5.65 --size 3840x1350 \
  --portrait-area 2400x1350+0+0 --output full.png
./fjord still --cue profile --at 5.65 --size 3840x1350 \
  --portrait-area 2400x1350+0+0 --panels 1440x900+2400+0 \
  --panel-size 1440x900 --output landscape.png
```

Without a selected or bookmarked area the camera composes for the aspect ratio of the whole canvas. A portrait area from a large live wall can exceed the capture limits. For a smaller reproduction, scale the canvas and the rectangle together.

### Capture one panel at its own resolution

For a single PNG or RGBA stream, add `--panel-size` to `still` or `record` with one rectangle in `--panels`. The full canvas still directs the camera, clouds and flock. Only that rectangle is drawn to the output image. Specify the panel’s pixel size after rotation. Keep its proportions consistent with the crop. For a movie, give FFmpeg the panel size as its input resolution.

Consider a 5K centre screen at scale 2 between two portrait panels at scale 1.25. Each 1440 × 2560 side screen covers 2304 × 4096 pixels in a 9728 × 4096 canvas. At the same moment, the following commands draw the right panel at 1440 × 2560 and the centre at 5120 × 2880.

```sh
./fjord still --moment 387108 --at 40.25 --size 9728x4096 \
  --panels 2304x4096+7424+0 --panel-size 1440x2560 --output right.png
./fjord still --moment 387108 --at 40.25 --size 9728x4096 \
  --panels 5120x2880+2304+608 --panel-size 5120x2880 --output centre.png
```

Without `--panel-size`, a capture keeps the original canvas dimensions, including the black gaps outside the selected rectangles.

## Capture and measure

The capture path outputs SDR. Recording advances one frame per time step and may take longer than the resulting film. Add `--locked` for a fixed view.

To record twelve seconds of [the saved flight](#share-a-flight) starting at its fifteenth second, use a new local MP4 filename. The [encoder](src/movie.rs) requires FFmpeg with libx264 on PATH. Both output dimensions must be even. The player writes H.264 with BT.709 colour and 4:2:0 sampling. The default film has only a video track. `--stats` reports steering steps during the approach and the number of frames sent to FFmpeg. Wait for a successful exit before using the file. A command-line interruption can leave an unfinished MP4. [Studio](../studio/README.md#save-a-still-or-a-clip) handles temporary files and replacement.

```sh
./fjord record --replay Turn.json --from-launch --at 15 --fps 30 --frames 360 \
  --stats --mp4 Turn.mp4
```

Without `--mp4`, `record` writes top-first RGBA frames to standard output. For a clean 38.4-second comparison with the Blender shot, use the same seed and time range.

```sh
./fjord record --size 3840x2160 --cue encounter --fps 60 --frames 2304 |
  ffmpeg -f rawvideo -pixel_format rgba -video_size 3840x2160 -framerate 60 -i pipe:0 \
    -vf 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p' \
    -c:v libx264 -crf 15 -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 encounter.mp4
./fjord bench --size 3840x2160 --cue gathering --at 36 --warmup 120 \
  --frames 480 --uncapped > bank.csv
./fjord track --size 3840x2160 --cue gathering --at 36 --frames 480 > paths.jsonl
./fjord track --size 3424x2560 --cue great --moment 691 --at 8.6 --fps 12 --frames 25 \
  --panels 1920x1080+0+1480,1440x2560+1984+0 --portrait-area 1920x1080+0+1480 > joined.jsonl
./fjord --cue encounter --stats --timings windows.csv
./fjord --span --timings queue.csv --feedback presented.csv
```

- `bench` times serial submissions with completion readback. It repeats the opening after warmup. The first interval is measured from trial start. GPU timestamps span the first to last scene pass where supported. Planning and submission times cover CPU work before waiting for completion. The uncapped trial still samples world time at the specified fps.
- `--timings` records per-window calls to present, in session-relative milliseconds. The separate `world_s` field keeps the exact world time used to draw that picture. To render it again, keep the same cue and moment and use their elapsed world seconds (`world_s` minus `--moment`) for `--at`. `--feedback` requests presentation times from a Wayland compositor supporting `wp_presentation`. Use a separate new file for each stream. Match the panel, frame and submission fields. The compositor may discard frames or return the reports out of order. A frame still pending at exit can have no answer. Presentation times use nanoseconds relative to the first answer. The protocol also reports refresh in nanoseconds and [presentation flags](https://wayland.app/protocols/presentation-time#wp_presentation_feedback:enum:kind). A zero refresh means no prediction. A virtual compositor cannot establish physical scanout.
- `--diagnostics` records one row per submission with callback gap, redraw wait, surface acquisition, GPU polling, scene construction, plan construction, render encoding, blit encoding, queue submission, present-call time and deferred GPU timestamp. The callback gap runs between the starts of draws that produced submissions. The first is zero. It also records paths, draws, views and the detail tier. Use a new file, for example `./fjord watch --diagnostics phases.csv --timings frames.csv --feedback display.csv --stop-after 15`. Match rows by `submission`, since GPU results can arrive out of order. A missing timestamp is `nan`. A copy of a held picture has zero new views, paths and draws. Tracing works with or without `--adaptive`. The measurements stop at the client’s present call and cannot establish compositor scanout by themselves.
- Within `scene_ms`, `steering_ms` measures elapsed time preparing the steering bank, including wind, fixed steps, roll, interpolation and instance data. It ends before planning and GPU upload. `steering_steps` counts the fixed steps actually run for this submission, including the initial look-ahead. It excludes skipped ticks and can be zero when redrawing the same pose. A held copy or a flight without a steering flock reports zero for both fields.
- `track` evaluates the same course functions in a compute pass. A sample contains the instance index, world XYZ, normalized screen XY and an identity check. Pair the index with its band seed. Counts describe flock centres inside the panels before opacity, terrain, overlap and occlusion. The near articulated cast and reflected copies are excluded.
- In The Awakening, the band with `kind` 8 includes `gaze.world`, the camera rectangle, and counts in `gaze.total` and `gaze.views`. Each counts the two eyes separately, the brows together and the whole bill. The views follow the order of `--panels`. `gaze.articulated` counts paths drawn with the close mesh before clipping or occlusion. Those paths are part of the same flock total. A centre in a gap contributes only to the total. The [dusk check](../studies/fjord/trial/README.md#keep-the-flock-on-one-screen) follows those birds through the turn and blink.
- The foreground uses four samples by default. Low detail and `--single-sample` each select one. The shared flock buffer is capped by device limits and 26.6 million pixels. Its dimensions are recorded separately from the output.

### Follow a wing through an exposure

A still or recording normally draws one instant per frame. `--exposures` asks for 2 to 256 instants and `--shutter` sets the angle in degrees, greater than zero and at most 360. The default angle for multiple samples is 168 degrees. The [shutter](src/shutter.rs) draws the entire flight at the midpoint of each equal slice of the exposure, centred on the requested time. It averages [linear light](src/shutter.wgsl) on the GPU and reads back one sRGB picture. It costs two extra RGBA32F textures per output, or 32 bytes per rendered pixel. Check available graphics memory before a large recording.

The duration in seconds is `angle / (360 × fps)`. At 60 frames per second a 90° shutter covers 1/240 second. Gentle mode advances the world at 48% speed within that interval. The first sample can precede the selected time. The foreground antialiasing setting is independent. The live view and benchmark draw one instant per frame.

Watch the push from the stone at one sixth speed. The player samples 360 pictures per world second. FFmpeg presents them at 60 per second. The result runs for fifteen seconds. For the fixed camera add `--locked` and use 32 exposures. For the close view add `--locked`, choose `--cue profile` and use 64 exposures.

```sh
./fjord record --size 3840x1600 --cue lookout --moment 45694 --at 33.75 \
  --fps 360 --frames 900 --exposures 24 --shutter 126 |
  ffmpeg -f rawvideo -pixel_format rgba -video_size 3840x1600 -framerate 60 -i pipe:0 \
    -vf 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p' \
    -c:v libx264 -crf 15 -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 stroke.mp4
```

The [shutter check](../studies/fjord/trial/test_shutter.py) records the constituent instants at a higher sampling rate and computes the expected light independently in NumPy. It covers the first downstroke, gentle motion, gaps between panels and a resampled crop. Run it from the trial directory with absolute paths.

```sh
FJORD_NATIVE="$PLAYER" FJORD_PACK="$PACK" python3 -m unittest test_shutter
```

## Check a build

The [engine trial](../studies/fjord/trial/README.md) compares the three Vulkan renderers under the same conditions. Build a [screening](../studies/fjord/trial/screening/README.md) to compare films and stills with Blender and inspect display joins.

The [hosted checks](../.github/workflows/native.yml) run on each pull request. The [headless bundle check](check_contract.py) uses the compiled player, generated flight tracks and placeholders for the graphics. It stages a temporary pair, collects notices from the locked crates, replays the Studio gallery, verifies the bundle checksums and compares the player's long options and JSON fields with this guide. It produces no playable pack or release record.

From this directory, with the same `SCENE` and `CARGO_TARGET_DIR`, run the following checks. The optional graphics comparison uses the [flight study environment](../worlds/fjord/source/river/requirements.txt), Node and EGL. The Wayland check starts a private headless Sway compositor with two virtual outputs and sends synthetic input only there. It requires Sway, swaymsg, wtype and a working GLES renderer with Wayland Vulkan presentation.

```sh
cargo fmt --check
cargo clippy --release --locked --all-targets -- -D warnings
cargo test --release --locked
python3 -m unittest test_compile test_assets test_stage test_void_build test_contract
player="$CARGO_TARGET_DIR/release/fjord"
pack="$CARGO_TARGET_DIR/release/Fjord.pack"
python3 -BS check_contract.py "$player" "$SCENE/drafts/river/tracks.bin"
python3 tests/paths.py "$player" "$pack" "$CARGO_TARGET_DIR/paths"
python3 tests/reference.py "$player" "$pack" "$SCENE" "$CARGO_TARGET_DIR/images"
python3 ../worlds/fjord/source/river/water_check.py "$player" "$pack"
python3 ../worlds/fjord/source/river/stratus_check.py "$player" "$pack"
python3 tests/steering.py "$player" "$pack" "$CARGO_TARGET_DIR/steering"
python3 tests/wayland.py "$player" "$pack" "$CARGO_TARGET_DIR/wayland"
python3 tests/audio.py "$player" "$pack"
```

The [cloud check](../worlds/fjord/source/river/stratus_check.py) needs NumPy and OpenCV. It measures horizontal ripples, grain and motion in four views of the Divide, checks the tree line on the way down and tests the cloud fade at four crossings. The [Divide check](../worlds/fjord/source/river/divide_check.py) runs the same measurements on the reference renderer. The native check also follows the shadow of a low cloud across the waterfall in Spring thaw, first from shore and then in flight. The [reference weather check](../worlds/fjord/source/river/weather_check.py) moves the cloud deck over the same rocks.

The [water check](../worlds/fjord/source/river/water_check.py) needs NumPy and the native player. It uses raw pictures at 120 samples per second to check for shimmer in both camera modes. The [flight study](../studies/fjord/FLIGHT.md#check-the-shot) runs the same check on the reference renderer.

Run `python3 tests/timer.py "$player" "$pack"` for the [timed visit check](tests/timer.py). It tests a paused window, a quarter-speed panorama, virtual display sleep and early dismissal.

For a [simulated power change](tests/power.py), run `python3 tests/power.py "$player" "$pack"` with Bubblewrap and user namespaces available. Only the test player sees the temporary power supplies. The test checks the frame targets on both virtual outputs, a peripheral battery, manual limits and dismissal during a blocked status read. It measures neither energy consumption nor battery life.

With grim installed, use `python3 tests/screens.py "$player" "$pack"` for the [screen checks](tests/screens.py). They compare pixels from private outputs before and after a seek, rotation and reconnection, then check mirror bars, the highlight limit and the clock while both screens play. They also remove the only selected view, bring it back and check that unselected screens stay black without repeated submissions. The measured panorama check compares a 20 mm gap with explicit pixel crops and tests the return to desktop geometry when one panel rotates.

At a 60 fps cap the player requests both views of a [59.94 and 119.88 Hz pair](../studies/fjord/trial/2026-12-28-sustained/README.md) every 16.683 ms. Each screen waits for its own callback. The screen checks change the mode, remove the slower screen and restore it, repeat with one screen dark, and check mirrors and a 120 fps cap. Compare the requested periods with the [actual presentation times](../studies/fjord/trial/README.md#how-much-the-flock-moves-between-pictures).

With grim and FFmpeg installed, run `python3 tests/snapshots.py "$player" "$pack"` for the [F12 check](tests/snapshots.py). It compares PNG pixels with the private surfaces after a seek, checks a paused crop against a preset frame and restores both panels of a moving panorama. It checks the PNG chunks and verifies that Escape sends no image. It matches a time report to the submitted picture during a fast step and checks a new fixed frame with dimming and slower flight. After a second pause it compares the picture with an independent recording. An ordinary visit returns just the PNG in motion. A pause and thirty steps back must match both mirrors and a new export. Two further exports check that the player closes both windows and keeps the paused flock through a request to move on twelve frames.

The [audio check](tests/audio.py) substitutes a temporary PCM sink for `pw-cat`. It verifies a single stereo listener, weather response, a water-only mix, mute, volume keys, pause, display sleep, resumption, a missing helper and idle silence without using speakers.

The optional [flight viewer check](tests/flight.cjs) uses Node, `playwright-core` and a local Chromium with H.264 support. Run `node tests/flight.cjs "$(command -v chromium)"` here with the package on Node’s search path. It checks the decoded frames after camera changes, single steps, page reloads and all three panoramic cuts with network access disabled in the test page.

Add `--desktop-v1-only` to the Wayland command for just the private pipe tests. They cover stale and incompatible requests, cancellation during startup, both profiles across two virtual outputs, a stop while blanked, EOF, unexpected input and key dismissal. These tests exercise the renderer without a CrowbarOS session.

The reference test checks nineteen matched views against the EGL implementation of the flight study and compares each to an uneven two-panel split. Two visits use the ordinary clock and frame the portrait on the second panel. The separate Cycles reference has its own steering simulation. This comparison runs with the steering bank off.

The [steering check](tests/steering.py) needs OpenCV and NumPy. It follows individual birds out and back across a virtual panel join. It compares sampled paths at 1 and 30 fps through 28 seconds, checks the first three seconds against 60 fps and compares rendered pixels at the opening seam. At their peaks, The Great Crow, The Eclipse, The Passage, Leviathan and The Awakening must match the original study pixel for pixel. It also checks the empty inlet during The Last Bird and the frozen poses in The Stillness. Physical display timing, HDR and desktop policy require separate checks. See the [measurement plan](../PERFORMANCE.md).

## The calendar sky

Watch the sky over the fictional inlet at 62° N, 6° W. The view looks west-southwest at a bearing of 245°. The first command starts at the current UTC time. The next two open on 4 March 2026 at 05:35 UTC and 8 June 2026 at 10:05 UTC. Look for the bright Moon above the falls and then a pale half Moon in the morning sky.

```sh
./fjord watch --sky fjord --flock 2048 --weather clearing
./fjord watch --sky fjord --moment 5376900 --weather fair --flock 2048 --natural
./fjord still --sky fjord --moment 13687500 --weather fair --locked --output Morning.png
```

Use seconds since 1 January 2026 00:00 UTC for `--moment`. Choose an opening in 2000–2099. The sky advances with the flight, including pause, seek and Gentle speed. **0** returns to the current time. A directed cue such as **E** uses its own light. In calendar flight the scheduled flock Eclipse gives way to ordinary birds. The Moon can still cross the Sun on its actual course, even with `--natural`.

For another place, use **Date and place** in [Studio](../studio/README.md#choose-a-sky) or `--sky local` with one JSON array on standard input. Supply latitude between −90 and 90 and longitude between −180 and 180 in decimal degrees, north and east positive. Close the pipe after the pair. The player accepts at most 128 bytes. Keep personal coordinates out of shell history. The position sets the sky and, with **Follow date**, the hemisphere for the [seasons](#seasons-on-the-inlet). Weather and geography stay in The Fjord.

Both sky modes work offline with ordinary playback, captures and surveys. They exclude study bookmarks and the desktop protocol. A version 2 [scene](#share-a-flight) can carry `"calendar": true` only for the fictional inlet with a chosen date and either changing weather or a steady front. Private skies can produce stills and clips. Their light can suggest a season or place.

### How the sky is calculated

The [orbit calculations](../worlds/fjord/source/river/calendar.mjs) use truncated solar and lunar series after Jean Meeus, *Astronomical Algorithms*, second edition, chapters 12, 22, 25 and 47. They approximate Earth rotation with UTC and estimate the difference from terrestrial time using recent values and the [Espenak and Meeus projections](https://eclipse.gsfc.nasa.gov/SEhelp/deltatpoly2004.html). The observer is at sea level on the WGS84 ellipsoid. The Moon’s apparent radius, bright limb and phase change with distance and direction. The sky dims as the Sun sets or passes behind the Moon. The cloud and water shaders use the same light.

This is an artistic sky. It omits atmospheric refraction and lunar libration. The stars are a procedural field turning about the celestial pole. Use the [independent comparison](../studies/fjord/trial/README.md#check-the-calendar-sky) to check angular accuracy. Earth’s future rotation is uncertain. Use an astronomical almanac for observing times.

## Seasons on the inlet

Watch snow settle on ledges in the narrow pass. Hold the same February light and switch to summer to see the difference in the water as well as on the rock.

```sh
./fjord watch --sky fjord --moment 2908850 --season calendar --weather clearing --flock 2048 --natural
./fjord watch --sky fjord --moment 2908850 --season summer --weather clearing --flock 2048 --natural
./fjord watch --season spring --weather fair --moment 9835190 --natural
```

Choose `--season winter`, `spring`, `summer` or `autumn` with any light. Omit the option for the original inlet. With `--sky fjord` or `--sky local`, `--season calendar` also lets the landscape follow the flight clock. The [seasonal weights](src/landscape.rs) blend over a mean year of 365.2425 days. Winter peaks near 1 February in the north. A negative latitude shifts the cycle by half a year. A directed cue holds the last season until you return to the calendar.

The [coast](../worlds/fjord/source/river/seasons.glsl) uses height, shelter and rock texture to break up the snowline. The reflection samples the same ledges. Winter holds some water back. The spring thaw feeds the falls, spray and optional water sound. This is an artistic cycle. It leaves the stored weather and the wind steering the birds alone.

A [shared flight](#share-a-flight) with a season adds a `season` field and includes the seasonal code and six material shaders in its flight digest. Earlier scenes keep their original materials and identifiers. Study bookmarks and the desktop v1 protocol omit this choice.

## Persistent weather and clock

Start with the same pack, seed and state directory on each visit.

```sh
./fjord watch --state "${XDG_STATE_HOME:-$HOME/.local/state}/murmuration" --seed 9801
./fjord watch --weather clearing --cue encounter --at 15.8
./fjord still --weather mist --locked --cue great --at 9.6 --output Mist.png
```

With `--state`, one [clock](src/weather.rs) advances the weather on every panel. A seed sets the initial conditions and the fronts that follow. Clouds, rain, fog, wind, lingering runoff and breaks in the weather feed the scene. By default the artist’s inlet clock sets the light and the event schedule, including which flocks appear and how large they are. A fair sky can accompany a bank chosen for a squall. Calendar time picks the ordinary starting point. Directed shots keep their chosen light. The [calendar sky](#the-calendar-sky) is optional. Weather uses no location or network service.

**Space** holds the weather. **M** slows it to 48%. Stepping through frames, seeking or changing the shot leaves the persistent front in place.

For a [replayable flight](#share-a-flight), use `--weather changing`. This follows the [original inlet clock](../worlds/fjord/source/river/weather.mjs), just as omitting both weather options does. Seeking moves the weather with the picture. The wind changes as the flock turns. Earlier rainfall feeds the falls for almost ten minutes. For a steady front choose `--weather fair`, `mist`, `rain` or `clearing`. None of these five choices reads or writes a checkpoint. To save or replay a study bookmark, omit both weather options.

A [checkpoint](src/season.rs) contains the world ID, complete pack digest, seed, six 16-bit weather values and integer clock anchors. It includes a wall-clock time. Keep the directory private. A single writer atomically replaces the file on startup and clean exit. After a crash the next visit starts from the last complete save. The reader rejects incompatible or corrupt state and leaves it in place. Move that file aside to start fresh. Each pack and seed has its own file.

The clock measures fixed 1/120 s steps, at most 250 ms and 32 physics steps per frame. Weather advances independently of the presentation cap. It moves towards new targets every 40 minutes and interpolates between minute samples. Elapsed playback time keeps its selected speed through long stalls. The weather catches up at calendar speed after a forward clock jump over two seconds or a later visit. Backward clock changes never rewind it. After more than 12 hours away, catch-up starts from the seeded climate 720 minutes before the return. This bounds the work and approximates the oldest history.

[Watch the moving camera](../studies/fjord/native/evidence/weather/clearing.mp4) or [stay on the shore](../studies/fjord/native/evidence/weather/shore.mp4). Both six-second SDR review copies show the clearing preset at 960 × 540, 30 fps. They are offline Vulkan captures of the `encounter` cue at 15.8 seconds with seed 9801, encoded with FFmpeg and libx264. The second uses `--locked`. [Compare all four presets](../studies/fjord/native/evidence/weather/fronts.webp) at 18.8 seconds with the camera fixed. The top row shows fair air and mist, the bottom row rain and clearing. These Vulkan stills were scaled from 1280 × 720 to 800 × 450 per view with ImageMagick. The [credits](#credits) below apply to all three review files. [Checksums](../studies/fjord/native/evidence/weather/SHA256SUMS) cover the distributed copies.

The [private Wayland check](tests/season.py) opens two views, advances the saved time away by a day and resumes paused. Run it from the source directory with `python3 tests/season.py "$player" "$pack"` using the prerequisites above.

### Return after rain

Try the same last light three times. Watch [the three visits](../studies/fjord/native/evidence/flight/2026-12-28-rain/README.md) in either camera or choose [Time away](../studio/README.md#return-after-rain) in Studio. Leave the weather minute at zero to see the first crossing. At 150 minutes rain covers the falls. At 240 the sky has opened, water still runs off the rocks and the birds leave from the other side. A live visit with `--state` can make the same change of shore after rain. The player chooses the route once, before the birds lift.

```sh
./fjord watch --moment 383600 --seed 9801 --flock 2048 --natural \
    --weather cycle --weather-minute 240
./fjord scene --moment 383600 --seed 9801 --flock 2048 --natural \
    --weather cycle --weather-minute 240 > Return.json
./fjord still --replay Return.json --locked --from-launch --at 3 --output Return.png
```

`cycle` starts a fresh weather history, advancing it by **0–720 whole minutes** before launch. Keep the light and flight time independent of the absence. The weather then follows the flight through speed changes, pauses and seeks. Choosing a different cue or camera keeps the current weather. Pause during The Stillness and press **N** to switch off spectacles. The rain and runoff stay at the same point in the storm. Each replay starts at the chosen minute. Other seeds have different histories and some stay dry.

Only this weather choice uses `weather_minute` in a version 2 scene and includes the [cycle](src/cycle.rs) and [weather](src/weather.rs) code in its flight digest. It cannot be combined with `--state`. The saved scene contains no checkpoint or timestamp from a previous visit.

`./fjord --forecast 9801` returns the seed and a JSON array named `minutes`. Entry zero is the first visit and entry 720 is twelve hours later. Each entry uses the six 16-bit checkpoint channels. Heading is a fraction of a turn in units of 1/65536. The other five range from zero to 65535. This query needs only the player.

Run `python3 tests/returns.py "$player" "$pack"` with the private Wayland prerequisites above. The [return check](tests/returns.py) simulates time away by moving copies of a temporary checkpoint into the past. It compares the six channels and uses separate copies aligned to the exact minute for pixel comparisons between both mirrors, F12, scene replay and a still from each camera.

## Credits

*The Fjord — Water, wind and wings*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [original synthesizer](src/audio/synth.rs) was written with OpenAI GPT-6.3-astra in Codex from the project's [sound direction](../ART_DIRECTION.md#sound), [weather](../worlds/fjord/source/river/weather.mjs) and [flight poses](../worlds/fjord/source/river/flight.mjs). No recordings or third-party samples were used. The sound is generated during playback or an optional clip export. The system supplies `pw-cat` for playback and FFmpeg for recording separately.

*The Fjord*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. [Scene and Moon credits](../studies/fjord/FLIGHT.md#credits), [landscape inputs](../worlds/fjord/inputs/files.json) and [lunar data](../worlds/fjord/inputs/lunar.json) apply. The pack includes source records. The Vulkan study adapts the existing Blender exports, procedural shaders and direction with OpenAI GPT-6.3-astra in Codex. No reference portrait is packaged. Code and documentation under [MIT](../LICENSE). Dependencies retain their own terms. Review notices before distributing a binary.
