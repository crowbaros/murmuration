"""Build a relocatable Studio review folder or a standalone Linux release."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from openings import ARTWORK, FIGURES
from render_openings import write_scene
from scene import CLIP_RATES, MAX_OFFSET, SUBFRAMES

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parent / "studies/fjord/native"
DESKTOP = "org.crowbaros.Murmuration.Studio.desktop"

CHECK = """#!/bin/sh
set -eu
self=$(readlink -f -- "$0")
base=$(dirname -- "$self")
(
  cd "$base"
  listed=$(awk '!/^[[:space:]]*#/ && NF {{ n++ }} END {{ print n + 0 }}' SHA256SUMS)
  if [ "$listed" -ne {count} ]; then
    echo "Incomplete Studio checksum list" >&2
    exit 1
  fi
  unique=$(sed '/^[[:space:]]*#/d; /^[[:space:]]*$/d' SHA256SUMS |
    awk '{{ path = $2; sub(/\r$/, "", path); if (length($1) != 64 || $1 !~ /^[0-9a-fA-F]+$/ || path == "") bad = 1; seen[path] = 1 }} END {{ if (bad) exit 2; print length(seen) + 0 }}') || {{
    echo "Malformed Studio checksum list" >&2
    exit 1
  }}
  if [ "$unique" -ne "$listed" ]; then
    echo "Duplicate Studio checksum path" >&2
    exit 1
  fi
  inventory=$(sed '/^[[:space:]]*#/d; /^[[:space:]]*$/d' SHA256SUMS |
    awk '
      {{
        hash = $1
        path = $0
        sub(/^[^[:space:]]+[[:space:]]+/, "", path)
        sub(/^\\*/, "", path)
        sub(/\r$/, "", path)
        if (length(hash) != 64 || hash !~ /^[0-9a-fA-F]+$/ || path == "") bad = 1
        print path
      }}
      END {{ if (bad) exit 2 }}
    ' | LC_ALL=C sort | sha256sum | awk '{{print $1}}') || {{
    echo "Malformed Studio checksum list" >&2
    exit 1
  }}
  if [ "$inventory" != "{inventory}" ]; then
    echo "Unexpected Studio checksum inventory" >&2
    exit 1
  fi
  sed '/^[[:space:]]*#/d; /^[[:space:]]*$/d' SHA256SUMS |
    sha256sum --check --strict --quiet
  for file in {launcher} check player/fjord; do
    if ! test -x "$file"; then
      echo "Missing execute permission on $file" >&2
      exit 1
    fi
  done
)
"""

START = """exec python3 -B "$base/studio/murmuration-studio" --player "$base/player/fjord" \\
  --pack "$base/player/Fjord.pack" "$@"
"""

NOTES = """Murmuration Studio{edition}
The Fjord

Run ./check to verify the listed files offline without opening a window. It does not reject extra files.
Run ./{launcher} under Wayland and press Watch to start.
Drop a scene on the window or run ./{launcher} scenes/march-moon.json.
Press Esc to return from the flight. F1 in Studio shows the shortcuts.

Use Linux with the CPU architecture and C library required by the player.
The verified x86_64 Void player requires glibc 2.39 or newer.
You need Wayland, a Vulkan driver, Python 3.10+, PyGObject, GTK 4.16+,
libadwaita 1.6+, GioUnix and GdkPixbuf 2.0 introspection bindings,
PNG and JPEG loaders, GNU coreutils, awk and sed. Some GdkPixbuf builds use
Glycin and need bwrap on PATH to open a picture.

Live sound uses PipeWire and pw-cat. MP4 capture uses FFmpeg with
libx264 and optionally AAC for stereo. Clip preview uses GTK media
support with an H.264 decoder and an AAC decoder for sound. You can
save the clip without a decoder. These dependencies come from the host.

{distribution}
Each launch repeats the check for accidental changes. Keep personal
captures and new scenes outside this folder. The checksums do not
prove who supplied the folder. Use a trusted copy.
Studio installs no services. The desktop remains in charge of locking.

