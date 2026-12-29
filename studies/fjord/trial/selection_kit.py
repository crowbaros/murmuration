"""Keep full Fjord recordings, their two-camera viewers and Studio together."""

import argparse
import json
import shlex
import shutil
import subprocess
from pathlib import Path

from long_visit import direction, verify_file
from render_selections import pins
from selections import GALLERIES, HERE, films_for, last_bird

GUIDES = {
    "ridge": """Above the water · 1:12
Press C for the moving camera. In The Divide, watch the cloud
under the peaks. Keep watching as the birds turn over the valley.
Try 3 then P for the low arch in Dark water, or 4 then P to
see the bank climb beside the waterfall in White ribbon.
Press C to hold the same wingbeat from shore.""",
    "water": """Light on the water · 1:12
Watch the ripples in Glass inlet. Press C to follow the light
during the descent. Try 3 for Moon path and 5 for Crosswind.
Press P for the wing just above its reflection. In Hanging River,
press C to find the cyan feather beside the waterfall.""",
    "quiet": """Before dawn · 1:12
Six views of Long evening with spectacles off. Press 2 for Treetops,
then P. Look just beyond the last spruce on the left for a flock
crossing the valley. Press C to look up through the trees.
Try 5 for the headland and 6 for the last birds in the light.""",
    "weather": """After rain · 2:24
Press P to pause nine seconds into the first chapter. W takes the
same frame through storm and clearing. Try C to fly with the birds.
W works in chapters 1 to 3. Press 4 for the Witness, 5 for the
waterfall or 6 for the low turn above the spruce.""",
    "ten": """Ten flights · 2:00
Try 6 then P to stop at the crossing above the waterfall. Press C
to follow the same bank in flight. Press 0 in the moving view for
The Last Bird. The fixed camera stays over the inlet.""",
    "light": """Light through the flock · 8 × 0:20
Start in softer light. Use E for The Eclipse and P for The Passage.
Press L to compare the two kinds of light. A pauses at the illustration.""",
    "evening": """Long evening · 4 × 20:00
Four uncut films. Start on shore with spectacles off.
S switches spectacles. R finds quiet passages and B finds crossings.
Hold Shift to go back. Try Shift+B from the start for a wingbeat at
17:40.3. Page Up and Page Down change chapters.
Press L for twelve seconds around the current picture. Space plays
or pauses. C and S keep the repeat. Press P to pause on the chosen
picture. J, R, B and G move the repeat. Press L again to play
through. Changing chapters or seeking outside the repeat ends it.
If J appears in the help, press it to find a time. Type 13:36:10
or 816.333 and press Enter. The last two digits after a second
colon count frames, from 00 to 29. Esc cancels the jump.
Try S, C and G from the start for The Passage. G or Shift+G pauses
at the next or previous spectacle time in all four films. Only the
moving view with spectacles visits the rock at 13:36:10.
Press Ctrl+T then Ctrl+G in Studio for this camera’s list.""",
    "last": """The Last Bird · 0:30
Press P for the raised wing at 13:36:10 or R to start again.
Press C to see the same instant above the water. Only the moving
camera visits the rock. Try Ctrl+R and Place → Middle for a
twelve-second clip with the wingbeat six seconds in. Choose Play
clip, then press P to pause at that moment if the decoder can seek.
Use comma or period to step through the wingbeat. Press P to return
to frame 181. Press period, then Ctrl+P to draw frame 182 as a
full-size still. After saving the PNG, press Enter with the film
focused to save the same recording.""",
    "passage": """The Passage · 0:08
Press M for sound and Space to play. Try 1 for Flight or 2 for
Shore. Press 3 for water, 4 for wind or 5 for wings alone. A
number can also prepare a mix in silence before you press M.
Press P to pause at the wingbeat at 0:08:18. Use C to see and
hear that moment from the other camera. R goes back to the start.
Studio receives the scene and time. Choose the sound for a new
recording separately with Ctrl+M in Record clip.""",
    "openings": """Openings · 5:00
Give each view a minute. Watch a turn in Last light or press 2 for
the Moon in March. Try 3 for Low sun, 4 for June morning or 5 for
the climb through a squall. These flights have spectacles off.""",
    "seasons": """Seasons · 3:36
Start between the winter cliffs. Press 2 to rise above the snow or
3 for the spring waterfall. P finds the illustrated moment. In 4,
watch the ledge at dawn. In 5 and 6, compare August and October.""",
    "figures": """Figures · 6:00
Nine directed spectacles. Press 1 for The Great Crow, 2 for The
Eclipse or 3 for The Passage. Follow the feather in 4 and the one
moving bird in 5. The reflection lifts in 6. Try 7 for the whale,
8 for the gaze or 9 then C for the Witness on the rock.""",
    "encounters": """Encounters · 1:48
Three meetings in ordinary flight. Press 1, 2 or 3 then P to find
The Eclipse, The Leviathan or The Awakening at the time in Studio’s
guide. R returns to the opening of that flight.""",
}

