"""Assemble a relocatable Studio and its checked Fjord player for local review."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from openings import ARTWORK, FIGURES
from render_openings import write_scene
from scene import CLIP_RATES, MAX_OFFSET, SUBFRAMES

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parent / "studies/fjord/native"

START = """#!/bin/sh
set -eu
base=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
(cd "$base" && sha256sum --check --strict --quiet SHA256SUMS)
exec python3 -B "$base/studio/murmuration-studio" --player "$base/player/fjord" \\
  --pack "$base/player/Fjord.pack" "$@"
"""

NOTES = """Murmuration Studio
The Fjord

Run ./Studio under Wayland. To open a scene, drop it on the window
or run ./Studio scenes/march-moon.json. Press Watch to start.
Try ./Studio scenes/last-light.json --still-at 0:19:15 to open the
still editor at the turn. Use --clip-at 0:15 for the clip editor.
Choose First frame in Record a clip or Preview still in Save a still.
Esc returns to the controls.
Use --watch-at 0:19:15 or press Ctrl+T to choose where to join
a flight. Select Open paused and wait for the birds to reach the turn.
Tap comma to go back one frame or period to go forward. Use < and >
for half frames. The player remembers up to one second, including
the approach to a late start.
Press Space to continue. This visit leaves your saved weather alone.
In Watch from, the camera menu opens a still (Ctrl+S) or clip
(Ctrl+R) with the time and weather you chose. Esc goes back.
Choose Place, then Middle to include the approach. Ctrl+P shows
the first frame. The eye beside Place (Ctrl+Shift+P) shows the
moment. Save As records the full clip from either picture preview.
Beside Picture size, change 30 fps to 60 fps to see the ripples
between those frames. The length and moment stay the same.
Each recording starts silent. Turn on Clip sound to use your mix,
or press Ctrl+M to mix water, wind and wings just for this clip.
Choose Play clip (Ctrl+Shift+R) to see the whole recording first.
Press M to hear a stereo clip. Muting the preview keeps the saved
track intact. Press P to pause at a placed moment if your player
can seek. Press Space with the film focused to pause or resume.
While paused, use comma or period to step through the recording.
At the end, comma shows the final frame. The numbered bookmark
takes you back to the moment you placed.
Render the paused frame with the camera button or Ctrl+P. Use
1 to inspect the original pixels. Save As above the still keeps
a PNG and returns to the film. Save scene keeps the exact time
when the opening and time can be shared. Still previews go up
to 20:00 of flight.
Use the arrow beside the camera or Ctrl+Shift+P for a still from
the other camera. The film stays paused in the original view.
Gentle keeps the camera fixed.
With the film focused, press Enter for Save As. It keeps the same
MP4 without rendering it again.
Back discards this copy and returns to your settings.
Choose Save scene to include the selected time in a small JSON file.
Opening that file lets you edit the time before you choose Open paused.
Escape returns to the opening.
Try ./Studio moments/after-rain.json and choose Open paused.
Tap period once, then press F12. Open the 0:09:02 menu beside 1:1
to save a scene, record a clip or render a still at that moment.
Save As above the picture keeps the original PNG. After a long
approach, keep the picture open to let your next export use
the same flock.
On your next flight, press Watch with a chosen light and weather.
Press Space when a bird turns. Backspace takes you back up to one
second. Use comma and period to choose a frame or End to return
to the latest one. Use < and > for the frames in between.
Press Space to fly on or F12 to keep a picture.
The time menu needs a replayable paused frame. During motion,
after a seek or if steering skipped a step, F12 keeps the PNG alone.
In moments/ you can also try last-light.json above the water,
still.json inside The Stillness and long-evening.json for a crossing
at 17:40:09 with spectacles off. A late start can take several minutes.
For a turn in ordinary flight, run ./Studio guide/moving/last-bird.json
and choose Open paused. Tap period to follow the first wingbeat.
The guide/moving folder has all nine figures. The eight in guide/shore
stay with the fixed camera. Try eclipse.json to start close to the turn.
Ctrl+S and Ctrl+R use the saved time for a still or clip.
In Record clip, use Place to put that moment in the middle or
at the end. Change the length to see the new start. Latest shows
the last available frame if the clip would begin before launch.
Ordinary Watch always starts at the opening.
Press Ctrl+I to try a silent 15-second idle preview. Any key returns.
Open the arrow beside Watch to choose whether mouse movement ends it.
With Persistent weather this visit advances the same weather as Watch.
Press Ctrl+E to explore 36 openings. Ctrl+Page Down and Ctrl+Page Up
move between Flights, Seasons, Weather, Water, Ridge and Quiet.
Press C to see the same moment from the other camera. Original restores
the mix of moving and still views in Flights, Seasons and Weather.
Select the picture, then press Ctrl+T to join the flight there.
Try ./Studio scenes/crosswind.json for a wing just above the water.
Use ./Studio scenes/divide.json to fly over the cloud or
./Studio scenes/white-ribbon-shore.json for a bank beside the waterfall.
For a flight without spectacles, choose Quiet and try Treetops.
From shore the birds cross the valley while the moving camera looks
up through the trees. Open ./Studio scenes/daybreak.json to join
the last crossing at 19:40.
In Weather, try After rain.
Open Time away and choose Rain to see the same light in a storm.
Cycle starts fresh on each visit. Only the seed and time away
describe its weather in a shared scene.
Press Ctrl+K to choose which of the nine spectacles can appear.
For gentler changes in the sky, choose Limit beside Dim light and
turn on Soften light changes. Try The Eclipse or The Passage.
Use Scene → Comfort defaults to save motion, light and spectacle
choices locally for future Studio windows. Sound still starts off.
Esc returns from the flight.
During Watch, F12 brings back a picture to save or discard. Press Space
first to pause. Zoom with Page Up or Page Down, move with Shift and
an arrow, then press F12. Home restores the original view.
Choose Panorama or Mirror under Display, then Screens… to leave a
screen black. Window and Fullscreen ignore that selection.
In Panorama, choose Measure… to enter the lit widths and positions
in millimetres for this session. Use the arrow to reset them.
Press Ctrl+F to preview a fixed camera. Choose Picture size for a
portrait, a wider view or a 4K still or clip.
Inside Save still (Ctrl+S) or Record clip (Ctrl+R), use the camera
menu to switch views. Ctrl+F here frames the selected time for this
export. Watch keeps its own camera.
Choose Preview still or First frame to check a picture before
saving. Back keeps your settings and the same opening light.
In the preview, choose Save scene (Ctrl+Shift+S) to keep the time,
weather and camera in a small file. Choose a light, a date or a
spectacle first. The current clock and private locations stay here.
After a late picture or film preview, go Back and try an earlier
frame. Studio can keep the flock in memory while you inspect a
wingbeat or try another camera. Close the editor to let it go.
Click a detail or press 1 in any picture preview. Drag or use the
arrows to move. Press 0 to fit. Saving keeps the full picture.
Try Long evening and look up at the Moon about a minute in.
With Occasional spectacles, press Ctrl+T then Ctrl+G to find
The Passage. Choose Include approach to see the flock gather.
Ctrl+G also works inside the still and clip editors. The times follow
the camera and filter. Choose a light or a Fjord date first.
For a later crossing, set Spectacles to None and choose Save still.
Enter 17:40.3 and preview the birds behind the gliding crow.
Go Back, press Ctrl+F and try Zoom 160%, Across 60%, Down 70%.
Apply and preview the same crossing beside the waterfall.
At the same instant, switch cameras or picture sizes in this dialog
to keep the birds in place. A private sky always flies the approach again.
Choose any start through 20:00. Use 17:40:09 for steps of one frame
with the up and down arrows. Each world second has 30 frames.
Hold Shift with either arrow for half a frame. In 0:12:00.50
the final two digits are hundredths of a frame.
At 37% speed the next picture after 0:12:00 is 0:12:00.37
at 30 fps or 0:12:00.185 at 60 fps. A final 5 in the third
place keeps the exact picture between hundredths.
Choose Set a timer beside Watch to return to Studio after 20 minutes.
The timer keeps running while the picture is paused.
Automatic quality follows battery use during playback. Choose Eco to
keep a 30 fps cap even when plugged in, or Balanced for a 60 fps cap.
Sound starts off. The fixed view and Gentle pace are under Playback
and Flight. Press F1 in Studio to see all the shortcuts.

