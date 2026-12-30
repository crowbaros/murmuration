# At the waterfall · 20 December 2026 UTC

[Watch the birds drop to the water](waterfall.mp4). The near crows climb into the light while the low flock crosses the waterfall. Look just below the spray for the reflection breaking up in the ripples. [Stay on shore](waterfall-shore.mp4) to see both streams together.

Open [Flight over the fjord](../index.html) from a local checkout. Choose **The low turn** at 01:27, then press **C** to change cameras or **A** for the panorama. Press **J** to mark the join. The viewer counts from launch. A standalone MP4 starts its own clock at the cut.

| Flight | From launch | Moving camera | Fixed camera | Where to look in the MP4 |
| --- | --- | --- | --- | --- |
| Waterfall | 01:12–01:36 | [Over the inlet](waterfall.mp4) | [From shore](waterfall-shore.mp4) | At 00:10 the lower flock reaches the falls. Five seconds later the tail is still crossing. |
| Waterfall on two screens | 01:12–01:36 | [Panorama](wide.mp4) | [From shore](wide-shore.mp4) | Follow the near birds across the middle as the far bank turns. |
| Gathering | 10:31–10:47 | [The arch](gathering.mp4) | [From shore](gathering-shore.mp4) | At 00:07 the high flock spans the pass. Look for the smaller turn below. |
| The ledge | 02:00–02:28 | [The Witness](ledge.mp4) | [From shore](ledge-shore.mp4) | Watch the feathers above the legs at 00:05 and 00:15. At 00:24 the crow leaves the rock. From shore the flock remains in view. |
| Climb | 00:52–01:19 | [Above the cloud](climb.mp4) | [From shore](climb-shore.mp4) | At 00:12 compare the strokes of the nearest birds against the Moon with the two bends of the flock in the pass. |
| Overlook | 00:47–02:02 | [The descent](overlook.mp4) | [From shore](overlook-shore.mp4) | At 00:05 the flock crosses the Moon. At 01:06 five nearer crows glide over the ridge. |

These are silent offline Vulkan recordings. All twelve start with 2,048 steering birds, seed 9801 and spectacles off. More distant flocks and individual close birds have their own paths. The moving view can visit the Witness on the rock. The fixed view stays at the inlet. In gentle mode the camera also stays at the inlet and the world moves at 48% speed.

## Let the flight continue

Run the [native player](../../../../../../engine/README.md) with the same pack. The first command leads into Waterfall, The ledge and Gathering. The other two start Climb and Overlook. Use **C** to stay on shore or add `--locked` at launch. Use `--span` for a continuous view across displays.

```sh
"$PLAYER" watch --pack "$PACK" --moment 383600 --weather clearing --seed 9801 --flock 2048 --natural
"$PLAYER" watch --pack "$PACK" --moment 165540 --seed 9801 --flock 2048 --natural
"$PLAYER" watch --pack "$PACK" --moment 165900 --seed 9801 --flock 2048 --natural
```

The same [gust](../../../../../../ARCHITECTURE.md) reaches the flock, the mist and the lake. The water falling over the ravine responds later at the foot than at the lip. The closest birds can keep beating or coast for a few strokes as their neighbours climb. The [art direction](../../../../../../ART_DIRECTION.md) describes the view from the ledge and the light on the folded wing.

## What stays in frame

The [projection survey](framing.csv) follows the first and third launches for twenty minutes, with both cameras. It includes one sample at each whole second from 0 through 1,200. Each row gives the number of projected steering centres inside a single 1920 × 1080 frame, then the totals across all bands in the same order.

| Launch and camera | All 2,048 in frame | None in frame | Mean steering count | Longest run with none |
| --- | ---: | ---: | ---: | --- |
| Clearing · moving | 491 | 95 | 1,459.8 | 05:59–06:24 |
| Clearing · shore | 862 | 1 | 1,924.7 | 03:04 |
| Moonlight · moving | 319 | 188 | 1,240.3 | 09:38–10:29 |
| Moonlight · shore | 834 | 2 | 1,905.0 | 03:04–03:05 |

All four views include the full steering flock at 01:22. Eight seconds later the moving view of the falls still includes 1,990 steering centres. In Moonlight the moving camera follows the Moon. From 09:38 through 10:19 there are 42 consecutive samples with no flock centres at all. At 10:03 the shore view has 1,601 steering centres. Both fixed views include some flock centres in every sample.

At 10:38 in Clearing, 102,074 centres project inside the moving view. Three distant [bands](../../../../../../worlds/fjord/source/river/gathering.mjs) contribute 37,000, 32,000 and 31,000. They follow authored paths. The smaller flock underneath accounts for 2,048 steering birds. The other 26 centres belong to passing groups. This moment does not demonstrate 100,000 independent steering solves.