HELP = """The Fjord

Start with ./Review or choose a programme below. The films start paused.
Use Space to play or pause, C to change cameras and I to see the time.
Press comma or period for a single frame. F goes full screen. Q leaves.
Press ? to see the keys for the current film.

Press Ctrl+T to fly on from the picture in Studio. Use Save scene
to keep this time in a small file. Choose Open paused and wait for
the birds. Tap period for one frame or Space to fly on. Escape
returns to Studio. Close Studio to return to the paused film.
Enter opens Save still. Ctrl+R opens Record clip. All three pause
the film and pass the original camera, scene and time to Studio.
Live playback and new clips can continue past a cut.

To find a saved picture in these recordings, run ./Review --scene FILE.
The film opens paused at the same time in the same view. A scene without
a mark asks for the opening frame. If the kit has the matching uncut
flight, it plays through the end of the short shot. This lookup uses
the bundled player to check the scene. It draws no new frames.

Studio draws the flight again. Late starts can take several minutes.
Your comfort settings and differences in rendering can change the
picture. No file is saved until you choose a destination.
Try ./Studio/Studio Studio/moments/after-rain.json to open a saved
time without playing a film. See Studio/Read me.txt for details.

"""

REQUIREMENTS = """
These 1920 × 1080 films were rendered offline at 30 fps.
Review starts with sound off.
Playback needs Linux, mpv with Lua, ffprobe, Python 3.11+ and GNU
sha256sum. Studio also needs Wayland, Vulkan and the GTK libraries
listed in Studio/Read me.txt. The picture alone cannot measure live
performance. Keep your own captures outside this folder.

Move the whole folder together. Use a trusted copy. Each launch checks
the tools and selected films for accidental changes. Reading four long
films can take a few seconds. See each programme's Credits.txt and
Studio/player/ for sources, the licence and third-party notices.
"""

EVENING = """The Fjord — Long evening, Murmuration contributors
Original art under CC BY 4.0 where rights exist.
https://creativecommons.org/licenses/by/4.0/
https://github.com/crowbaros/murmuration
https://github.com/crowbaros/murmuration/blob/main/studies/fjord/FLIGHT.md#credits

Four offline Vulkan recordings of the existing Fjord artwork with
long_visit.py, FFmpeg and libx264. Each camera has the same twenty
minutes with and without spectacles. The JSON files supply the launch
settings for Studio. See ../Studio/player/Fjord.json for asset sources.
OpenAI GPT-6.3-astra in Codex directed the original comparison.
https://github.com/crowbaros/murmuration/tree/main/studies/fjord/native/evidence/flight/2026-12-27-evening
"""

LAST = """The Fjord — The Last Bird, Murmuration contributors
Original art under CC BY 4.0 where rights exist.
https://creativecommons.org/licenses/by/4.0/
https://github.com/crowbaros/murmuration
https://github.com/crowbaros/murmuration/blob/main/studies/fjord/FLIGHT.md#credits

Two silent offline Vulkan recordings from the same mark in Long
evening. OpenAI GPT-6.3-astra in Codex selected the scene time and
both cameras. Made with render_approach.py, FFmpeg and libx264.
See ../Studio/player/Fjord.json for asset sources and credits.
https://github.com/crowbaros/murmuration/tree/main/studies/fjord/native/evidence/flight/2026-12-28-guide
"""