Requires Linux, a Vulkan driver, Wayland, Python 3.10+, PyGObject,
GTK 4.16+, libadwaita 1.6+, GioUnix and GdkPixbuf 2.0 introspection
bindings and GNU sha256sum. Live sound uses PipeWire and pw-cat.
MP4 capture uses FFmpeg with libx264 and optionally AAC for stereo.
Clip preview uses GTK media support with an H.264 decoder and an
AAC decoder for sound. You can save the clip without a decoder.
These dependencies come from the host.

Each launch checks the included files for accidental changes. Keep
personal captures and new scenes outside this folder. The checksums
do not prove who supplied the folder. Use a trusted copy.
Studio installs no services. The desktop remains in charge of locking.

This copy is for local review. player/edition.json identifies the player.
Find the code licence, package notices, Rust library copyright and art
manifest in player/. See studio/scenes/README.md for picture credits.
For instructions and sources, visit
https://github.com/crowbaros/murmuration/tree/main/studio
"""


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def add_studio(output):
    studio = output / "studio"
    studio.mkdir()
    for name in (
        "murmuration-studio",
        "comfort.py",
        "scene.py",
        "forecast.py",
        "weather.py",
        "moments.py",
        "snapshot.py",
        "clip_review.py",
        "shortcuts.py",
        "viewfinder.py",
        "widgets.py",
        "display_layout.py",
        "displays.py",
        "gallery.py",
        "openings.py",
        "fjord.jpg",
    ):
        shutil.copyfile(HERE / name, studio / name)
    pics = studio / "scenes"
    pics.mkdir()
    for item in ARTWORK:
        shutil.copyfile(item.picture, pics / item.picture.name)
    pins = "".join(f"{digest(pics / i.picture.name)}  {i.picture.name}\n" for i in ARTWORK)
    if pins != (HERE / "scenes/SHA256SUMS").read_text():
        raise ValueError("opening picture changed")
    shutil.copyfile(HERE / "scenes/README.md", pics / "README.md")
    (pics / "SHA256SUMS").write_text(pins)


def check_options(player):
    # A player can replay every scene yet reject an idle preview or late
    # capture. Ask the parser directly before starting any of those tasks.
    try:
        info = json.loads(
            subprocess.check_output([player, "--studio-info"], stderr=subprocess.PIPE, timeout=5)
        )
    except (subprocess.CalledProcessError, ValueError) as error:
        raise ValueError("Use a matching Fjord player with --studio-info support") from error
    if (
        not isinstance(info, dict)
        or not isinstance(info.get("options"), list)
        or not all(isinstance(name, str) for name in info["options"])
        or type(info.get("max_lead_seconds")) is not int
    ):
        raise ValueError("The player returned invalid Studio information")
    options = set(info["options"])
    if not {"--idle", "--ready", "--ignore-pointer-motion", "--stop-after"} <= options:
        raise ValueError("Studio needs a Fjord player with idle preview support")
    if "--snapshot" not in options:
        raise ValueError("Studio needs a Fjord player with F12 snapshot support")
    if "--snapshot-mark" not in options:
        raise ValueError("Studio needs a Fjord player that can mark a paused picture")
    if "--follow-power" not in options:
        raise ValueError("Studio needs a Fjord player that follows power changes")
    if "--from-launch" not in options or info["max_lead_seconds"] < MAX_OFFSET:
        raise ValueError("Studio needs a Fjord player that can reach twenty minutes")
    if "--hold-shot" not in options:
        raise ValueError("Studio needs a Fjord player with held shot support")
    if "--soft-light" not in options:
        raise ValueError("Studio needs a Fjord player with softer spectacle light")
    if not {"--weather-minute", "--forecast"} <= options:
        raise ValueError("Studio needs a Fjord player with the weather cycle guide")
    if "--spectacle-times" not in options:
        raise ValueError("Studio needs a Fjord player that can list spectacle times")
    if info.get("watch_from_launch") is not True:
        raise ValueError("Studio needs a Fjord player that can start paused at a recorded frame")
    if info.get("paused_step_fps") != 30:
        raise ValueError("Studio needs a Fjord player that steps through 30 frames per second")
    if info.get("mark_subframes") != SUBFRAMES:
        raise ValueError("Studio needs a Fjord player that keeps every frame in slow motion")
    if info.get("held_clip_fps") != list(CLIP_RATES):
        raise ValueError("Studio needs a Fjord player that previews clips at 30 and 60 fps")
    if info.get("paused_half_steps") is not True:
        raise ValueError("Studio needs a Fjord player that steps by half frames")
    if info.get("paused_back_frames") != 30:
        raise ValueError("Studio needs a Fjord player that can step back 30 paused frames")
    if info.get("paused_history_keys") is not True:
        raise ValueError("Studio needs a Fjord player with Backspace and End during a pause")
    if not {"--mark", "--at-mark"} <= options:
        raise ValueError("Studio needs a Fjord player that supports scene time marks")
    if info.get("held_advance") is not True:
        raise ValueError("Studio needs a Fjord player that can advance to later previews")
    if info.get("held_rewind") is not True:
        raise ValueError("Studio needs a Fjord player that can return to earlier previews")
    if info.get("held_snapshot") is not True:
        raise ValueError("Studio needs a Fjord player that can keep the flock after F12")
    if info.get("held_clip") is not True:
        raise ValueError("Studio needs a Fjord player that can keep a clip preview")
    if info.get("clip_mix") is not True or "--clip-mix" not in options:
        raise ValueError("Studio needs a Fjord player with optional clip sound")
    if info.get("pause_after_playback") is not True:
        raise ValueError("Studio needs a Fjord player that can pause after playback")


def add_guide(player, output, evening):
    """Use the staged player's schedule to mark one ordinary visit to each figure."""
    # Three turns are absent from these twenty minutes of Long evening.
    openings = {"eclipse": 170264, "leviathan": 11430, "awakening": 39020}
    for fixed, camera in ((False, "moving"), (True, "shore")):
        folder = output / "guide" / camera
        folder.mkdir(parents=True)
        visits = {}
        for clock in (evening.custom_time, *openings.values()):
            scene = replace(evening, fixed=fixed, custom_time=clock)
            data = subprocess.check_output([player, *scene.spectacle_query()], timeout=5)
            for name, mark in scene.spectacle_times(data):
                if openings.get(name, evening.custom_time) == clock:
                    visits.setdefault(name, replace(scene, mark=mark))
        for item in FIGURES:
            if fixed and item.name == "last":
                continue
            if item.name not in visits:
                raise ValueError(f"Missing {item.title} in the {camera} guide")
            name = item.title.removeprefix("The ").lower().replace(" ", "-")
            write_scene([player], replace(item, name=name, scene=visits[item.name]), folder)


