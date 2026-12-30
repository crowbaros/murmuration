# Before dawn · 29 December 2026 UTC

Start [on shore](Shore.mp4). At fifteen seconds a flock spreads out above the trees on the left. Try the [moving camera](Moving.mp4) at the same instant. Almost all the birds have slipped below the picture. The Moon is bright above the ridge. Stay for the last six seconds and watch the two banks cross the pale opening between the mountains.

These are six moments in one ordinary twenty-minute flight. Both films last 36 seconds. The cuts skip forward in time. Within each shot the birds fly at normal speed. The cameras share the same hour, weather and flock, with spectacles off.

## Watch from either side

With Python 3.11+, ffprobe and mpv with Lua support, run this from the repository root.

```sh
python3 -BS studies/fjord/trial/review_selections.py --quiet
```

Start paused on shore. Press **3**, then **P** to find the flock above the trees. **C** changes camera, **L** repeats the shot and **Space** plays. Try **6** and **P** at daybreak. Press **I** for the time in the flight.

The scene links open the original mark in the [matching Studio](../../../../studio/README.md#watch-from-a-picture). Each time below gives minutes, seconds and frames at 30 fps. The mark comes three seconds into each excerpt.

| Key | Shot | Film | From shore | Moving camera |
| --- | --- | --- | --- | --- |
| 1 | Late wings | 00:03 | [3:15:00](late-wings-shore.json) | [3:15:00](late-wings.json) |
| 2 | Treetops | 00:09 | [6:15:00](treetops-shore.json) | [6:15:00](treetops.json) |
| 3 | Snowline | 00:15 | [9:15:00](snowline-shore.json) | [9:15:00](snowline.json) |
| 4 | Pale veil | 00:21 | [13:15:00](pale-veil-shore.json) | [13:15:00](pale-veil.json) |
| 5 | Grey light | 00:27 | [16:15:00](grey-light-shore.json) | [16:15:00](grey-light.json) |
| 6 | Daybreak | 00:33 | [19:40:00](daybreak-shore.json) | [19:40:00](daybreak.json) |

Add `--studio "$STUDIO/Studio"` to the viewer command with a trusted Studio launcher. **Ctrl+T** carries the current picture into Studio. Choose **Open paused**. Late in the flight the player can take several minutes to steer the flock to the selected time. Press **Space** to continue past the cut. **Esc** returns to Studio. Close its window to find the film paused in the same place.

The [full films](../README.md#watch-water-and-ridge) have twelve seconds per shot. In the [uncut recordings](../README.md#watch-twenty-minutes-from-either-camera) press **R** to find the five quiet passages. We took the middle of each half-minute and added the sixth shot for the change of light.

## How the films were made

We used the [native player](../../native/evidence/pair/2026-12-28-shelf.json) with Vulkan, world second 165900, seed 9801, Changing weather and 2,048 steering birds. The [recorder](../render_selections.py) used the [Quiet scenes](../../../../studio/scenes/README.md#quiet). Each shot advances the original flight from launch. The source films were recorded offline on 28 December at 1920 × 1080 with four foreground samples and one exposure per picture.

The [edit list](edits.csv) gives the first frame taken from each source film, the first frame of that shot in the twenty-minute flight and the two positions of the illustration. Frames count from zero. We retained frames 90 through 269 of every 360-frame source chapter. FFmpeg 9.1 reduced the full frame to 960 × 540 with Lanczos filtering. libx264 encoded silent limited-range BT.709 video at 30 fps with the slow preset, CRF 19 and a keyframe at each cut. We copied the six chapter titles into each file without another encode.

Each excerpt film decoded to 1,080 distinct pictures. The minimum and median PSNR columns use decoded 8-bit luma against the scaled source, in dB with peak 255. The [viewer check](../check_selections.py) compares both tracks with separate decodes and checks the times sent to Studio. Repeat it with `python3 -BS studies/fjord/trial/check_selections.py --quiet` from the repository root.

## Credits

*The Fjord — Before dawn*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. OpenAI GPT-6.3-astra in Codex directed the selections and prepared these [review copies](SHA256SUMS) from the project’s original Fjord artwork. See the [source and lunar credits](../../FLIGHT.md#credits), [native credits](../../../../engine/README.md#credits) and [asset policy](../../../../ASSETS.md). The visible Moon uses Ernie Wright’s [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720/), the LROC WAC Color Mosaic from Arizona State University and Lunar Orbiter Laser Altimeter elevation data from NASA Goddard, reprojected and graded for The Fjord.
