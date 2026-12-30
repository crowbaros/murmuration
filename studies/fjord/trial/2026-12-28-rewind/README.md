# One second before the pause · 28 December 2026 UTC

[Follow a crossing](Crossing-Moving.mp4) late in a flight without spectacles. [Look from shore](Crossing-Shore.mp4) at the same instant. In the last minute of the scheduled evening, [stay on shore](Evening-Shore.mp4) or [follow the birds](Evening-Moving.mp4). Watch how far the nearest wings move while the distant bank turns.

These silent films play one world second in four seconds. They come from two pauses during live playback. The player drew the slow films separately, steering the birds from the opening each time. This study predates the [water](../2026-12-28-water/README.md) and [high cloud and low flight](../2026-12-28-ridge/README.md) changes. Use the [matching player](../../native/evidence/pair/2026-12-28-sound.json) for the marked scenes.

| Moment | Spectacles | Original camera | Other camera | Time at first picture |
| --- | --- | --- | --- | --- |
| Crossing | None | [Moving](Crossing-Moving.json) | [Shore](Crossing-Shore.json) | `17:40:09` |
| Evening | Occasional | [Shore](Evening-Shore.json) | [Moving](Evening-Moving.json) | `19:55:05` |

In [Studio](../../../../studio/README.md#use-the-time-of-a-picture), try **Long evening** with the same spectacle choice and camera. Press **Ctrl+T**, enter the time in the table and choose **Open paused**. Tap **.** once to see the next picture. Press **C** to look back from the other camera. A late start can take a few minutes.

## Keeping the last second

We ran [the mirror check](../late_picture.py) from launch on two private 1920 × 1080 Wayland outputs at 60 and 120 Hz. The scene used Balanced, full speed, 2,048 steering birds, seed 9801, Changing weather and a starting clock of 165900. We paused after a wait of 1,061.1 seconds in the moving view or 1,196 seconds from shore. Those waits do not set the exact time in the picture. The mark comes from the player after thirty backward steps.

In each completed replay, the check read both mirrors twice at every step and took the earlier picture with **F12**. The player held the flock for a still in each camera and a one-second clip. The returned PNG matched the screens and the still in the original camera. [Continuous draws](../compare_rewind.py) from frame zero matched all 465 comparisons across fifteen replays. Each replay contributed thirty RGBA pictures before encoding and the RGB picture at the original pause. The comparison player was the Sound build.

| Build | Short checks | Long checks | Returned a replay | PNG only | Incomplete |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Playback](../../native/evidence/pair/2026-12-28-playback.json) | 2 | 0 | 0 | 2 | 0 |
| [Reprise](../../native/evidence/pair/2026-12-28-reprise.json) and [Void](../../native/evidence/pair/2026-12-28-reprise-void.json) | 7 | 2 | 5 | 3 | 1 |
| [Sound](../../native/evidence/pair/2026-12-28-sound.json) and [Void](../../native/evidence/pair/2026-12-28-sound-void.json) | 8 | 2 | 10 | 0 | 0 |

- **Playback** lost the replayable time after a 250 ms interruption in both cameras. The pictures remained usable.
- **Reprise** kept the time in four completed 250 ms checks. Both 750 ms checks returned only the PNG. The long moving visit had a gap of about 674 ms and returned only the PNG. The long shore visit returned a replay.
- **Incomplete** records the first Reprise Void attempt at 250 ms. The observed steps on both outputs were the pause, one frame back and then thirty frames back. The screen sample still held the first step when F12 returned the last one. A separate comparison identified both instants. We kept this failure out of the completed count and the continuous draws. The later check waited for each pair of mirrors to settle before the next step.
- **Sound** retained the last second in eight tests with deliberate stops of 250, 674, 750 or 1,000 ms and both long visits. It catches up in bounded steps and uses the requested detail for a reproducible pause. Both long visits also used Medium and Low detail in motion. Both mirrors reported Full throughout the rewind.

The short tests stopped only the player, halfway through a four- or five-second wait. These are capture checks on virtual outputs with other work in progress. They do not establish uninterrupted cadence, the cause of a long frame, physical scanout or power consumption.

## Playback and compression

Each [slow take](slow.csv) contains 120 poses sampled 1/120 of a world second apart. Each frame lasts 1/30 of a second on screen. We drew a 121st pose just for comparison. In each original camera, every fourth uncompressed frame matched the corresponding input to the original one-second clip, and the extra pose matched the pause. The other camera matched its held still on the first frame. All four MP4s decoded to 120 distinct luma planes. Their lowest luma PSNR against the encoder input was 49.286 dB.

The original full-speed clips pose a different question. In the long Sound moving visit, all 30 decoded pictures were closer in mean squared luma error to their own input than to either neighbour. From shore only 12 of 30 met that test in both builds that returned the late clip. The lowest shore PSNR was 47.82 dB. Near-still pictures can be closer to one another than to their compressed copies. Use the raw comparisons to test frame identity.

## Check the record

Run `python3 -BS verify.py` here with Python 3.11+, FFmpeg and ffprobe. The [verifier](verify.py) checks the [file digests](SHA256SUMS), build records, submitted clocks, steps, frame identities, quality scores and decoded luma of all four films. The full-size raw sources and working directories stay outside Git.

- [Visits](visits.csv) records each outcome, player and pack, camera, time and image digests. A blank field means the check did not produce that result.
- [Mirrors](mirrors.csv) gives both outputs. For short tests the gap spans the controlled interruption. For long tests it is the widest interval with a world-time advance before the pause. The corresponding compressed CSV contains the individual submission times and detail settings.
- [Pictures](pictures.csv) gives the raw inputs to each recorded second and luma errors for the long replays. [Continuous comparisons](continuous.csv) gives the corresponding independent draws and final pause. [Slow takes](slow.csv) records the quarter-speed renders. A blank comparison means no matching full-speed picture was requested at that sample.

To repeat the live checks use [Keep the last second](../README.md#keep-the-last-second-of-a-live-flight). To inspect one slow take set `PLAYER` and `PACK` to the Sound pair and use a new, private output file. The last picture in this stream is the comparison at the pause. Reopening the four marked files this way matched the original RGBA digests in all 484 draws.

```sh
"$PLAYER" record --pack "$PACK" --replay Crossing-Moving.json --at-mark \
  --size 1920x1080 --fps 30 --frames 121 > "$RUN/crossing.rgba"
```

*The Fjord — One second before the pause*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. OpenAI GPT-6.3-astra in Codex directed the two views from existing Fjord assets, recorded the visits, rendered the films and carried out the comparisons. The [scene and lunar credits](../../FLIGHT.md#credits), [native notices](../../../../engine/README.md#credits) and [asset policy](../../../../ASSETS.md) apply. The Moon uses Ernie Wright’s [CGI Moon Kit at NASA’s Scientific Visualization Studio](https://svs.gsfc.nasa.gov/4720/), the LROC WAC Color Mosaic from Arizona State University and Lunar Orbiter Laser Altimeter elevation data from NASA Goddard, reprojected and graded for The Fjord.

FFmpeg 9.1 and libx264 encoded the first 120 full 1920 × 1080 frames of each take at 30 fps with the slow preset, CRF 12, a 30-frame key interval, BT.709 limited-range 4∶2∶0 video and no audio. The only change in speed came from drawing at quarter speed in the native player.