def add_scenes(output):
    scenes = output / "scenes"
    scenes.mkdir()
    player = output / "player/fjord"
    check_options(player)
    for item in ARTWORK:
        write_scene([player], item, scenes)

    moments = output / "moments"
    moments.mkdir()
    openings = {item.name: item for item in ARTWORK}
    for name, mark in (
        ("after-rain", "0:09:01"),
        ("last-light", "0:19:15"),
        ("still", "0:08:03"),
        ("long-evening", "17:40:09"),
    ):
        item = openings[name]
        scene = replace(item.scene, mark=mark)
        if name == "long-evening":
            # Follow the bank from the uncut ordinary flight.
            scene = replace(scene, spectacles="None")
        write_scene([player], replace(item, scene=scene), moments)
    add_guide(player, output, openings["long-evening"].scene)


def build(record, player, pack, output):
    output = output.absolute()
    output.mkdir(mode=0o700)
    try:
        subprocess.run(
            [sys.executable, "-B", NATIVE / "stage.py", record, player, pack, output / "player"],
            check=True,
        )
        add_studio(output)
        add_scenes(output)
        # Let a film viewer select a compatible mark without launching a player.
        # The film launchers send only whole and half frames. Publish their
        # shared two-digit request format even with finer internal timing.
        clock = {"fps": 30, "subframes": 100}
        (output / "timebase.json").write_text(json.dumps(clock) + "\n")
        (output / "Read me.txt").write_text(NOTES)
        start = output / "Studio"
        start.write_text(START)
        pins = "".join(
            f"{digest(path)}  {path.relative_to(output)}\n"
            for path in sorted(output.rglob("*"))
            if path.is_file()
        )
        (output / "SHA256SUMS").write_text(pins)
        start.chmod(0o700)
    except BaseException:
        shutil.rmtree(output)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="trusted native build record")
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="new directory in private storage")
    args = parser.parse_args()
    try:
        build(args.record, args.player, args.pack, args.output)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.error(str(error))
