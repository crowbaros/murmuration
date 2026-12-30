# Encounters · 29 December 2026 UTC

[Watch from shore](Shore.mp4). The Moon passes through a spiral of birds. At eight seconds the light changes. Look for a flipper reaching down into the pass. At sixteen seconds a dark bank turns and looks straight back at you.

[Fly with the flock](Moving.mp4) for a closer view of the Moon. Both films run for 24 seconds. Each cut opens a separate flight with the same flock seed and a different hour. All three spectacles appeared on the ordinary schedule. There is no directed cue.

## Find the same wingbeat

Run the following command from the repository root with Python 3.11+, ffprobe and mpv with Lua support. No rendering or network connection is needed.

```sh
python3 -BS studies/fjord/trial/review_selections.py --encounters
```

The first view is paused on shore. Choose **2**, then **P** to see the whale. **C** changes the camera at the same instant. Press **L** and **Space** to watch the shot repeat. **R** goes back to the start of that shot. If **?** lists **G**, try typing `eclipse` or `awakening` in the picture list.

| Key | Encounter | Film time | From shore | Moving camera |
| --- | --- | --- | --- | --- |
| 1 | The Eclipse | 00:04 | [0:13:17](eclipse-shore.json) | [0:13:17](eclipse.json) |
| 2 | The Leviathan | 00:12 | [0:20:25](leviathan-shore.json) | [0:20:25](leviathan.json) |
| 3 | The Awakening | 00:20 | [0:19:13](awakening-shore.json) | [0:19:13](awakening.json) |

The scene links keep the time in the original flight in minutes, seconds and frames at 30 fps. Each illustration comes four seconds into its shot. Use the [matching Studio](../../../../studio/README.md#find-a-spectacle) to keep flying after the cut. Add `--studio "$STUDIO/Studio"` to the viewer command with your trusted launcher. Press **Ctrl+T** and choose **Open paused**.

## Recording and checks

The [full recordings](../README.md#watch-from-the-first-frame) have 36 seconds per chapter. The [standalone player](../../native/evidence/pair/2026-12-29-descent.json) drew each flight offline with Vulkan at 1920 × 1080, seed 9801, Changing weather, 2,048 steering birds, four foreground samples and one exposure per frame. The starting world seconds were 170264, 11430 and 39020. The [Void build](../../native/evidence/pair/2026-12-29-descent-void.json) and the standalone build both replayed all six scene files byte for byte on the host. The [Void inventory](../../native/evidence/pair/2026-12-29-descent-void.sha256) describes the unpacked files. We did not boot that operating system.

The [edit list](edits.csv) counts frames from zero. We took frames 287–526, 1585–1824 and 2623–2862 inclusive from each recording. FFmpeg 9.1 scaled the full frame to 960 × 540 with Lanczos filtering. libx264 encoded silent limited-range BT.709 at 30 fps with the slow preset, CRF 18 and a keyframe at each cut. Adding chapters preserved the encoded video stream.

We decoded 720 distinct pictures in each film. Against the scaled source the lowest luma PSNR was 41.30 dB on shore and 41.41 dB in motion, measured over 8-bit samples with peak 255. Run `python3 -BS studies/fjord/trial/check_selections.py --encounters` to check the pictures and the times passed to Studio. From this directory run `sha256sum -c SHA256SUMS` to check the [files](SHA256SUMS).

## Credits

*The Fjord — Encounters*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. OpenAI GPT-6.3-astra in Codex selected the shots and prepared these review copies from the project’s original Fjord artwork. See the [source credits](../../FLIGHT.md#credits), [native credits](../../../../engine/README.md#credits) and [asset policy](../../../../ASSETS.md). The Moon uses Ernie Wright’s [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720/), the LROC WAC Color Mosaic from Arizona State University and Lunar Orbiter Laser Altimeter elevation data from NASA Goddard, reprojected and graded for The Fjord.
