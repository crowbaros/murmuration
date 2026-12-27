"""Assemble a relocatable Studio and its checked Fjord player for local review."""

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

from openings import ARTWORK
from render_openings import write_scene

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
Press Ctrl+I to try a silent 15-second idle preview. Any key returns.
Open the arrow beside Watch to choose whether mouse movement ends it.
With Persistent weather this visit advances the same weather as Watch.
Press Ctrl+E to explore twelve openings. Use Ctrl+Page Down to
switch between Flights and Seasons. Try Winter narrows, then change
Season to Summer to see the same sunset on a greener shore.
Press Ctrl+K to choose which of the nine spectacles can appear.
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
Choose Preview still or Preview first frame to check a picture before
saving. Back keeps your settings and the same opening light.
Click a detail or press 1 in any picture preview. Drag or use the
arrows to move. Press 0 to fit. Saving keeps the full picture.
Try Long evening and look up at the Moon about a minute in.
For a later crossing, set Spectacles to None and choose Save still.
Enter 17:40.3, then try Fixed camera for the same flight from shore.
Choose any start through 20:00. Use 17:40:09 for steps of one frame
with the up and down arrows. Each world second has 30 frames.
Choose Set a timer beside Watch to return to Studio after 20 minutes.
The timer keeps running while the picture is paused.
Automatic quality follows battery use during playback. Choose Eco to
keep a 30 fps cap even when plugged in, or Balanced for a 60 fps cap.
Sound starts off. The fixed view and Gentle pace are under Playback
and Flight. Press F1 in Studio to see all the shortcuts.

Requires Linux, a Vulkan driver, Wayland, Python 3.10+, PyGObject,
GTK 4.16+, libadwaita 1.6+, GioUnix and GdkPixbuf 2.0 introspection
bindings and GNU sha256sum. Sound uses PipeWire and pw-cat. Silent
MP4 capture uses FFmpeg with libx264. These come from the host.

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
        "scene.py",
        "snapshot.py",
        "shortcuts.py",
        "viewfinder.py",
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


def add_scenes(output):
    scenes = output / "scenes"
    scenes.mkdir()
    player = output / "player/fjord"
    # Earlier players can replay the entire gallery but reject Studio's
    # idle launch. Check the staged binary without starting a desktop visit.
    options = subprocess.check_output([player, "--help"], timeout=5).split()
    if b"--ignore-pointer-motion" not in options:
        raise ValueError("Studio needs a Fjord player with idle preview support")
    for item in ARTWORK:
        write_scene([player], item, scenes)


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
