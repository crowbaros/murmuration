# Along the shore · 27 December 2026 UTC

Listen for the nearest crow. In [Flight](flight.ogg) the strokes stand out just after four seconds. In [Shore](shore.ogg) the wash of the water carries on after the bird glides away. Both start from the same approach as the [original mix](original.ogg).

Hear the layers separately in [Water](water.ogg), [Wind](wind.ogg) and [Wings](wings.ogg). The first three seconds of Wings are quiet. Leave the volume where it was for the full mix.

## What reached the listener

The [standalone player](../../pair/2026-12-27-shore.json) sent 48 kHz signed 16-bit stereo PCM to a private sink in six separate live visits. Each used seed 9801, Fair weather, the Encounter cue at second 29 and the authored flock. Two virtual SDR outputs shared one listener in headless Sway 1.12. The player ran with a 60 fps cap. The actual scene updates can differ between takes.

[Levels](levels.csv) cover the first 336,000 stereo frames in each visit. RMS uses both channels together. Peak is the largest absolute sample in either channel. Both use 32,768 as the full-scale reference. These measurements precede the fade and Opus encoding. The [synthesis test](../../../../../../engine/src/audio/synth.rs) uses identical sound controls and timing to check the layers against their sum.

The [playback check](../../../../../../engine/tests/audio.py) also tried a missing helper, a mix with all three layers muted and idle playback. All three kept the picture moving without opening a sound stream. **F2** dismissed the idle visit. The tests used no speakers and give no measure of PipeWire device latency.

## Repeat the takes

From the [native directory](../../../../../../engine/README.md#listen-from-shore), set `PLAYER` and `PACK` to the matching pair and `CUTS` to a new output directory. The [capture script](../../../../../../engine/tests/listen.py) needs the private Wayland test tools and FFmpeg with libopus. It restricts the player's search path to the temporary sink for each visit.

```sh
python3 -B tests/listen.py "$PLAYER" "$PACK" "$CUTS"
```

## Credits

*The Fjord — Along the shore*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. OpenAI GPT-6.3-astra in Codex used the project’s [environmental synthesizer](../../../../../../engine/README.md#credits), weather and Encounter flight. No microphone, music or external samples were used. FFmpeg 9.1 faded the last quarter second and encoded each seven-second review copy as stereo Opus at a target of 80 kb/s without normalization. All six decoded to 336,000 stereo frames. [Checksums](SHA256SUMS) cover the audio and level readings.
