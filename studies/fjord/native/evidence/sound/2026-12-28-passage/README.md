# Wings in the rain · 28 December 2026 UTC

Watch [The Passage](Moving.mp4) or [stay on shore](Shore.mp4). When the light breaks through the flock, listen for one wingbeat above the water. The two eight-second films open with the **Flight** track in an ordinary video player.

## Choose what to hear

The [comparison viewer](../../../../trial/README.md#listen-to-the-passage) starts paused and silent. From the repository root with ffprobe and mpv with Lua support, run

```sh
python3 -BS studies/fjord/trial/review_selections.py --passage
```

Press **M**, then **Space**. **C** changes the camera and the listener together. Try **5** for wings alone, **R** to go back to the start and **1** to bring the wind and water back. The first part of the wings track is quiet. Keep the volume where it was for the full mix.

| Key | Track | Water | Wind | Wings |
| --- | --- | ---: | ---: | ---: |
| 1 | Flight | 30% | 30% | 100% |
| 2 | Shore | 100% | 40% | 30% |
| 3 | Water | 100% | 0% | 0% |
| 4 | Wind | 0% | 100% | 0% |
| 5 | Wings | 0% | 0% | 100% |

Press **P**. The picture stops at `0:08:18` in the flight, 3.6 seconds into the film. In both views this is the loudest frame of the isolated wings by RMS. Press **I** for the time, camera and sound. Step with comma and period. **M** switches sound off again.

Open the [moving](Moving.json) or [fixed](Shore.json) scene in [Studio](../../../../../../studio/README.md#add-sound-to-one-clip) to record from `0:05:00`. Choose eight seconds and a mix. The files share Blue hour at second 691, Rain, seed 9801, 2,048 steering birds and The Passage. Neither file can turn sound on.

## What changed with the camera

The water and wind matched between views, sample for sample. The [listener](../../../../../../engine/src/audio/synth.rs) follows the strongest nearby downstroke. The moving view had nonzero wing sound in 161 of 240 frames. The fixed camera had it in 190. The two full mixes differ between views too. In each case, adding the three isolated layers at the listed levels reproduced the original mix to within two units in signed 16-bit PCM.

The [standalone](../../pair/2026-12-28-sound.json) and [Void](../../pair/2026-12-28-sound-void.json) builds made identical Flight MP4s for each camera on the same Linux host. [Void file checksums](../../pair/2026-12-28-sound-void.sha256) cover the staged build. Each [native recording](../../../../../../engine/README.md#record-the-sound-of-the-fjord) used one audio choice or silence. Each viewing copy combines the picture from Flight with the five original AAC tracks for that camera.

- [Native takes](tracks.csv) give the full-size file, video, audio, scene and input digests. A test wrapper hashed the raw RGBA frames entering FFmpeg and read the anonymous PCM input without moving its file position. Video and audio stream hashes use H.264 Annex B and AAC in ADTS. The decoded sample hashes use little-endian signed 16-bit stereo.
- [Levels](levels.csv) use both channels together for RMS and the largest absolute sample in either for peak, relative to 32,768. A blank means zero. Every picture covers 1,600 stereo samples at 48 kHz. Each eight-second track decoded to 384,000 stereo samples. Cross-correlation with its input peaked at zero sample offset over the whole clip and in each active second.
- [Viewing copies](viewing.csv) compare decoded luma with the full-size Flight recordings scaled to 768 × 432 using Lanczos. The lowest frame PSNR was 34.46 dB moving and 34.86 dB from shore, using a peak of 255. The five audio streams in each copy match the native streams byte for byte.

These were offline recordings. The [viewer check](../../../../trial/check_selections.py) used software decoding and null outputs. No speakers, physical display timing or device latency were tested.

## Five different input frames

The silent recordings and the Flight mixes matched on every raw picture in both cameras. See the [moving](Moving.csv) and [shore](Shore.csv) digests. Frame numbers start at zero. The first moving [Water](Water.csv) take differed at 227 through 230. The first moving [Wings](Wings.csv) take differed at 239. We kept hashes for the exceptional inputs, so the original pixel differences are unknown.

Wings still produced identical H.264 video. In [Water](water-luma.csv), the decoded luma differed from frame 226 to the end. The lowest PSNR was 40.71 dB. Video compression can change neighbouring pictures. [Six repeat takes](repeats.csv), including two each of Water and Wings, matched all 240 reference inputs and the complete video stream. The cause remains open. A separate [earlier comparison](../../flight/2026-12-28-guide/README.md) also found differences on repeat renders.

Run these checks in this directory with Python 3.11+, FFmpeg and ffprobe. The [verifier](verify.py) checks the recorded comparisons, recomputes the levels from frame readings, decodes every viewing frame and compares each AAC track with the measured native stream. Use the [recording instructions](../../../../trial/README.md#listen-to-the-passage) to make another full-size pair.

```sh
sha256sum --check --strict SHA256SUMS
python3 -BS verify.py
```

## Credits

*The Fjord — Wings in the rain*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original artwork, animation and sound under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [asset notices](../../../../../../engine/README.md#credits) and [scene sources](../../../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex directed both cameras and the five mixes of the existing Fjord artwork and environmental synthesizer. No microphone, outside samples or music. FFmpeg 9.1 and libx264 encoded 1920 × 1080 SDR at 30 fps and CRF 16. The viewing copies use CRF 21 and carry the native 160 kb/s target stereo AAC. [Checksums](SHA256SUMS) cover the media, settings, measurements and verifier.
