# After rain · 28 December 2026 UTC

Watch [from shore](Shore.mp4) or [follow the flock](Moving.mp4). The first birds cross in dry air. At 00:12 the mountain nearly disappears. At 00:24 look for the gold in the water and the direction of the birds above it.

Each film has three twelve-second chapters. Each chapter starts a new flight in the same evening light. The cut changes how much rain has passed through the inlet. The bird simulation starts at launch.

| Start | Visit | Time away | Rain | Water left on the rocks | Open in Studio |
| --- | --- | ---: | ---: | ---: | --- |
| 00:00 | [Before rain](../../../../../../studio/scenes/before-rain.jpg) | 0 min | 0% | 0% | [Shore](before-rain-shore.json) · [Moving](before-rain-moving.json) |
| 00:12 | [Cloudburst](../../../../../../studio/scenes/cloudburst.jpg) | 150 min | 97% | 98% | [Shore](cloudburst-shore.json) · [Moving](cloudburst-moving.json) |
| 00:24 | [After rain](../../../../../../studio/scenes/after-rain.jpg) | 240 min | 0% | 46% | [Shore](after-rain-shore.json) · [Moving](after-rain-moving.json) |

The percentages are rounded strengths in the [weather simulation](../../../../../../engine/src/weather.rs). Last light begins at 383600 world seconds, with seed 9801, 2,048 steering birds, the original landscape, Standard motion, full light and no spectacles. The [return route](../../../../../../engine/src/cycle.rs) responds to water left by the storm. It stays fixed for the flight.

## Stay with a wingbeat

From the repository root, run `python3 -BS studies/fjord/trial/review_selections.py --weather` with ffprobe and mpv with Lua support. Press **P** to pause at the first illustration. Press **W** twice to follow the same ninth second through rain and clearing. **C** swaps cameras. Use **I** to see the chapter, camera and time into the flight. **Space** plays or pauses.

In [Studio](../../../../../../studio/README.md#return-after-rain), press **Ctrl+E**, choose **Weather** and open **After rain**. Change **Time away** to see the rain gather. The [longer films](../../../../trial/README.md#compare-the-weather) add the Witness in **Wet ledge**, the waterfall in **Runoff** and the flock above the spruce in **Sunlit point**. Each camera has six visits of 24 seconds each. **W** works in the first three. The last three change the light, season or framing.

## A private return

The [Wayland check](../../../../../../engine/tests/returns.py) started a separate Persistent visit and moved copies of its temporary checkpoint into the past. At 0, 150 and 240 minutes, all six stored weather channels matched `--forecast 9801`. The original file stayed unchanged.

Starting a player takes time. For the picture comparison we used a second set of copies with the fractional minute cleared and the calendar anchor just ahead of launch. That aligned each paused return with the whole minute chosen for the [replayable cycle](../../../../../../engine/README.md#return-after-rain).

For each of the six views, the first RGB picture matched on both mirrored outputs, in the focused F12 capture, on replay of the corresponding scene and in a direct still. The [readings](returns.csv) give the six unsigned 16-bit channels and SHA-256 of the 1280 × 720 RGB bytes in row order. Heading is measured in 1/65536 turns. The two outputs were virtual Sway 1.12 screens configured at 60 and 120 Hz. These checks simulated time away. Physical sleep, scanout and the lock screen need separate observations.

## Pictures and films

The films are silent **offline Vulkan renders** with a GeForce RTX 4090 and driver 620.85.02. The player used native sources at `44392ace5f129e41d81bc63c3084b7fe4cee203d`. Its SHA-256 was `9565ee1681d11b1cde99e0f823dd48b74080d6ce73f1e9e52bb7ed0878c91684`. The pack SHA-256 was `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a`.

The [recorder](../../../../trial/render_selections.py) saved a PNG at each illustrated instant from the frames entering the encoder. For the six original camera choices those pixels matched the six [gallery renders](../../../../../../studio/scenes/README.md#weather) before reduction to JPEG. Both full films and both excerpts had one timestamp at each 30 fps frame boundary and distinct decoded luma planes within each film.

[Video readings](video.csv) include the sizes, frame counts and file digests. The smallest and largest mean Y values use `(mean(Y) − 16) × 255 / 219` for limited-range BT.709. The largest step is the greatest absolute difference of adjacent means within a chapter. The short films reached at least 41.817 dB from shore and 38.995 dB in flight against the corresponding downscaled frames of the full films, using 8-bit luma PSNR with peak 255. These describe the encoded pictures. Playback speed and physical display brightness are separate questions.

## Repeat

Run `python3 tests/returns.py "$PLAYER" "$PACK"` in the native directory with the [private Wayland prerequisites](../../../../../../engine/README.md#return-after-rain). For the pictures, follow the [gallery instructions](../../../../../../studio/README.md#artwork). For the films, run the [six-visit recording](../../../../trial/README.md#compare-the-weather) first. Keep the full copies outside Git.

From the trial directory with FFmpeg and libx264, make a fresh excerpt folder. Take the first 360 of every 720 frames, stopping after three chapters. Add their titles without another encode.

```bash
python3 -BS - "$RUN/After rain" "$RUN/Short" <<'PY'
import shutil, subprocess, sys, tempfile
from pathlib import Path
from long_visit import copy_chapters
from selections import after_rain

source, output = map(Path, sys.argv[1:])
output.mkdir(mode=0o700)
for film in after_rain(excerpts=True):
    name = film.name + ".mp4"
    for cut in film.cuts:
        scene = source / "scenes" / (cut.opening.name + ".json")
        cut.check_scene(scene)
        shutil.copyfile(scene, output / scene.name)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / name
        filters = r"select=lt(mod(n\,720)\,360),setpts=N/(30*TB),scale=768:432:flags=lanczos"
        subprocess.run([
            "ffmpeg", "-nostdin", "-n", "-xerror", "-v", "error", "-threads", "3",
            "-filter_threads", "1", "-i", source / name, "-map", "0:v:0",
            "-frames:v", "1080", "-vf", filters, "-c:v", "libx264", "-threads", "4",
            "-crf", "22", "-preset", "slow", "-map_metadata", "-1", "-map_chapters",
            "-1", "-an", raw,
        ], check=True)
        copy_chapters(raw, output / name, film.chapters)
    film.check(output / name)
PY
```

Run `python3 -BS check_selections.py --weather` on the included excerpts. The check compares pictures and Studio requests at the cuts, around the six picture marks in the two cameras and on the last frame carried through the three weather choices. Verify these files with [SHA256SUMS](SHA256SUMS). Different graphics drivers and encoder versions can produce different bytes.

## Credits

*The Fjord — After rain*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [production credits](../../../../../../engine/README.md#credits), [scene and lunar sources](../../../../FLIGHT.md#credits) and third-party terms apply. OpenAI GPT-6.3-astra in Codex directed the existing Fjord assets, held the light across three returns, framed three closer views and assembled the two-camera edits. FFmpeg 9.1 and libx264 encoded the 1920 × 1080 films at CRF 16 and the 768 × 432 Lanczos excerpts at CRF 22. No audio, private checkpoint or location was included.
