# The moonlit turn · 20 December 2026 UTC

[Watch the turn before dawn](dawn.mp4). The first birds climb over the snow on the right. At 00:18 watch a column of distant birds rise behind the ones crossing the gap between the ridges. Watch again [from shore](dawn-shore.mp4) to see the full width of the turn.

| Time in the evening | Moving camera | Fixed camera | A moment to compare |
| --- | --- | --- | --- |
| 08:00–09:06 | [Moonlit turn](moon.mp4) | [From shore](shore.mp4) | At 00:14 the flock hangs between the spruce tips and the snow. At 00:38 the last birds are leaving the moving view on the left. |
| 14:18–14:54 | [Before dawn](dawn.mp4) | [From shore](dawn-shore.mp4) | At 00:09 the first birds clear the ridge. At 00:27 follow the tail of the nearer flock down into the valley. |

All four are **silent offline recordings** from the [native Vulkan player](../../../../../../engine/README.md#a-steering-flock). Each pair shows the same part of a twenty-minute evening with 2,048 steering birds, other passing flocks and no spectacles. The [playback trial](../../../../trial/README.md#measure-the-filmed-flights) measures the live player separately.

## The approach

In the [previous flight](../2026-12-19-return/README.md#twenty-minutes), the camera cut through the Moon twice while following low birds. The [lens](../../../../../../worlds/fjord/source/river/director.mjs) now widens before the approach, keeping the lower edge on the water. With spectacles off, the lens starts to open 24 seconds earlier. The fixed view and the departure of the Moon at 10:27 keep their framing.

The Moon is still visible when the flock returns before dawn. On the high pass the camera now leaves room for the fading disc. Only a bright Moon draws the camera towards it. With spectacles on, the visit to the ledge still takes the Moon out of frame.

These are the smallest distances from the upper edge of the Moon to the top of the picture at 1920 × 1080, sampled at 30 fps. Negative values indicate clipping.

| Moving camera | Previous flight | This flight |
| --- | ---: | ---: |
| Approach · 08:00–09:05 · scheduled | −76.4 px | 62.1 px |
| Approach · 08:00–09:05 · without spectacles | −90.4 px | 60.9 px |
| Return · 14:35–15:24 · scheduled | −45.5 px | 57.3 px |
| Return · 13:30–15:24 · without spectacles | −125.1 px | 57.3 px |

These are geometric margins. Clouds, the shape of the lit surface and compression can change the visible edge. During the glide at 15:40–15:48, part of the pale disc still passes above the frame as the lens follows the Witness. It comes back, then leaves the picture at 16:10. The [camera tests](../../../../../../worlds/fjord/source/river/continuity.test.mjs) include three earlier turns without spectacles and check the view below the birds.

To repeat the calculation in [the river source](../../../../../../worlds/fjord/source/river/), use the two player revisions in the credits here and in the [previous study](../2026-12-19-return/README.md#credits).

```sh
node --input-type=module <<'JS'
import { score } from './currents.mjs'
for (const [from, to, natural] of [
  [480, 545, false], [480, 545, true], [875, 924, false], [810, 924, true]
]) {
  let top = Infinity
  for (let i = from * 30; i <= to * 30; i++) {
    const { uWorld, uMoon } = score(165900 + i / 30, 1920, 1080, { natural }).common
    const [, y, , h] = uWorld
    const [, centre, , radius] = uMoon
    top = Math.min(top, 1080 * (centre - radius - y + h / 2) / h)
  }
  console.log(from, to, natural ? 'without' : 'with', top.toFixed(1))
}
JS
```

## Where the flock goes

The [framing survey](framing.csv) counts steering bird centres once a second, including launch and the 20:00 endpoint. Each row below covers 1,201 samples. The last column gives the first and last empty sample of the longest run.

| Evening | All 2,048 in frame | None in frame | Mean count | Longest empty run |
| --- | ---: | ---: | ---: | --- |
| Scheduled · moving | 263 | 232 | 1,142.3 | 08:43–09:30 |
| Scheduled · shore | 624 | 32 | 1,765.7 | 00:53–01:00 |
| Without spectacles · moving | 242 | 226 | 1,068.7 | 08:43–09:30 |
| Without spectacles · shore | 625 | 0 | 1,814.4 | None |

At 08:14, all 2,048 steering bird centres fall inside all four views. At 09:30 the moving views have none and both shore views have all 2,048. With spectacles off, the camera on shore keeps at least 14 centres in frame at each sample.

Compared with the [earlier moving views](../2026-12-19-return/framing.csv), the wider lens included more steering bird centres in 69 scheduled samples and 129 samples without spectacles. At every other sample, the count stayed the same. The largest gain came at 14:27 without spectacles, from 79 to 555.

With spectacles on, the moving camera can visit the Witness on the ledge. At 13:31 The Last Bird has cleared the other birds from that view. The fixed camera skips the spontaneous visit and keeps watching the flock over the valley. A directed Last Bird cue can still empty the inlet with the camera locked.

If the player hides the steering flock during a formation or The Last Bird, its count falls to zero. The last four columns of the CSV give totals across all flocks, in the same camera order. For instance, at 09:30 the moving view without spectacles still includes 26 centres from other flights. In that film, 53 samples have no flock centres at all. The longest such run spans 08:43–09:00.

The survey excludes individual close birds and reflections. A centre can fall inside the frame even when a ridge hides the bird, another bird overlaps it or it has faded from view.

In the full film without spectacles, watch the close pass against a distant flock at 17:44. At 18:08 follow the two streams, one rising above the snowy ridge and the other turning across the light below.

## Across displays

The [panel comparison](joins.csv) follows the [earlier flights](../2026-12-19-return/README.md) from launch. It samples the crest at 32.5 seconds, the split and return at 15 and 27 seconds, then the meeting and The Great Crow at 16 and 24 seconds in the directed flight. Both cameras kept the same framing between the whole and tiled render of each shot.

These 50 comparisons cover dual and triple 4K, a pair with a gap, stacked screens and 4K beside portrait. Within eight pixels of each internal edge, the largest difference in any colour channel was 1 out of 255 across 2,987,520 pixels. Across all 866,304,000 panel pixels, 7 differed by more than five levels. The largest difference was 15.

The test compares offline Vulkan renders on simulated layouts and checks that the gaps stay black. It cannot measure physical bezels or when each panel shows its picture. [Repeat the comparison](../../../../trial/README.md#follow-a-turn-across-displays) with the same player and pack.

## Close passes at 8,192 birds

The [two twenty-minute runs](dense.csv) check all 8,192 steering birds for close passes between consecutive poses, across 72,000 intervals per visit. They extend the [earlier spacing studies](../2026-12-19-return/README.md#following-a-crow) by letting the 46-second headland turn continue and raising the evening count from 2,048 to 8,192.

| Flight | Closest centres | Time from launch | Birds | Busiest grid cell |
| --- | ---: | ---: | --- | ---: |
| Clearing over the headland | 0.92562 m | 02:59.822 | 3359 and 3251 | 25 |
| Inlet wind | 0.95000 m | 14:54.199 | 3512 and 2756 | 27 |

The smallest separation in the ten earlier runs was 1.222 m. These distances are between the centres of steering birds. Wings and bodies occupy some of that space. The check cannot establish clearance between wingtips or the distance to terrain or other flocks.

## Repeat the recordings and surveys

Set `PLAYER` and `PACK` to the [native build and pack](../../../../../../engine/README.md#build). Start each film at the original launch time and trim the recording. Starting the simulation at either cut would give a different flock.

```bash
evening=(--pack "$PACK" --size 1920x1080 --moment 165900 --seed 9801 --flock 2048)
record_evening() {
  local name=$1
  shift
  "$PLAYER" record "${evening[@]}" --fps 30 --frames 36000 "$@" \
    | ffmpeg -f rawvideo -pixel_format rgba -video_size 1920x1080 -framerate 30 -i - \
      -c:v libx264 -threads 6 -crf 16 -preset fast \
      -filter:v 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709' \
      -movflags faststart -map_metadata -1 "$name.mp4"
}
record_evening OpenSky --natural
record_evening OpenSkyShore --natural --locked

review_excerpt() {
  ffmpeg -ss "$4" -threads 4 -i "$1.mp4" -t "$5" -c:v libx264 -crf "$2" -threads 6 -preset slow \
    -filter:v 'scale=960:540:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709' \
    -movflags faststart -map_metadata -1 "$3.mp4"
}
review_excerpt OpenSky 21 moon 480 66
review_excerpt OpenSkyShore 19 shore 480 66
review_excerpt OpenSky 19 dawn 858 36
review_excerpt OpenSkyShore 19 dawn-shore 858 36
```

Omit `--natural` for the scheduled films. Keep the full recordings outside Git. The smaller review copies use FFmpeg 9.1 and x264 0.165.3222. Other builds and encoders can produce different bytes.

Run the projection survey in the same shell with `jq`, then the spacing example in the [native crate](../../../../../../engine/README.md).

```bash
count_centres() {
  "$PLAYER" track "${evening[@]}" --fps 1 --frames 1201 "$@" \
    | jq -r '[.frame, ([.bands[] | select(.kind == 9)][0].centres // 0), .centres] | @csv'
}
count_centres > scheduled.csv
count_centres --locked > scheduled-shore.csv
count_centres --natural > natural.csv
count_centres --natural --locked > natural-shore.csv
{
  columns=ordinary_centres,ordinary_shore_centres,natural_centres,natural_shore_centres
  totals=ordinary_all_centres,ordinary_shore_all_centres,natural_all_centres,natural_shore_all_centres
  echo "second,$columns,$totals"
  paste -d , <(cut -d, -f1-2 scheduled.csv) <(cut -d, -f2 scheduled-shore.csv) \
    <(cut -d, -f2 natural.csv) <(cut -d, -f2 natural-shore.csv) \
    <(cut -d, -f3 scheduled.csv) <(cut -d, -f3 scheduled-shore.csv) \
    <(cut -d, -f3 natural.csv) <(cut -d, -f3 natural-shore.csv)
} > framing.csv

cargo test --locked --release --example spacing
cargo run --locked --release --example spacing -- "$PACK" --dense > dense.csv
```

## Credits

*The Fjord · The moonlit turn*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits), [landscape inputs](../../../../../../worlds/fjord/inputs/files.json) and [lunar sources](../../../../../../worlds/fjord/inputs/lunar.json). The contributors used OpenAI GPT-6.3-astra in Codex through T3 Code to adjust the existing camera for the flight over the water. Antigravity Gemini Neon High provided visual critique. No new source artwork was used.

The player and spacing example used source revision `52ee9945d8e6af7ae0803175f0355038a4abfd53`. The panel comparison used `416874a02a17bc9b99d2fcb53b7e1d3b6aa3e301`. Rechecking those pictures with `2469e1404295ec50e2bf2a0515e89a759d485df5` gave the same table. [Checksums](SHA256SUMS) cover the four films and three surveys. The player and pack had the following SHA-256 digests.

```text
84f45167719de01554858386320368eb7b21081516ba6154681f178be6e6ead3  fjord
7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a  Fjord.pack
```