Try ./{launcher} scenes/last-light.json --still-at 0:19:15 to open the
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
Try ./{launcher} moments/after-rain.json and choose Open paused.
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
For a turn in ordinary flight, run ./{launcher} guide/moving/last-bird.json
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
Try ./{launcher} scenes/crosswind.json for a wing just above the water.
Use ./{launcher} scenes/divide.json to fly over the cloud or
./{launcher} scenes/white-ribbon-shore.json for a bank beside the waterfall.
For a flight without spectacles, choose Quiet and try Treetops.
From shore the birds cross the valley while the moving camera looks
up through the trees. Open ./{launcher} scenes/daybreak.json to join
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
and Flight.

player/edition.json identifies the player and its matching pack.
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


def finish(output, version):
    launcher = "Studio"
    distribution = "This copy is for local review."
    if version is not None:
        launcher = "murmuration-studio"
        shutil.copyfile(HERE / DESKTOP, output / DESKTOP)
        (output / "VERSION").write_text(version + "\n")
        distribution = (
            "Move the whole folder together. The optional desktop entry looks for\n"
            "murmuration-studio on the desktop session's PATH."
        )
    notes = NOTES.format(
        launcher=launcher,
        edition=f" {version}" if version else "",
        distribution=distribution,
    )
    (output / "Read me.txt").write_text(notes, encoding="utf-8")
    # Both entry points verify the other, even if one was cut short.
    files = [path for path in output.rglob("*") if path.is_file()]
    files.extend((output / launcher, output / "check"))
    inventory = hashlib.sha256(
        "".join(f"{path.relative_to(output).as_posix()}\n" for path in sorted(files)).encode()
    ).hexdigest()
    verify = CHECK.format(launcher=launcher, count=len(files), inventory=inventory)
    for name, script in ((launcher, verify + START), ("check", verify)):
        (output / name).write_text(script)
        (output / name).chmod(0o700)
    pins = "".join(f"{digest(p)}  {p.relative_to(output)}\n" for p in sorted(files))
    (output / "SHA256SUMS").write_text(pins)


def build(record, player, pack, output, *, version=None):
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
        finish(output, version)
    except BaseException:
        shutil.rmtree(output)
        raise


def archive_metadata(member):
    """Keep the archive independent of the staging path, clock, user and umask."""
    if not (member.isdir() or member.isfile()):
        raise ValueError(f"Unexpected archive entry: {member.name}")
    member.uid = member.gid = member.mtime = 0
    member.uname = member.gname = ""
    member.mode = 0o755 if member.isdir() or member.mode & 0o111 else 0o644
    return member


def release(record, player, pack, output, version):
    if len(version) > 40 or not re.fullmatch(r"v?[0-9]+(?:[.-][a-zA-Z0-9]+)*", version):
        raise ValueError("Use a release version such as 1.0.0 or 1.0.0-rc.1")
    output = output.absolute()
    output.mkdir(mode=0o700)
    try:
        with TemporaryDirectory(dir=output) as work:
            folder = Path(work) / "bundle"
            build(record, player, pack, folder, version=version)
            edition = json.loads((folder / "player/edition.json").read_bytes())
            target = edition["target"]
            if not re.fullmatch(r"[a-z0-9_]+-[a-z0-9_]+-linux-[a-z0-9_]+", target):
                raise ValueError("Expected a native Linux target")
            name = f"murmuration-studio-{version}-{target}"
            archive = Path(work) / f"{name}.tar.xz"
            # TarFile.add visits directory entries in sorted order.
            with tarfile.open(archive, "x:xz", format=tarfile.USTAR_FORMAT, preset=6) as tar:
                tar.add(folder, arcname=name, filter=archive_metadata)
            checksum = f"{digest(archive)}  {archive.name}\n"
            archive.rename(output / archive.name)
            (output / f"{archive.name}.sha256").write_text(checksum)
            return output / archive.name
    except BaseException:
        shutil.rmtree(output)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", metavar="VERSION", help="write a tar.xz and SHA-256 sidecar")
    parser.add_argument("record", type=Path, help="trusted native build record")
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="new directory in private storage")
    args = parser.parse_args()
    try:
        if args.release is None:
            build(args.record, args.player, args.pack, args.output)
        else:
            print(release(args.record, args.player, args.pack, args.output, args.release).name)
    except (ValueError, OSError, subprocess.SubprocessError, tarfile.TarError) as error:
        parser.error(str(error))