These counts are projections before occlusion. They include birds behind ridges, overlapping birds and birds that have faded. They exclude individual close passes, the Witness and reflections. The last sample is the boundary at the end of twenty minutes.

The [later player](../../pair/2026-12-20-waterfall.json) includes the [storm changes](../2026-12-20-squall/README.md). Repeating all four projection surveys with it produced identical tracks at all 4,804 sampled instants. This comparison covers the samples, leaving the motion between them untested.

## Close passes

The [inlet runs](inlets.csv) check eight 40-second departures, a 46-second turn over the headland and twenty minutes of the moonlit flight. Two more [twenty-minute runs](dense.csv) use 8,192 steering birds. The three longer runs gave these minima.

| Launch | Steering birds | Nearest centres | Time from launch | Bird IDs | Lowest sampled centre |
| --- | ---: | ---: | --- | --- | ---: |
| Inlet wind · seed 9801 | 2,048 | 1.13162 m | 12:23.000 | 922 and 622 | 6.645 m |
| Clearing over the headland · seed 1 | 8,192 | 0.84787 m | 08:19.017 | 2827 and 1492 | 5.537 m |
| Inlet wind · seed 9801 | 8,192 | 0.91501 m | 11:29.832 | 2433 and 1060 | 4.912 m |

The [spacing example](../../../../../../engine/examples/spacing.rs) checks the line between consecutive steering poses at 60 steps per second, independently of the neighbour search. The nearest approach is at `(tick + fraction) / 60` seconds. Height is world Z after each step. Neither measure establishes wingtip clearance, clearance above terrain or separation from other flocks.

The twelve runs cover 1,423,499,264 individual poses including launch. The last column hashes each bird’s three position coordinates, three velocity components and wing phase in identity order at every step. These CPU runs measure spacing and repeatability. See the [measurement plan](../../../../../../PERFORMANCE.md) for the separate playback criteria.

## Across displays

The [first layout comparison](joins.csv) follows twelve moments from the three launches. It includes the perch at 02:15 and departure at 02:24, the glide at 01:53 and the climb at 01:33. It pairs a whole frame with separately drawn panels for both cameras on dual and triple 4K, a pair with a gap, stacked displays and a landscape display beside a portrait panel.

The [late comparison](gathering.csv) samples the same evening at 10:31, 10:38 and 10:45. It keeps the full flight from launch.

Across all 150 pairs of offline renders, 0 of the 8,962,560 edge pixels differed by more than five levels in any colour channel. The largest edge difference was 2 out of 255. Across all 2,598,912,000 covered pixels, 17 differed by more than five levels. The largest difference was 15. A second comparison of the saved pictures reproduced both tables byte for byte.

