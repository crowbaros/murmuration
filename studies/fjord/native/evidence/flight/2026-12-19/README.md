# A turn over the ridge · 19 December 2026

Follow [the moving camera](turn.mp4) or [watch from shore](shore.mp4). Around 00:07 a gap opens between the birds rising over the snow and the ones following the dark edge of the mountain. At 00:18 look for birds from both flights passing through the same patch of sky.

Both clips show the same 2,048 steering birds in clearing weather with spectacles off. Other ordinary traffic still crosses the inlet. These silent SDR clips are offline Vulkan renders. The camera is fixed in the second clip.

## Record the turn

Use the [native build](../../../../../../engine/README.md#build) beside the pack identified by the `Fjord.pack` digest in the [18 December record](../../pair/2026-12-18.json). Start at the same opening and trim the first seven seconds in FFmpeg. Starting the player seven seconds later would also restart the flock.

```sh
./fjord record --size 1920x1080 --fps 30 --frames 840 \
  --moment 383600 --flock 2048 --weather clearing --seed 9801 --natural \
  | ffmpeg -f rawvideo -pixel_format rgba -video_size 1920x1080 -framerate 30 -i - \
    -ss 7 -t 21 -c:v libx264 -threads 6 -crf 20 -preset slow \
    -filter:v 'scale=960:540:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709' \
    -movflags faststart -map_metadata -1 turn.mp4
```

For `shore.mp4`, add `--locked` to the player command, change the output name and use `-crf 18` to preserve the smaller silhouettes. FFmpeg 9.1 and x264 0.165.3222 encoded both 630-frame review copies. Different builds can produce different bytes. [Checksums](SHA256SUMS) identify the two files and the survey.

## When the birds leave the frame

For a separate [ordinary evening](../../../../../../engine/README.md#an-ordinary-evening), the Vulkan trajectory survey sampled a moving 1920 × 1080 view once per second for twenty minutes, including both endpoints. The [counts](framing.csv) cover only the steering birds. All 2,048 centres were in frame at 313 of the 1,201 samples. The entire bank left the frame on 18 occasions and returned each time. The longest absence was 33 consecutive samples, from 08:42 through 09:14.

The survey counts projected centres before terrain, opacity and overlap. It cannot establish how many birds a viewer saw, playback speed or physical display timing. To repeat it with `jq`, run the following beside the same pack.

```sh
{
  echo 'second,centres'
  ./fjord track --size 1920x1080 --fps 1 --frames 1201 \
    --moment 165900 --seed 9801 --flock 2048 --natural \
    | jq -r '.frame as $s | .bands[] | select(.kind == 9) | [$s, .centres] | @csv'
} > framing.csv
```

## Credits

*The Fjord · A turn over the ridge*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [Fjord credits](../../../../../../engine/README.md#credits), [landscape inputs](../../../../../../worlds/fjord/inputs/files.json) and [lunar sources](../../../../../../worlds/fjord/inputs/lunar.json) apply. The contributors used OpenAI GPT-6.3-astra in Codex through T3 Code to adapt the existing flight model and wing shader for a travelling turn, a split in rising air and a glide on the descent. No new source artwork was used.
