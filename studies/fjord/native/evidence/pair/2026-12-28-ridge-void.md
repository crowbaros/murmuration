# Water and Ridge in Studio · 28 December 2026 UTC

Open [Water and Ridge](../../../../../studio/scenes/README.md#water-and-ridge) with **Ctrl+E**. In **The Divide**, look for light in the hollow below the pass. In **Dark water**, look for a turn travelling through the bottom of the bank. Press **C** to see the view from shore before choosing. **Ctrl+T → Open paused** takes you to that instant. In the player press **C** again.

## What reached the screen

The [standalone](2026-12-28-ridge.json) and [Void](2026-12-28-ridge-void.json) players were built at `e7af0033f231563e6ad1cb4b2518cceef88b3662` from the same source and offline pack. Studio, the directions and the [53 checked illustrations](../../../../../studio/scenes/SHA256SUMS) match `ae78cd13aaff923690dd58034464a288cc96becb`. These measurements apply to that combination.

We moved each complete Studio folder before launching it, then opened all 24 marked files from outside the folder. For each file we pressed Enter in **Watch from**, read the paused 1920 × 1080 picture with grim, switched cameras in the player, read the new picture and returned to Studio with Esc. For example, `dark-water-shore` is both the first picture of its own file and the second picture of `dark-water`.

All 96 captures matched their reference RGB bytes exactly. The [screen record](2026-12-28-ridge-scenes.csv) has one row per view. `scene_sha256` identifies the JSON, `illustration_rgba` the decoded full-size still and `reference_rgb` the same pixels without alpha. The other four columns identify the pictures read from the screen. Each digest covers row-major bytes with no header, except for the scene file, which is hashed whole. The smaller JPEGs in the gallery are lossy.

For the [six Ridge pairs](../../../trial/2026-12-28-ridge/README.md#six-moments), the RGBA hashes also matched the marked frames in the uncompressed films. The first five [Water pairs](../../../trial/2026-12-28-water/README.md#five-flights) use the same opening settings and marks as the earlier water study. The later flight has new cloud and flock paths and a different identifier. The sixth pair follows the Witness above the waterfall.

## Repeating the check

Use the [Studio bundler](../../../../../studio/README.md#make-a-local-review-copy) and a [trusted player and pack](../../../../../engine/README.md#stage-a-tested-pair). Set `STUDIO` to the new folder and `SCENE` to one stem from the CSV. Open the file on a 1920 × 1080 display with scale one. In the private check, Studio and the player both occupied the whole output with no panel, borders or cursor in the capture.

```sh
"$STUDIO/Studio" "$STUDIO/scenes/$SCENE.json"
```

For an independent reference in the same camera, record from the saved mark. Hash the RGBA picture before encoding.

```sh
"$STUDIO/player/fjord" record --replay "$STUDIO/scenes/$SCENE.json" \
  --at-mark --size 1920x1080 --fps 30 --frames 1 | sha256sum
```

Both copies verified all 156 installed file digests. The players reproduced 53 scene files, four extra marks and seventeen scheduled turns byte for byte. Both accepted all thirteen ordinary routes with moving and fixed cameras, with and without scheduled spectacles, and under Gentle. The [GTK check](../../../../../studio/check_wayland.py) reused one filename for all 24 views with each build to confirm that the picture, camera and time come from the scene.

The host run also exercised still and clip recording, paused playback, both cameras, silent and stereo clip previews, seeking and saving. Sound went to a private sink. The [Void package](2026-12-28-ridge-void.sha256) targets x86-64, with a highest required glibc version of 2.39 against 2.41 in the build root. The comparison ran both binaries on the same host in isolated headless Sway with a GeForce RTX 4090 and driver 620.85.02. It does not establish physical scanout, timing between displays, speaker output or a booted CrowbarOS result.
