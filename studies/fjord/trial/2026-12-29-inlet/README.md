# One minute on the inlet · 29 December 2026 UTC

[Fly over the inlet](Moving.mp4) or [watch from shore](Shore.mp4). Start with the light on the water. Ten seconds in, look into the hollow between the peaks. On the next two turns follow the last few birds at the bottom of the flock. Stay for the change in the trees as the mist clears.

These are six visits at normal speed. The cuts skip between flights. Both silent films show the [same revision](../../native/evidence/pair/2026-12-29-low-light.json), weather and birds at the same instants. Each is a small review copy of a 60 fps offline Vulkan recording.

## Watch either side

With Python 3.11 or later and mpv with Lua, run this from the repository root.

```sh
python3 -BS studies/fjord/trial/2026-12-29-inlet/watch.py
```

**Space** plays. **C** switches cameras. Each number pauses at the picture below. **R** returns to the start of that shot, **L** repeats it and **P** finds its picture again. Press **,** or **.** for one frame, **I** for the flight time, **?** for help and **Q** to leave. Add `--shore` to begin on shore.

| Key | Shot | Film | Picture | Moving | From shore |
| --- | --- | --- | --- | --- | --- |
| 1 | Inlet | 0–10 s | 0:03 | [1:07](scenes/Inlet-Moving.json) | [1:07](scenes/Inlet-Shore.json) |
| 2 | The Divide | 10–18 s | 0:13 | [1:37](scenes/Ridge-Moving.json) | [1:37](scenes/Ridge-Shore.json) |
| 3 | Dark water | 18–27 s | 0:22 | [0:12](scenes/Dusk-Moving.json) | [0:12](scenes/Dusk-Shore.json) |
| 4 | White ribbon | 27–36 s | 0:31 | [5:12](scenes/Waterfall-Moving.json) | [5:12](scenes/Waterfall-Shore.json) |
| 5 | Sunset | 36–48 s | 0:45 | [5:13](scenes/Sunset-Moving.json) | [5:13](scenes/Sunset-Shore.json) |
| 6 | Low sun | 48–60 s | 0:54 | [3:05](scenes/Return-Moving.json) | [3:05](scenes/Return-Shore.json) |