The comparison checks black gaps and the eight pixels inside each join. These are simulated layouts. The test cannot measure physical bezels, monitor colour or simultaneous presentation. [Repeat the twelve moments](../../../../trial/README.md#follow-a-turn-across-displays) with the same `--take waterfall --take overlook --take climb` selection for the capture and the second check. Repeat in a fresh directory with only `--take clearing` for the late comparison.

## Repeat the recordings

Build the [native player and pack](../../../../../../engine/README.md) and set `PLAYER` and `PACK` to their absolute paths. Use Bash in an empty directory. The clips begin at the timestamps above and end before the final timestamp. The player draws every frame up to the cut. Using `--at` would give the steering flock a new start. Keep the largest recordings outside Git.

```bash
set -euo pipefail
: "${PLAYER:?Set PLAYER}" "${PACK:?Set PACK}"
record_cut() {
  local name=$1 first=$2 end=$3 moment=$4
  shift 4
  local source=1920x1080 width=960 height=540 crf=20
  local -a view=()
  if [[ $name == wide* ]]; then
    source=3840x1080 width=1536 height=432 crf=21
    view=(--portrait-area 1920x1080+0+0 --panels '1920x1080+0+0,1920x1080+1920+0')
  fi
  local filter="trim=start_frame=$((30*first)),setpts=PTS-STARTPTS"
  filter+=",scale=$width:$height:flags=lanczos:out_color_matrix=bt709:out_range=tv"
  filter+=",format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709"
  "$PLAYER" record --pack "$PACK" --size "$source" --moment "$moment" --seed 9801 \
    --natural --flock 2048 --fps 30 --frames "$((30*end))" "${view[@]}" "$@" |
    ffmpeg -nostdin -loglevel error -f rawvideo -pixel_format rgba -video_size "$source" \
      -framerate 30 -i - -filter_threads 2 -vf "$filter" -c:v libx264 -threads 6 \
      -preset slow -crf "$crf" -map_metadata -1 -movflags faststart -n "$name.mp4"
}
for camera in moving shore; do
  suffix='' flags=()
  if [[ $camera == shore ]]; then suffix=-shore; flags=(--locked); fi
  record_cut "waterfall$suffix" 72 96 383600 --weather clearing "${flags[@]}"
  record_cut "ledge$suffix" 120 148 383600 --weather clearing "${flags[@]}"
  record_cut "climb$suffix" 52 79 165540 "${flags[@]}"
  record_cut "overlook$suffix" 47 122 165900 "${flags[@]}"
  record_cut "wide$suffix" 72 96 383600 --weather clearing "${flags[@]}"
done
```

Gathering uses every other frame of a separate 3840 × 2160 recording at 60 fps. It takes the entire approach to the late turn to bring the same birds into frame.

```bash
for camera in moving shore; do
  suffix='' flags=()
  if [[ $camera == shore ]]; then suffix=-shore; flags=(--locked); fi
  filter="trim=start_frame=37860:end_frame=38820,setpts=PTS-STARTPTS,framestep=2"
  filter+=",scale=960:540:flags=lanczos:out_color_matrix=bt709:out_range=tv"
  filter+=",format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709"
  "$PLAYER" record --pack "$PACK" --size 3840x2160 --fps 60 --frames 40080 \
    --moment 383600 --weather clearing --seed 9801 --natural --flock 2048 "${flags[@]}" |
    ffmpeg -nostdin -loglevel error -f rawvideo -pixel_format rgba \
      -video_size 3840x2160 -framerate 60 -i - -filter_threads 3 \
      -vf "$filter" -r 30 -c:v libx264 -threads 5 -crf 21 -preset slow \
      -map_metadata -1 -movflags faststart -n "gathering$suffix.mp4"
done
```

All twelve copies are SDR H.264 at 30 fps with BT.709 colour. The two panoramas show two 1920 × 1080 panels side by side, reduced to 1536 × 432. The other clips are 960 × 540. These exports used FFmpeg 9.1 and x264 core 165 revision 3222. Different machines or encoders can change the bytes.

## Repeat the counts

Run the four projection surveys in the same directory. The temporary JSON lines include sampled paths. The CSV retains the counts for each second.

```bash
track_flock() {
  local name=$1
  shift
  "$PLAYER" track --pack "$PACK" --size 1920x1080 --seed 9801 --flock 2048 \
    --natural --fps 1 --frames 1201 "$@" > "$name.jsonl"
}
track_flock clearing-moving --moment 383600 --weather clearing
track_flock clearing-shore --moment 383600 --weather clearing --locked
track_flock moon-moving --moment 165900
track_flock moon-shore --moment 165900 --locked
python3 - > framing.csv <<'PY'
import csv, json, sys
from pathlib import Path

takes = ["clearing-moving", "clearing-shore", "moon-moving", "moon-shore"]
def read(name):
    result = []
    with Path(name + ".jsonl").open() as frames:
        for i, line in enumerate(frames):
            frame = json.loads(line)
            assert frame["frame"] == i
            steer = sum(b["centres"] for b in frame["bands"] if b["kind"] == 9)
            result.append((steer, frame["centres"]))
    assert len(result) == 1201
    return result

tracks = [read(name) for name in takes]
csvout = csv.writer(sys.stdout, lineterminator="\n")
csvout.writerow(["second"] + [name.replace("-", "_") + suffix
                              for suffix in ("_centres", "_all_centres") for name in takes])
for second in range(1201):
    csvout.writerow([second] + [t[second][column] for column in (0, 1) for t in tracks])
PY
```

From the [native crate](../../../../../../engine/README.md), use a clean output directory in `RUN` for the two spacing files.

```bash
cargo test --release --locked --example spacing
cargo run --release --locked --example spacing -- "$PACK" --poses > "$RUN/inlets.csv"
cargo run --release --locked --example spacing -- "$PACK" --poses --dense > "$RUN/dense.csv"
```

## Credits

*The Fjord · At the waterfall* by the Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits), [production notes](../../../../../../art/PROVENANCE.md), [landscape inputs](../../../../../../worlds/fjord/inputs/files.json) and [lunar sources](../../../../../../worlds/fjord/inputs/lunar.json). Third-party works retain their own terms.

The contributors adapted the existing Fjord and One Beat sources for the steering flock, wind, water, fog, wing motion, light and the resting Witness. OpenAI GPT-6.3-astra in Codex through T3 Code assisted with implementation, composition and review. Antigravity Gemini Neon High provided visual critique. All frames came from the native renderer.

The player, pack build and spacing example used source revision `c8545f4f4724eac6546e9d7e886fc9ffb3f05cd9`. The first layout comparison used `96fac3256f707909b36e3c3ae424f05afa80c11d` and the late comparison used `46123ec428bdd8c92c247dce2b8cf5da2063c84c`. [Checksums](SHA256SUMS) cover the twelve MP4s and five CSVs.

```text
975bab3e0e3980bf9cd80c0bf0a22fde1aa90f9e6dfd6112ecceb1818a342e5c  fjord
7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a  Fjord.pack
```
