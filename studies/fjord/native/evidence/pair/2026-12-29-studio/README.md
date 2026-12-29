# The Fjord · matched Studio edition

This record follows the current low-sun player through the films and saved
pictures in the review edition. The films remain in the private review kit.
The tables here keep the inputs, frame digests and route checks that can be
shared without the film masters.

The player is revision 5748bc324a7b7e5e28391fe2d4d23db3d6b9b67a.
The pack is the same Fjord pack used by the low-light pair in
2026-12-29-low-light.json. The current checkout has six marked visits in
../../../trial/2026-12-29-inlet/README.md, the moving-water comparison in
../../../trial/2026-12-28-water/README.md, the high-cloud and low-turn
comparison in ../../../trial/2026-12-28-ridge/README.md, the descent study
in ../../../trial/2026-12-29-descent/README.md and the low-sun study in
../../../trial/2026-12-29-low-light/README.md.

## What is recorded

There are 34 silent films with 238,920 frames. The record names 104 Studio
openings and 126 saved-picture routes. The 83 illustrated choices point to
the same camera, time and flight as their matching source picture. Fifty-five
JPEG illustrations change in the low-sun build. Twenty-eight remain
byte-identical.

The direct Studio checks used the current host build and its unpacked Void
copy. Each opening was replayed to the same JSON scene and the two builds
agreed on all 104 files. The saved-picture routes returned to the same film
frame and camera.

The water comparison measured a moving and a fixed camera. The largest
high-frequency change in the paired 240 Hz samples fell by 71% in the moving
1080p view. The high-cloud study reduced the fine grain and horizontal band
scores in 29 of 30 moving and fixed views. The low-turn study lowered the
two-row bird-centre peak in every tested bank. The six marked checkout
frames are in ../../../trial/2026-12-29-inlet/tables/steps.csv.xz. The
earlier films still show the original boundary for comparison.

Quiet-passages and light tables are included for the two continuous review
films. They describe changes in the encoded pictures and do not certify
comfort or physical display brightness.

## Checks and limits

Run the independent verifier from this directory with

    python3 -BS verify.py

It checks the manifest, table counts, every film digest, the route identity
fields, the illustrated frame digests and the compressed quiet and light
tables. It does not replay a native binary or measure a physical display.

The measurements were made offline on one x86-64 Linux host with an RTX 4090
and Vulkan driver 620.85.02. They do not cover integrated graphics, battery
power, physical display scanout, mixed refresh, HDR or CrowbarOS integration.
No owner acceptance is claimed here.

## Credits

The Fjord artwork remains under the project asset policy. OpenAI GPT-6.3-astra
in Codex directed the checks from the project's existing Fjord artwork.
FFmpeg 9.1 supplied the silent review encodes. See ../../../ASSETS.md.
