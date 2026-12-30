# The Fjord · One Beat

A reference take for [Murmuration](../../README.md). The camera looks across a northern inlet from 5.3 metres above the water. Two groups meet in the gap between ridges. Watch the bill resolve, the wings turn at different depths, and three identifiable birds leave the flock. At 34.3 seconds the Witness banks into a headwind. One secondary catches the light on its right wing.

This is a 38.4-second Blender study. The [continuous flight study](FLIGHT.md) has its own clock. Keep the shot for visual comparisons, including the still-camera version.

## Rebuild the scene

Use a working copy under the ignored output directory. A full build uses several gigabytes for generated terrain, birds and paths. Allow extra space for rendered images.

```sh
mkdir -p output
cp -R worlds/fjord output/take
cp -R studies/fjord/lookout output/take/lookout
cd output/take
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r source/requirements.txt
```

Place the seven CC0 files listed in [the input manifest](../../worlds/fjord/inputs/files.json) under `inputs/`. Each entry gives the creator, URL, size and SHA-256. The build checks the local copies before use. Run in the working copy with Bash, a C++20 compiler with OpenMP and Blender 5.3 on PATH.

```sh
bash source/prepare.sh
python source/check_flight.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 'The Fjord.blend' --python source/check_dynamics.py
```

The build checks the saved file by reopening it with script execution disabled. Open **The Fjord.blend** and render the active camera with F12. The textures, frame data and instructions are packed. One Blender unit is one metre. See the [camera and rig notes](../../worlds/fjord/source/ReadMe.txt) for the five lenses and timeline markers. A local rerun can use another scene name as the argument to `prepare.sh`. The export scripts below use the default name.

The procedural landscape includes tree stands, a hanging river, fog and animated water. The lighting uses a graded environment and local fill. Cycles renders with AgX and a time-varying shutter. The flock follows paths sampled at 12 Hz with two steering steps per sample. A spatial grid supplies nearby birds for separation, alignment and cohesion. The three closer paths leave at distinct points. The Witness has a separate rig sampled at 60 Hz. Its head compensates for body roll, and the tail, wrists and primary feathers respond to the stroke and bank.

## Review

A single still is the quickest rendering check. This command asks for the locked shore view at the bank.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 'The Fjord.blend' --python source/render.py -- frames/bank.png --at 34.3 --width 1920 --height 1080 --samples 16
```

With ImageMagick 7, FFmpeg and ffprobe available, make the stills and views below as needed. These are independent, offline rendering jobs. Allow time and space for the full-resolution frame sequences.

| Command | Output |
| --- | --- |
| `bash source/stills.sh` | 16-bit PNGs including 3840 × 2160, 5120 × 2160 and 7680 × 2160 |
| `python source/check_frames.py` | Checks matching panel views, the waterfall, flybys and visible feather in the stills |
| `python source/gallery.py` | A local gallery of the stills |
| `bash source/portrait.sh` | A separate packed scene and a 3000 × 4290 flight portrait |
| `blender -b --factory-startup --disable-autoexec --python-exit-code 1 'The Fjord.blend' --python source/orbit.py -- --check` | Checks that the camera stays centred on the head across 121 angles. Omit `-- --check` to render them. |
| `bash source/takes.sh close-pass` | Eye tracking, bank and locked shore clips, 132 frames each |
| `bash source/downsized.sh` | HD review copies of the two tracking shots |
| `bash source/takes.sh wings` | An oblique take through the formation |
| `bash source/takes.sh dolly` | A drifting camera at 30 fps |
| `python source/clean_stills.py` | Clears local render paths and timing metadata from PNGs in the review and frames directories |

For the full locked take, run `python source/master.py --encode-test` after the stills, then `python source/master.py`. It needs libx264 and a working HEVC Main 10 NVENC encoder for the panoramic copy. Each 144-frame section is rendered at 7680 × 2160 and 60 fps, then encoded, checked and decoded before its PNGs are removed. Rerun the command to resume. Both films use the same frames. The 4K version is the centre crop. With the wings and close pass available, run `bash source/review.sh` to prepare the smaller movies and local player.

## Credits

*The Fjord · One Beat*, Murmuration contributors, CrowbarOS. Procedural models, animation and rendering created with Blender and assistance from OpenAI GPT-6.3-astra in Codex. The design draws on [The Fjord, The Witness, The Stillness and the panorama](../../art/PROVENANCE.md). The profile of the flying bird uses The Stillness as a visual guide. No concept image is used as a rendered bird.

Original art and motion are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. Code and documentation are [MIT licensed](../../LICENSE). The seven [Poly Haven](https://polyhaven.com/) sources retain [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The [scene notes](../../worlds/fjord/source/ReadMe.txt) record their credits and treatment. Keep the working files and full-resolution outputs outside ordinary Git history.
