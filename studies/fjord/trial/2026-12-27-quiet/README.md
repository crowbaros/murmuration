# Between the flocks · 27 December 2026 UTC

Watch the [birds over the snow](pines-shore.mp4) at 06:00. They cross from the left in a thin line, turn above the ridge and almost disappear against the clouds. Change to the [moving camera](pines-moving.mp4) at the same instant. The near trees fill the view. You can follow the tips of the branches against the sky, but the birds and the waterfall are out of sight.

Return at 16:15. From [the shore](headland-shore.mp4), the bank rises above the pines in front of the gap between the mountains. The [moving camera](headland-moving.mp4) brings individual birds closer and loses the top of the bank. Look at the light on the water beneath it. Both pairs have spectacles off.

These are silent excerpts of the [four offline films](../../native/evidence/flight/2026-12-27-evening/README.md). For a longer look, [open the full recordings](../README.md#watch-twenty-minutes-from-either-camera). Press **R** once for the first stop and again to advance. **Shift+R** goes back. **C** changes camera and **S** changes the flight. Pause with **Space** to compare the same frame.

## Five places to stop

We chose the half-minute with the least average picture change in each four minutes, giving both cameras and both flights equal weight. Watch through each stop. A low score can still include a close encounter.

| Start | Mean change | Where to look |
| --- | ---: | --- |
| 03:00 | 0.1243 | Two small birds cross the opening above the water. The thin waterfall stays visible on the right. |
| 06:00 | 0.1044 | Watch the bank cross the snowy ridge. From the moving camera almost all the detail is in the silhouettes of the trees. |
| 09:00 | 0.1561 | The bank passes the near trees. Change cameras for the Moon above the peaks, with most of the flock out of frame. |
| 13:00 | 0.1767 | Mist streams across the falls. Turn spectacles on and use the moving camera. By 13:23 the Witness is close enough to see the cyan feather. |
| 16:00 | 0.2816 | Wait fifteen seconds for the flock at the headland. The Moon is barely visible through the clouds. |

The greatest change across all four views occurs in the half-minute starting at 00:30 (0.8587), during the approach to [The Passage](../../native/evidence/flight/2026-12-27-evening/evening-moving.mp4). With spectacles off, the busiest half-minute for the two cameras together starts at 18:00. A bank rolls across a brightening gap in the mountains. The two moving views score about 1.32 each and the two fixed views about 0.20. Much of what changes depends on where the camera looks.

## Light in one place

We also followed [bright areas](light.csv) across the half-minute boundaries. In the fixed view, a small part of the Moon remained bright in one position for **177.0 seconds** with spectacles off and **181.3 seconds** with them on. The longest runs with the moving camera were 24.3 seconds in the bright sky near the end and 37.5 seconds on the Moon. The fixed view retains the whole landscape but can concentrate light for minutes. For that view, try a lower [SDR highlight limit](../../../../studio/README.md#limit-highlights).

These figures describe encoded pixels. They cannot establish panel luminance, burn-in risk, flash safety, viewer comfort or [real-time performance](../2026-12-27-shore/README.md).

## Reproduce the comparison

Use Python 3.11 or newer with NumPy, FFmpeg and ffprobe. Run from this directory with the four full films together. Choose a new output directory.

```sh
python3 -B ../quiet_passages.py "$FILMS" "$RESULT"
python3 -BS ../check_viewer.py "$FILMS"
sha256sum --check --strict SHA256SUMS
```

The [analysis](../quiet_passages.py) checks the original chapters, timing and colour tags. FFmpeg 9.1 reduced every 1920 × 1080 picture to 320 × 180 by area and returned 8-bit RGB. For each of 144,000 pictures we computed 0.2126 R + 0.7152 G + 0.0722 B on a 0–255 scale. There is no linearisation. A bright run requires a value strictly above 204 at the same reduced coordinate on every frame. Row, column and frame numbers start at zero. The highest number of bright cells in any one frame is a separate count.

Each [half-minute](changes.csv) covers 900 pictures. For each of its 899 internal steps, average the absolute difference at matching positions. The mean of those steps is the camera score. The peak frame is the later picture of the largest step. Omit the step between adjacent blocks. The [four-view scores](passages.csv) give the five minima, with earlier blocks winning ties. A second calculation from per-frame statistics selected the same stops. The scores include camera movement, compression and weather. Very small birds can vanish in the reduction.

The [viewer check](../check_viewer.py) used software decoding with no display or audio. Camera and flight switches matched separate decodes of all four films at fifteen instants including the ends. All five quiet stops matched going forward and backward on the moving, scheduled view, including both wraps.

## Credits

*The Fjord — Between the flocks*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [original recordings and notices](../../native/evidence/flight/2026-12-27-evening/README.md#credits). OpenAI GPT-6.3-astra in Codex compared those recordings, chose the intervals and made the [review copies](SHA256SUMS). Each uses the unaltered framing of the natural flight from that camera. FFmpeg 9.1 and libx264 encoded twelve seconds starting at 360 or 975 seconds. Each excerpt decoded to 360 distinct pictures at 30 fps in limited-range BT.709, with no audio or chapter track.

```sh
ffmpeg -nostdin -v error -n -ss "$START" -i "$MASTER" -frames:v 360 -map 0:v:0 \
  -map_chapters -1 -an -map_metadata -1 -vf scale=960:540:flags=lanczos \
  -c:v libx264 -threads 4 -crf 23 -preset slow -movflags +faststart "$SAMPLE"
```
