# Murmuration Studio

Run `./murmuration-studio` from this directory on Linux with Wayland, Python 3.10+, PyGObject, GTK 4.16+ and libadwaita 1.6+. Studio looks for [the native player](../studies/fjord/native/README.md) as `fjord` on PATH and uses the matching pack beside it. Use the player and [offline pack](../studies/fjord/native/README.md#offline-fjord-packs) built from this revision. Set `PLAYER` and `PACK` to their respective paths to choose them explicitly. Optional sound requires PipeWire and `pw-cat`.

```sh
./murmuration-studio --player "$PLAYER" --pack "$PACK"
```

For packaging, keep the executable, [scene.py](scene.py) and [fjord.jpg](fjord.jpg) together. The [desktop entry](org.crowbaros.Murmuration.Studio.desktop) expects `murmuration-studio` on PATH. Studio runs offline and installs no desktop services.

- **Ctrl+Enter** starts the flight. Choose **Cancel** or press **Esc** in the opening dialog to stop startup. Studio hides when the player submits its first frame. **Esc** in the player returns to Studio. **F1** in Studio shows the keys. Sound starts off.
- Automatic light follows the inlet clock or the directed spectacle’s light. Occasional spectacles follow the world schedule. Choose None for ordinary flight. Gentle slows time, fixes the camera and excludes spectacles.
- Live flock adds 1,024, 2,048, 4,096 or 8,192 [steering birds](../studies/fjord/native/README.md#a-steering-flock) to the authored flights. Studio starts at 2,048. Try 8,192 with seed 1, Clearing weather and spectacles set to None for a dense westbound turn. The bank starts fresh on each visit. Choose **Off** to keep only the authored flights.
- Persistent weather uses the [player’s private checkpoints](../studies/fjord/native/README.md#persistent-weather-and-clock) in `$XDG_STATE_HOME/murmuration` (normally `~/.local/state/murmuration`). A steady front leaves them untouched.
- Automatic quality checks Linux power supplies at launch. It selects Eco (30 fps cap) on a discharging system battery or Balanced (60 fps cap) otherwise, including when no status is available. Both use adaptive detail and keep your chosen flock count. If flight is uneven, try a smaller flock. See the [playback trials](../studies/fjord/trial/2026-12-19/README.md#five-minute-repeats) for the observed limits.

## Save a still or a clip

Choose **Save still** (**Ctrl+S**) for a 1920 × 1080 PNG. Choose **Record clip** (**Ctrl+R**) for 1 to 30 seconds of silent 1920 × 1080 video at 30 fps. MP4 export needs FFmpeg with the libx264 encoder on PATH. The player renders only the artwork, even if sound is on or another window covers the desktop.

Pick steady weather and a start from 0 to 120 world seconds into the flight. For a repeatable opening, choose a named light or direct a spectacle. The birds fly from the opening to the selected instant before rendering begins. A long approach or a dense flock can take time. Gentle keeps its slower pace throughout the clip. Ten seconds of film at that pace cover 4.8 world seconds.

Choose a local file ending in `.png` or `.mp4`. Follow the progress of the flight and the recording, or choose **Cancel** to keep the previous file. Studio uses a hidden temporary folder beside the destination and replaces the chosen file only after success. A crash can leave a `.fjord-still-*`, `.fjord-clip-*` or `.fjord-scene-*` folder there. Export leaves persistent weather alone.

## Share an opening

Try the [Last light scene and both films](../studies/fjord/native/evidence/flight/2026-12-27-last-light/README.md). Choose **Last light**, **Clearing**, **2,048 birds**, seed **9801** and **Spectacles → None**. At 19.5 seconds the flock curls through the bright gap above the water. Turn on **Fixed camera** to see the waterfall alongside it. **Custom** lets you enter a starting time in world seconds.

Choose **Scene → Save scene** (**Ctrl+Shift+S**) to keep the opening as a small JSON file. Pick steady weather. With Automatic light, choose a starting light for replay or let a directed spectacle choose it. The file contains the flight settings and the [native player's content identifiers](../studies/fjord/native/README.md#share-a-flight). It leaves out your weather history, sound, quality and display settings. Share the matching player and pack version with the person opening the file.

Choose **Scene → Open scene** (**Ctrl+O**) to check the file and load the controls. Nothing starts until you press **Watch**. Your current Gentle, Fixed camera, Dim light and spectacle exclusions stay in effect if they are more restrictive. Adjust them before watching if you want the original direction. Live playback can drop steering steps under load. Use a recording to share the rendered motion exactly.

## Checks

Run `python3 -B -m unittest` here for argument and battery tests. Run `python3 -B check_wayland.py` with Sway, swaymsg, wtype and working GLES for a private GTK check with a silent substitute player. This checks the controls, window return and file handling.

To include the native Vulkan player, set `PLAYER` and `PACK` as above and run the following command with FFmpeg, libx264 and ffprobe available. It opens a panorama on two virtual displays, directs sound into a temporary byte sink, dismisses the player with Escape and checks its weather checkpoint. It compares a saved Eclipse PNG with the same frame rendered directly, cancels a blocked encoder and decodes a one-second clip. It also reopens a scene and checks that incompatible files leave the controls unchanged.

```sh
python3 -B check_wayland.py --player "$PLAYER" --pack "$PACK"
```

With FFmpeg on PATH, run `python3 -B check_capture.py --player "$PLAYER" --pack "$PACK"` to compare the decoded stills at launch and 19.5 seconds with the raw frames of a continuous recording, with moving and fixed cameras. It replays the turn from saved scenes and checks how the player handles failed encodes and existing files. This check needs Vulkan and runs without a display.

## Artwork

[The Fjord](fjord.jpg) by Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. Studio uses the fair-weather frame from the [native Vulkan comparison](../studies/fjord/native/evidence/weather/fronts.webp), cropped to its top-left 800 × 450 view and converted to JPEG with ImageMagick. This is a static illustration. The [production credits](../studies/fjord/native/README.md#credits), [scene and Moon notices](../studies/fjord/FLIGHT.md#credits) and third-party terms apply. SHA-256 `c2dd4bc6c530e991de5f7858abe687c4082cf3211138ff41a4c2eb1261402903`.