START = r"""#!/bin/sh
set -eu
base=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
usage() { cat "$base/Read me.txt"; }
scene=
if [ "$#" -eq 2 ] && [ "$1" = --scene ] && [ -n "$2" ]; then
  scene=$2
  set --
fi
if [ "$#" -gt 1 ]; then usage >&2; exit 2; fi
if [ "$#" -eq 0 ]; then set -- @DEFAULT@; fi
case "$1" in
  -h|--help) usage; exit 0 ;;
  @PROGRAMMES@) choice=$1 ;;
  *) usage >&2; exit 2 ;;
esac
tools="$base/Tools/studies/fjord/trial"
studio="$base/Studio/Studio"
export MURMURATION_PROGRAMMES=@MENU@
uncut=
position=
clear_cut() {
  if [ -n "$uncut" ]; then
    rm -f -- "$uncut/position"
    rmdir -- "$uncut"
    uncut=
  fi
}
trap clear_cut EXIT
trap 'exit 1' HUP INT TERM
while :; do
  (cd "$base" && sha256sum --quiet --check --strict SHA256SUMS)
  if [ -n "$scene" ]; then
    match=$(python3 -BS "$tools/review_scene.py" "$base/Studio/player/fjord" "$scene" @CHOICES@)
    choice=${match%%:*}
    case "$choice" in @PROGRAMMES@) ;; *) exit 2 ;; esac
    position=${match#*:}
    scene=
  fi
  (cd "$base/$choice" && sha256sum --quiet --check --strict SHA256SUMS)
  export MURMURATION_PROGRAMME="$choice"
  status=0
  if [ "$choice" = evening ]; then
    set --
    if [ -n "$position" ]; then set -- --from-cut "$position"; fi
    sh "$tools/review_visit" "$base/evening" --studio "$studio" "$@" || status=$?
    position=
  else
    if [ "$choice" = ten ]; then set --; else set -- "--$choice"; fi
    if [ -n "$position" ]; then set -- "$@" --from-cut "$position"; fi
    position=
    case "$choice" in
      @LINKED@)
        if uncut=$(mktemp -d); then set -- "$@" --uncut "$uncut"; fi ;;
    esac
    python3 -BS "$tools/review_selections.py" "$@" "$base/$choice" --studio "$studio" || status=$?
    if [ "$status" = 90 ] && [ -n "$uncut" ]; then
      IFS= read -r position < "$uncut/position" || exit 1
    fi
    clear_cut
  fi
  case "$status" in
    90) [ -n "$position" ] || exit 90; choice=evening ;;
@SWITCHES@    *) exit "$status" ;;
  esac
  [ "$choice" != "$MURMURATION_PROGRAMME" ] || exit "$status"
done
"""


def compare_pins(source, expected, title):
    ledger = source / "SHA256SUMS"
    if (
        ledger.is_symlink()
        or not ledger.is_file()
        or ledger.stat().st_size != len(expected)
        or ledger.read_bytes() != expected.encode()
    ):
        raise ValueError(f"Recordings or credits changed for {title}")


def copy(source, target, name):
    """Choose every path here. A recording never supplies code or a path list."""
    path = source / name
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file for {name}")
    dest = target / name
    shutil.copyfile(path, dest)
    return dest


def check_scene(player, path, options):
    if path.stat().st_size > 8192:
        raise ValueError(f"Unexpected scene size for {path.name}")
    data = path.read_bytes()
    for command in (options, ["scene", "--replay", path]):
        if subprocess.check_output([player, *command], timeout=30) != data:
            raise ValueError(f"Scene does not match {path.name}")


def add_evening(source, folder, player):
    for name in ("open", "evening"):
        for fixed, camera in ((True, "shore"), (False, "moving")):
            stem = f"{name}-{camera}"
            path = copy(source, folder, stem + ".json")
            check_scene(player, path, direction(name, fixed))
            verify_file(copy(source, folder, stem + ".mp4"), name)
    (folder / "Credits.txt").write_text(EVENING)
    (folder / "SHA256SUMS").write_text(pins(folder, folder.iterdir()))


def add_last(sources, folder, player):
    (folder / "scenes").mkdir()
    for film, source in zip(last_bird(), sources, strict=True):
        (cut,) = film.cuts
        scene = copy(source, folder, film.name + ".json")
        movie = copy(source, folder, "original.mp4")
        compare_pins(source, pins(folder, [scene, movie]), film.name)
        cut.check_scene(scene)
        check_scene(player, scene, cut.opening.scene.opening())
        film.check(movie)
        scene.rename(folder / "scenes" / scene.name)
        movie.rename(folder / f"{film.name}.mp4")
    (folder / "Credits.txt").write_text(LAST)
    (folder / "SHA256SUMS").write_text(pins(folder, folder.rglob("*")))


def add_selection(key, source, folder, player):
    title, films = films_for(key)
    (folder / "scenes").mkdir()
    (folder / "pictures").mkdir()
    for name in ("Fjord.json", "LICENSE"):
        # Reuse the staged copies. The recording's ledger must agree below.
        copy(player.parent, folder, name)
    copy(source, folder, "Credits.txt")
    for film in films:
        for cut in film.cuts:
            name = cut.opening.name
            path = copy(source, folder, f"scenes/{name}.json")
            cut.check_scene(path)
            check_scene(player, path, cut.opening.scene.opening())
            copy(source, folder, f"pictures/{name}.png")
        film.check(copy(source, folder, f"{film.name}.mp4"))
    expected = pins(folder, folder.rglob("*"))
    compare_pins(source, expected, title)
    (folder / "SHA256SUMS").write_text(expected)


