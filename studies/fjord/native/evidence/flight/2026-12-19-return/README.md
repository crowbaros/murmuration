# Back over the headland · 19 December 2026

Start [on the shore](west.mp4). Follow the thin line of birds above the main flock as the wave rolls over. Then try the same turn [with the moving camera](headland.mp4).

| Flight | Camera on the shore | Moving camera | What to follow |
| --- | --- | --- | --- |
| Headland · 8,192 birds | [13 seconds](west.mp4) | [13 seconds](headland.mp4) | At 00:07 the first birds turn west above the rest. |
| The split · 2,048 birds | [28 seconds](shore.mp4) | [28 seconds](turn.mp4) | At 00:11 follow the lower stream along the ridge. Watch for the two streams meeting again around 00:22. |
| The Great Crow · 2,048 steering birds and an approaching formation | [16 seconds](great-shore.mp4) | [16 seconds](great.mp4) | Around 00:07 the first birds from the right meet the rising flock. At 00:15 look under the brow. |

The first two flights have spectacles switched off. The last calls for The Great Crow at blue hour. All six are silent, offline SDR recordings from the [native Vulkan player](../../../../../../engine/README.md#a-steering-flock). The [live trials](../../../../trial/2026-12-19/README.md) measure playback separately. The [earlier study](../2026-12-19/README.md) preserves the first travelling turn.

## Record the flights

Use the [native build](../../../../../../engine/README.md#build) with the pack identified in the [18 December record](../../pair/2026-12-18.json). Set `PLAYER` and `PACK` to the executable and pack. Start from launch and trim in FFmpeg. Moving the inlet clock forward would restart the flock at a different time of day.

```bash
record_flight() {
  local name=$1 skip=$2 seconds=$3 crf=$4
  shift 4
  "$PLAYER" record --pack "$PACK" --size 1920x1080 --fps 30 \
    --frames "$(((skip + seconds) * 30))" "$@" \
    | ffmpeg -f rawvideo -pixel_format rgba -video_size 1920x1080 -framerate 30 -i - \
      -ss "$skip" -t "$seconds" -c:v libx264 -threads 6 -crf "$crf" -preset slow \
      -filter:v 'scale=960:540:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709' \
      -movflags faststart -map_metadata -1 "$name.mp4"
}
westward=(--moment 383741 --flock 8192 --weather clearing --seed 1 --natural)
eastward=(--moment 383600 --flock 2048 --weather clearing --seed 9801 --natural)
crow=(--moment 691 --cue great --seed 9801 --at -14.4 --flock 2048)
record_flight west       24 13 19 "${westward[@]}" --locked
record_flight headland   24 13 21 "${westward[@]}"
record_flight shore       4 28 18 "${eastward[@]}" --locked
record_flight turn        4 28 20 "${eastward[@]}"
record_flight great-shore 9 16 18 "${crow[@]}" --locked
record_flight great       9 16 20 "${crow[@]}"
```

The review copies use FFmpeg 9.1 and x264 0.165.3222. Each fixed camera uses a lower CRF to preserve the small moving silhouettes. Builds and encoders can produce different bytes. [Checksums](SHA256SUMS) identify the films and survey files.

### The crest at full size

For the longer 4K take, start at launch and keep seconds 13 through 41. The crest comes at 00:19.5 in this cut. At 00:02.5 watch the birds disappear behind the spruce tips. At the crest, follow the trailing birds on the left over several frames. Seen end on, some wings briefly look like short straight bars. The strokes fall at different times.

```bash
record_headland() {
  local name=$1
  shift
  "$PLAYER" record --pack "$PACK" --size 3840x2160 --fps 60 --frames 2460 \
    "${westward[@]}" "$@" \
    | ffmpeg -f rawvideo -pixel_format rgba -video_size 3840x2160 -framerate 60 -i - \
      -ss 13 -t 28 -c:v libx264 -threads 6 -crf 15 -preset fast \
      -filter:v 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709' \
      -movflags faststart -map_metadata -1 "$name.mp4"
}
record_headland HeadlandShore --locked
record_headland Headland
```

Keep these full-size recordings out of Git. The same [credits](#credits) apply.

## Following a crow

[Inspect one wingbeat](../../../../../../engine/tests/steering.py) by recording a single crow against the clearing sky and subtracting the view without it. The test follows the outer feathers behind the wrist on both strokes. It also compares flight paths at three frame rates, follows returning birds across a display join and checks that five formation peaks match the same views with the steering bank switched off.

In the 1,920 × 1,080 test, five of the tracked birds crossed the join at column 817 and returned within 28 seconds. At shared instants the sampled paths agreed at 1, 30 and 60 fps. The rendered four columns around the join matched the single view exactly in the test frame.

The [spacing survey](spacing.csv) follows each steering bird between consecutive 60 Hz poses. It finds the smallest distance between any two centres over the whole interval, including passes between tick boundaries. It sorts swept intervals along one axis and tests possible pairs independently of the steering grid. The two bird IDs, tick and fraction identify the closest pass. Heights, distance from the centre of the inlet and grid occupancy come from completed ticks.

The ten runs include four flock sizes with both opening directions, a 46-second flight over the headland and twenty minutes with 2,048 birds. The smallest gap was 1.222 m between birds 4657 and 3936 at 39.749 seconds in the headland flight. The closest pass over the full twenty minutes was 1.224 m. The busiest grid bucket across all ten runs contained 23 birds.

This is a centre-to-centre measurement. It cannot establish clearance between wingtips, distance from the terrain or gaps to the authored birds. Repeat it in the [native crate](../../../../../../engine/README.md) with the same pack.

```sh
cargo test --locked --release --example spacing
cargo run --locked --release --example spacing -- "$PACK" > spacing.csv
```

## The meeting over the water

The approaching leaders keep their depth and bend towards the steering birds. The steering flock continues on its course while it fades in groups. The [visibility counts](great.csv) cover the whole bank once per second. Ten seconds before the peak all 2,048 are still fully visible in the simulation. At seven seconds before the peak, 407 birds are still solid, 411 are fading and 1,230 have disappeared. The entire bank stays out of sight within four seconds of the peak. On the way out the leaders return first.

## Twenty minutes

The [evening survey](framing.csv) samples a moving 1920 × 1080 view every second for twenty minutes, including both endpoints. The ordinary visit follows the schedule. The natural visit disables spectacles. Both start from the same inlet time and a fresh flock.

| Visit | All 2,048 in frame | None in frame | Runs with none in frame | Longest such run | Mean count |
| --- | ---: | ---: | ---: | ---: | ---: |
| With spectacles | 261 | 235 | 17 | 08:42–09:30 | 1,140 |
| Without spectacles | 236 | 235 | 17 | 08:42–09:30 | 1,059 |

The first two counts are numbers of samples. The longest run gives the first and last empty sample, in minutes and seconds. The scheduled visit ends as the birds leave the frame. Its final run of empty samples includes only the endpoint at 20:00.

Each centre counts before the effects of terrain, overlap or partial opacity. During a complete hold the player omits the bank. Those rows report zero projected centres and 2,048 hidden birds. An empty count for the steering flock can still leave other birds in the frame.

To watch the evening, start the [player](../../../../../../engine/README.md#watch) with `watch --moment 165900 --seed 9801 --flock 2048`. Add `--natural` for the second visit or `--locked` for the view from shore. To record the full twenty minutes from launch, use `record --size 1920x1080 --fps 30 --frames 36000` in place of `watch` and pipe the raw frames to FFmpeg as above. Leave out the trim and resize to retain the full view.

Repeat both surveys beside the same pack using `jq`. For the count at The Great Crow, the directed visit starts 18 seconds before the peak. The film starts its simulation six seconds earlier, so individual birds can yield in a different order.

```bash
survey_flight() {
  "$PLAYER" track --pack "$PACK" --size 1920x1080 --seed 9801 --flock 2048 --fps 1 "$@" \
    | jq -r '.frame as $s | ([.bands[] | select(.kind == 9)][0]) as $b |
        [$s, ($b.centres // 0), ($b.visibility.full // 0),
         ($b.visibility.partial // 0), ($b.visibility.hidden // 2048)] | @csv'
}
survey_flight --moment 165900 --frames 1201 --natural > natural.csv
survey_flight --moment 165900 --frames 1201 > ordinary.csv
{
  echo second,natural_centres,ordinary_centres,ordinary_full,ordinary_partial,ordinary_hidden
  paste -d , <(cut -d, -f1,2 natural.csv) <(cut -d, -f2- ordinary.csv)
} > framing.csv
{
  echo from_peak_s,full,partial,hidden
  survey_flight --moment 691 --frames 37 --cue great --at -8.4 \
    | awk -F, '{print $1 - 18 "," $3 "," $4 "," $5}'
} > great.csv
```

## Credits

*The Fjord · Back over the headland*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits), [landscape inputs](../../../../../../worlds/fjord/inputs/files.json) and [lunar sources](../../../../../../worlds/fjord/inputs/lunar.json). The contributors used OpenAI GPT-6.3-astra in Codex through T3 Code to adapt the existing steering model, wind, wing motion and approach to The Great Crow. Antigravity Gemini Neon High provided visual critique. No new source artwork was used.

The native source revision was `4e1c1ced9f7de98d0e10b002d2085f85c512270c`. The player and pack had the following SHA-256 digests.

```text
95f0e00f603f8062bdbd605e902fd87d53dd65ff7d160587c0b37ef1247e7a3e  fjord
7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a  Fjord.pack
```
