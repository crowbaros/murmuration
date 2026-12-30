# The turn across two screens · 20 December 2026 UTC

Start with [The split](split.mp4). At 00:03, look for one bird skimming the water below the rising flock. At 00:15, two streams meet above the gap in the hills. Watch the same moment [from shore](split-shore.mp4).

| Steering birds | Moving camera | Fixed camera | Where to look |
| --- | --- | --- | --- |
| 2,048 | [The split](split.mp4) | [From shore](split-shore.mp4) | At 00:03 follow the low bird. At 00:15 watch the flock against the darker mountain on the right. |
| 8,192 | [Headland](turn.mp4) | [From shore](shore.mp4) | At 00:07.5 a thin stream turns west above the crest. The flock folds back across the centre of the picture. |

These are silent offline Vulkan recordings with spectacles off. The [native player](../../../../../../engine/README.md#a-steering-flock) drew two adjacent 3840 × 2160 views of one sky. Each review copy shows the entire panorama at 1536 × 432. The split covers 00:12–00:30 after launch and Headland covers 00:25–00:38. Both start later than the [single-screen excerpts](../2026-12-19-return/README.md).

The moving view of The split keeps the trees against the left edge and leaves room for a second flock over the far slope. Headland puts the densest part of the turn directly across the join. A physical bezel could obscure part of the crest.

## At the join

The [per-frame measurements](moving.csv.xz) follow the [three flights](../2026-12-19-return/README.md) from launch with both cameras. For each frame we compared a single 7680 × 2160 render with the tiled picture before scaling or video compression. The comparison covers 64 columns on either side of the join. The inner eight on each side make up the edge.

| Flight | Camera | Frames | Peak in 128 columns | Peak at edge | Edge pixels above 5 |
| --- | --- | ---: | ---: | ---: | ---: |
| Headland | Moving | 840 | 2 | 1 | 0 |
| Headland | Fixed | 840 | 1 | 1 | 0 |
| The split | Moving | 840 | 5 | 5 | 0 |
| The split | Fixed | 840 | 5 | 1 | 0 |
| The Great Crow | Moving | 2,160 | 9 | 3 | 0 |
| The Great Crow | Fixed | 2,160 | 8 | 5 | 0 |

Each pixel contributes the largest absolute difference in its red, green or blue channel, out of 255. The last column counts edge pixels above five levels. The table covers the full flights after the lead-ins, including the parts outside the excerpts.

In 7,444 of the 7,680 flight frames, the edge matched exactly. Across 265,420,800 edge pixels, the largest difference was 5 levels. Including the lead-ins brings the comparison to 8,700 frames. One edge pixel differed by more than five levels, with a difference of 9 on frame 114 of the moving headland flight, 3.8 seconds after launch.

A second run reproduced all 7,680 rows of flight measurements. Mean differences changed slightly on five frames of the moving Headland lead-in (71, 79, 83, 87 and 91). The peaks and counts stayed the same.

The excerpts of The split use frames 360–899, and the two Headland films use frames 750–1,139. The crest is frame 975. Across the four excerpts, the largest difference at the edge was 1 out of 255.

The [still comparison](../2026-12-20/README.md#across-displays) also covers gaps, portrait, triple 4K and stacked screens. Offline comparisons use a common time. The [live trial](../../../../trial/README.md#measure-the-filmed-flights) measures when the compositor shows each picture. Neither method can measure physical bezels or scanout.

## The first fifteen seconds

The [opening survey](openings.csv) checks the [first glance](../../../../../../VISION.md#three-ways-in) on a single 1920 × 1080 screen. We started the same 2,048 steering birds at 48 different moments, spaced 1,799 world seconds apart. Each start used seed 9801 and no saved weather. We counted centres once a second from launch through 00:15.

| View | Some steering birds at launch | Some by 00:15 | All 2,048 at least once |
| --- | ---: | ---: | ---: |
| Scheduled · moving | 42 | 44 | 37 |
| Without spectacles · moving | 42 | 44 | 37 |
| Without spectacles · shore | 48 | 48 | 48 |
| Gentle | 48 | 48 | 48 |

In the two fixed views, all 2,048 centres stayed inside the picture at every sample. Gentle motion advances the inlet at 48% of normal speed. The moving camera can be watching something else when the flight starts. At moment 246855, another flock crosses the trees. At 250453, a single centre from another flock appears at launch, then the camera brings the waterfall into view.

The survey measures framing before occlusion. It cannot tell how clearly birds stand out against a dark slope, and it omits individual close birds outside the flock system. `first_live` and `first_100` give the first second with at least one or at least 100 steering centres in the picture. `first_any` includes centres from other flocks. A value of −1 means that no sample met the condition.

## Repeat the comparison

Set `PLAYER` and `PACK` to the [native build and pack](../../../../../../engine/README.md#build). Follow [the panel instructions](../../../../trial/README.md#follow-a-turn-across-displays) with `--motion` to write the CSV. Frame 0 is the launch. The `in_film` column selects 28 seconds each for Headland and The split, and 72 seconds for The Great Crow.

To record the four excerpts, run these commands in an empty directory. Keep the 3840 × 1080 masters outside Git. The flock starts steering 120 frames before The split and 390 before Headland.

```bash
set -eo pipefail
panels=(--pack "$PACK" --size 7680x2160 --fps 30 --weather clearing --natural
  --portrait-area 3840x2160+0+0 --panels 3840x2160+0+0,3840x2160+3840+0)
record_panorama() {
  local name=$1
  shift
  "$PLAYER" record "${panels[@]}" "${flight[@]}" "$@" \
    | ffmpeg -f rawvideo -pixel_format rgba -video_size 7680x2160 -framerate 30 -i - \
      -filter:v "trim=start_frame=$lead,setpts=PTS-STARTPTS,scale=3840:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709" \
      -c:v libx264 -preset fast -crf 14 -threads 6 -movflags faststart -map_metadata -1 "$name-wide.mp4"
  ffmpeg -ss "$start" -threads 4 -i "$name-wide.mp4" -t "$length" -c:v libx264 -crf 19 -threads 6 -preset slow \
    -filter:v 'scale=1536:432:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709' \
    -movflags faststart -map_metadata -1 "$name.mp4"
}

flight=(--frames 960 --moment 383600 --seed 9801 --flock 2048)
lead=120 start=8 length=18
record_panorama split
record_panorama split-shore --locked

flight=(--frames 1230 --moment 383741 --seed 1 --flock 8192)
lead=390 start=12 length=13
record_panorama turn
record_panorama shore --locked
```

The review copies use FFmpeg 9.1 and x264 0.165.3222. A fresh run of these commands on the same system reproduced all four masters and four excerpts byte for byte. Other drivers and encoders can give different results.

To repeat the opening survey, run the following in the same shell with Python 3.

```bash
python3 - "$PLAYER" "$PACK" > openings.csv <<'PY'
import csv, json, subprocess, sys

player, pack = sys.argv[1:]
modes = {"evening": [], "open": ["--natural"],
         "shore": ["--locked", "--natural"], "gentle": ["--gentle"]}
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["moment", "mode", "initial", "min_live", "max_live", "max_all",
              "first_live", "first_100", "first_any"])

def first(counts, minimum):
    return next((i for i, n in enumerate(counts) if n >= minimum), -1)

for mode, flags in modes.items():
    for i in range(48):
        moment = 165900 + i * 1799
        args = [player, "track", "--pack", pack, "--moment", str(moment),
                "--size", "1920x1080", "--seed", "9801", "--flock", "2048",
                "--fps", "1", "--frames", "16", *flags]
        rows = list(map(json.loads, subprocess.check_output(args).splitlines()))
        assert [r["frame"] for r in rows] == list(range(16))
        live = [sum(b["centres"] for b in r["bands"] if b["kind"] == 9) for r in rows]
        total = [r["centres"] for r in rows]
        out.writerow([moment, mode, live[0], min(live), max(live), max(total),
                      first(live, 1), first(live, 100), first(total, 1)])
PY
```

## Credits

*The Fjord · The turn across two screens*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits), [landscape inputs](../../../../../../worlds/fjord/inputs/files.json) and [lunar sources](../../../../../../worlds/fjord/inputs/lunar.json). The contributors used OpenAI GPT-6.3-astra in Codex through T3 Code to stage the existing flight across two views and compare the edges. Antigravity Gemini Neon High reviewed the compositions. No new artwork inputs were used.

The player and pack match [the moonlit turn](../2026-12-20/README.md#credits). The comparison used revision `da1c5d6c2716288c962677b9e3db1c9d9fc290dc`. [Checksums](SHA256SUMS) cover the films and both tables.