def add_viewers(output, choices):
    tools = output / "Tools/studies/fjord/trial"
    tools.mkdir(parents=True)
    if "evening" in choices:
        for name in ("review_visit", "review_visit.lua"):
            copy(HERE, tools, name)
    if choices != ["evening"]:
        for name in ("review_selections.py", "review_selections.lua"):
            copy(HERE, tools, name)
    for name in ("review_scene.py", "long_visit.py", "shots.py", "selections.py"):
        copy(HERE, tools, name)
    helpers = output / "Tools/studio"
    helpers.mkdir()
    for name in ("scene", "display_layout", "openings", "render_openings"):
        copy(HERE.parents[2] / "studio", helpers, f"{name}.py")

    notes = HELP
    if "evening" in choices:
        notes += "Try ./Review --scene Studio/guide/moving/last-bird.json for the raised wing.\n\n"
    # mpv can return a small selection code on quit. Never take a command
    # or a recording path from a film, scene, console entry or the caller.
    menu = []
    if len(choices) > 1:
        copy(HERE, tools, "review_programmes.lua")
        for code, key in enumerate(choices, 81):
            # 90 is reserved for a handoff to a frame of Long evening.
            if code >= 90:
                code += 1
            title = GUIDES[key].splitlines()[0]
            if key in GALLERIES:
                title = f"{key.title()} · {title.split(' · ')[-1]}"
            menu.append({"name": key, "title": title, "code": code})
        notes += (
            "If Tab appears in the help, press it to choose another film.\n"
            "Use the arrows or type a name, then press Enter. Esc returns\n"
            "to this film. The next film opens paused with sound off.\n\n"
        )
    linked = [
        key
        for key in choices
        if "evening" in choices and key in ("quiet", "ten", "last")
    ]
    if linked:
        notes += (
            "Press U where the view matches to continue in Long evening.\n"
            "The film opens paused at the same time, with the same camera\n"
            "and spectacles. Press Space to watch past the end of the shot.\n"
        )
        if "quiet" in linked:
            notes += "Try any chapter in Quiet, from either camera.\n"
        if "last" in linked:
            notes += "Try P then U in The Last Bird.\n"
        if "ten" in linked:
            notes += "In Ten flights, try 6 with the moving camera, or 7 or 0 in either view.\n"
        notes += "\n"
    for key in choices:
        notes += f"  ./Review {key}\n\n{GUIDES[key]}\n\n"
    if any(key in choices for key in ("weather", "ten", *GALLERIES)):
        notes += (
            "In the short chaptered films, P pauses at the illustration. Press\n"
            "a number to choose a chapter, Page Up or Page Down to move one\n"
            "chapter and R to restart it. L repeats the current chapter. Choose\n"
            "another chapter to repeat that one. Press L again to play through.\n"
            "If G appears in the help, press it and type a shot name. Enter\n"
            "pauses at the illustration. Esc keeps your place and playback.\n"
        )
    (output / "Read me.txt").write_text(notes + REQUIREMENTS)
    start = output / "Review"
    switches = "".join(
        f"    {item['code']}) choice={item['name']} ;;\n" for item in menu
    )
    start.write_text(
        START.replace("@DEFAULT@", choices[0])
        .replace("@PROGRAMMES@", "|".join(choices))
        .replace("@CHOICES@", " ".join(choices))
        .replace("@SWITCHES@", switches)
        .replace("@LINKED@", "|".join(linked) or "none")
        .replace(
            "@MENU@", shlex.quote(json.dumps(menu, ensure_ascii=False) if menu else "")
        )
    )
    return start


def build(record, player, pack, output, **sources):
    # Import after selections has added the matching Studio to the module path.
    import bundle

    if set(sources) - GUIDES.keys():
        raise ValueError("Unknown programme")
    choices = [key for key in GUIDES if sources.get(key) is not None]
    if not choices:
        raise ValueError("Choose at least one programme")
    output = output.absolute()
    output.mkdir(mode=0o700)
    try:
        studio = output / "Studio"
        bundle.build(record, player, pack, studio)
        start = add_viewers(output, choices)
        # Verify common files and the selected films at launch. Keep the
        # cost of a short comparison independent of the longer recordings.
        common = list(output.rglob("*"))
        for key in choices:
            folder = output / key
            folder.mkdir()
            native = studio / "player/fjord"
            if key == "evening":
                add_evening(sources[key], folder, native)
            elif key == "last":
                add_last(sources[key], folder, native)
            else:
                add_selection(key, sources[key], folder, native)
            common.append(folder / "SHA256SUMS")
        (output / "SHA256SUMS").write_text(pins(output, common))
        start.chmod(0o700)
    except BaseException:
        shutil.rmtree(output)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="trusted native build record")
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="new folder in private storage")
    for name, guide in GUIDES.items():
        options = {"nargs": 2, "metavar": ("MOVING", "SHORE")} if name == "last" else {}
        parser.add_argument(
            f"--{name}", type=Path, help=guide.splitlines()[0], **options
        )
    try:
        build(**vars(parser.parse_args()))
    except (OSError, ValueError, subprocess.SubprocessError) as problem:
        parser.error(str(problem))