The links give minutes and seconds from launch in [Studio](../../../../studio/README.md#watch-from-a-picture). For a matching local kit, add `--studio "$KIT/Studio/Studio"` with `KIT` pointing to the trusted Fjord-Review folder. **Ctrl+T** continues from the current picture. **Enter** or **Ctrl+S** sets up a still and **Ctrl+R** sets up a clip.

Try **3**, then **.** to advance one picture. With a [Studio kit that supports fractional frames](../../../../studio/README.md#save-a-still-or-a-clip), **I** shows `0:12:00.50`. The `.50` means half of a 30 fps world frame. **Ctrl+T** opens that same picture, even on the final frame before a cut. Earlier kits and independent launchers receive the preceding whole frame.

### Return to a saved picture

In Studio, open the still preview and choose **Save scene…**. From this directory in the checkout, run the following with the path to the saved scene. For example, this opens Dark water on shore.

```sh
python3 -BS watch.py --scene scenes/passage/Dusk-Shore.json
```

The film opens paused on the saved frame and camera. Press **C** to see that instant from the other side. Add the same `--studio` option to take another picture. Both sets of scenes below work. A different opening, a crop or an instant between film frames belongs in Studio. The viewer sends only a checked local scene to the launcher.

### Which player opens these pictures?

The links above use the original [Low sun player](../../native/evidence/pair/2026-12-29-low-light.json). With the [Passage player](../../native/evidence/pair/2026-12-29-passage.json) or its [Void build](../../native/evidence/pair/2026-12-29-passage-void.json), point `--studio` at the bundled Studio launcher as usual. The viewer follows a link to a bundled launcher. It checks the pack and flight identifiers in **The Divide** and **Spring thaw** to select the original scenes or the [Passage scenes](scenes/passage/). Spring thaw covers the seasonal sky in the last shot. This also works for a local rebuild with the same two flights. If neither set matches, omit `--studio` to watch the films on their own.

For a launcher with a player record but neither illustrated opening, the viewer still recognizes the Passage revision in `player/edition.json`. Independent launchers without a record get the original scenes.

The [twelve takes](tables/replay.csv) from the new Linux player matched the originals in all **7,920 uncompressed frames**. This includes the first five seconds of Sunset in each camera, before the film cuts in. Both new builds returned the same scene files. Only their flight identifier changed. That comparison applies to these six visits. For a turn that *did* change, see [The Passage](../2026-12-29-passage/README.md).

## What happens to the line?

In [the earlier flight](../2026-12-28-ridge/README.md#where-the-black-line-came-from), thousands of low birds could reach almost the same height together. In these new pictures the turn travels through the flock. To check the visible edge we compared **every frame** of both nine-second shots in each camera with the flight before the change.

For each column, [the check](paired.py) looks four rows down. It counts a step if the lower pixel is at least 24 BT.709 luma levels brighter on a scale of 0 to 255. It takes the largest count along any one row. On its own, this finds the shoreline in White ribbon and can pick up ripples. For the paired count the increase must also exceed the other flight’s increase at the same position by at least 24 levels. This suppresses edges the cameras see in both editions. The columns can be separated. The [flight study](../2026-12-28-ridge/current/crossings.csv) counts the bird centres separately.

| Shot and camera | Median columns, earlier | Revised | Peak, earlier | Revised | At the marked picture, earlier → revised |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dark water, moving | 567.5 | 140 | 633 | 191 | 596 → 144 |
| Dark water, shore | 572 | 136 | 635 | 184 | 599 → 130 |
| White ribbon, moving | 242 | 97 | 356 | 148 | 344 → 115 |
| White ribbon, shore | 177 | 62 | 254 | 94 | 246 → 69 |

The [frame table](tables/steps.csv.xz) includes both counts. The figures above use the full 1920 × 1080 inputs. A paired step reached an eighth of the width in **1,414 of 2,160** earlier pictures and **none** of the revised ones. In a separate check of two local 1080p comparison films, the counts were 1,411 and zero. We decoded each unscaled 540-row strip separately. Those films keep the earlier view above the revision. They are separate from the two reduced films here.

## Water and high cloud

In [the inlet patch](../2026-12-28-water/README.md), each row of a 504 × 108 crop at (576, 972) is divided into nine 56-pixel averages. For each average the test takes the absolute difference between a frame and the midpoint of its two neighbours. Across [598 steps per view](tables/water.csv.xz) the mean fell from 1.960 to 0.825 luma levels in flight. It fell in every second of the ten-second descent. From shore it rose from 0.041 to 0.075. The ripples move more with that camera still. The measurement includes genuine motion as well as aliasing.

[The cloud measurement](../../../../worlds/fjord/source/river/stratus_check.py) separates narrow horizontal strokes from fine grain and larger forms. We used the 852 × 114 patch at (480, 768) in flight and 816 × 102 at (240, 966) from shore. Grain, bands and changes in the bands fell in each of [30 consecutive groups](tables/cloud.csv) of 16 frames per view. Median band strength fell from 0.830 to 0.195 in flight and 0.409 to 0.200 on shore. Large forms retained most of their contrast. The additional group at frame 180 covers the marked picture and the next fifteen frames. See [the broader comparison](../2026-12-28-ridge/README.md#the-high-cloud) for thinner cloud and rain, where some errors rose.

## Repeat

Use the [matching player](../../../../engine/README.md#build) with its own pack. All visits use seed 9801, 2,048 steering birds advanced from launch and four foreground samples. The Divide and Sunset call up the Divide. The other shots have spectacles off. Low sun uses the fictional spring sky with clearing weather. The other shots use changing weather.

[The cuts](tables/cuts.csv) list source revisions, timings and SHA-256 digests of the uncompressed RGBA recordings, marked frames and marked RGB. Times under `first` and `mark` are seconds in the flight. `at`, `count`, `source_start` and `source_count` count frames at 60 fps. Sunset starts 300 frames into an 18-second recording. Its digest covers all 1,080 source frames. `row` is the top of each strip in the separate full-width comparison.

For the earlier recordings, use the [first water player](../../native/evidence/pair/2026-12-28-sound.json) for Inlet and the [next one](../../native/evidence/pair/2026-12-28-water.json) for The Divide, Dark water and White ribbon. Sunset uses the [earlier sky](../../native/evidence/pair/2026-12-28-shelf.json). Low sun uses the [previous lighting](../../native/evidence/pair/2026-12-29-descent.json). Each revised view uses the player at the top of this page. Keep the original recordings outside Git.

For example, run both versions of Dark water into separate files with the following settings. Add `--locked` for shore. For White ribbon change `--moment` to 383600 and `--at` to 308. The paired test needs NumPy and OpenCV. Use a fresh output folder.

```sh
"$PLAYER" record --pack "$PACK" --size 1920x1080 --seed 9801 --flock 2048 \
  --moment 10776 --weather changing --natural --from-launch --at 8 \
  --fps 60 --frames 540 > "$RUN/revised.rgba"
python3 paired.py Dusk Moving --raw "$RUN/earlier.rgba" "$RUN/revised.rgba"
```

From this directory, run the checks below. The first two need only Python and GNU coreutils. For exact decoding, use FFmpeg 9.1 with the same BT.709 conversion. The [viewer check](check_watch.py) uses mpv with null video and audio outputs. It compared 84 directly decoded pictures with the two cameras in the viewer, checked all six repeat intervals and checked 336 requests against a stand-in Studio launcher in each of three configurations (original, Passage and Passage with fractional frames). It also opened 36 saved times at the first frame, the frame after the detail and the final frame of each shot in both cameras. The [route tests](test_watch.py) cover both Void builds, local rebuilds, linked launchers, a damaged scene and mismatched flights and packs.

```sh
sha256sum --check --strict --quiet SHA256SUMS
python3 -BS verify.py
python3 -BS test_watch.py
python3 -BS verify.py --decode
PYTHONPATH=.. python3 -BS check_watch.py
```

The [picture table](tables/pictures.csv.xz) gives RGB peak signal-to-noise ratios and the digests of the reduced and decoded RGBA pictures. [Prints](tables/prints.csv) includes the six full-size local films for comparison. The [file list for the Void build](../../native/evidence/pair/2026-12-29-low-light-void.sha256) describes a second player checked on the same Linux graphics stack. These recordings measure picture differences. They give no live frame rate or physical display result.

## Credits

*The Fjord — One minute on the inlet*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. [Code under MIT](../../../../LICENSE). OpenAI GPT-6.3-astra in Codex adapted the project’s shaders and flock paths, selected and recorded the six visits from the existing Fjord art, and made the two-camera viewer. The project’s [concept art](../../../../art/README.md) informed the light. See the [landscape and lunar credits](../../FLIGHT.md#credits). The Moon uses [Ernie Wright’s CGI Moon Kit](https://svs.gsfc.nasa.gov/4720/), the LROC WAC Color Mosaic from Arizona State University and Lunar Orbiter Laser Altimeter elevation data from NASA Goddard. The visible hemisphere was reprojected and graded for The Fjord.

We reduced each unencoded SDR frame to 960 × 540 by averaging groups of four pixels with OpenCV’s area filter. FFmpeg 9.1 encoded both films with libx264, slow preset, CRF 20, BT.709 and 4∶2∶0 sampling. No audio, titles or controls are baked into the images.
