"""Follow a film illustration from a relocated review kit to Studio and back under Sway."""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from check_marks import encoder_input, keyboard_desktop, pixels, wait
from check_viewer import launch
from long_visit import FPS
from selections import GALLERIES, gallery_options, programme

STUDIO = "org.crowbaros.Murmuration.Studio"
PLAYER = "murmuration"


def illustrations(key):
    if key in GALLERIES:
        _, films = programme(gallery=key)
    elif key == "ten":
        _, films = programme()
    elif key in ("weather", "light", "passage"):
        _, films = programme(**{key: True})
    else:
        raise ValueError("Choose a programme with illustrations")
    return {
        cut.opening.name: (film, i)
        for film in films
        for i, cut in enumerate(film.cuts, 1)
    }


def keys(key, film, number):
    """Start in the kit's default camera and seek the mark last."""
    scene = film.cuts[number - 1].opening.scene
    if len(film.cuts) > 1:
        camera = "" if scene.fixed else "c"
        return f"{number % 10}{camera}p"
    camera = "c" if scene.fixed else ""
    if key == "light":
        cue = "e" if film.name.startswith("eclipse-") else ""
        lighting = "" if scene.soft_light else "l"
        return f"{cue}{lighting}{camera}a"
    return f"{camera}p"


def selected(player, name):
    if not player.get("pause") or player.get("aid") is not False:
        return False
    return [
        Path(track.get("external-filename") or player.get("path")).stem
        for track in player.get("track-list")
        if track["type"] == "video" and track["selected"]
    ] == [name]


def focus(node):
    if node.get("visible") and node.get("focused"):
        return node.get("app_id")
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        if name := focus(child):
            return name
    return None


def handoff(kit, gallery, film, number, root, env):
    """Keep mpv off screen. Only the packaged Studio and its player get windows."""
    folder = kit / gallery
    cut = film.cuts[number - 1]
    name = cut.opening.name
    if env["WLR_BACKENDS"] != "headless" or Path(env["SWAYSOCK"]).parent != root:
        raise ValueError("Missing the private compositor")
    socket = root / env["WAYLAND_DISPLAY"]
    if socket.parent != root:
        raise ValueError("Expected a socket inside the test folder")

    cut.check_scene(folder / f"scenes/{name}.json")
    reference = encoder_input(folder, name)

    def command(*args):
        return subprocess.check_output(args, env=env, cwd=root, timeout=12)

    def active():
        return focus(json.loads(command("swaymsg", "-rt", "get_tree")))

    command("swaymsg", "-q", "output HEADLESS-2 disable")
    viewer = [kit / "Review", gallery]
    with launch(folder, viewer=viewer, wayland=socket) as player:
        player.wait_binding("Ctrl+t", "watch")
        for key in keys(gallery, film, number):
            player.send("keypress", key, restart=True)
        first = (number - 1) * film.seconds
        frame = first * FPS + cut.picture
        if not selected(player, film.name):
            raise ValueError(f"Expected {film.name} paused and silent")
        encoded = player.picture(frame)

        def loop():
            return player.get("ab-loop-a"), player.get("ab-loop-b")

        # L switches lighting in one programme. Only chaptered films loop.
        limits = ("no", "no")
        if len(film.cuts) > 1:
            limits = (first, first + film.seconds)
            player.wait_binding("l", "repeat-shot")
            player.send("keypress", "l")
        wait(lambda: loop() == limits, "Unexpected repeat interval")
        player.send("keypress", "Ctrl+t")
        wait(lambda: active() == STUDIO, "Studio did not open", 30)
        # The window can map before the player has checked the opening.
        command("wtype", "-s", "1500", "-k", "Return")
        wait(lambda: active() == PLAYER, "No paused player", 480)
        # Sway may first tile the player beside Studio and then resize it.
        wait(lambda: pixels(command, "HEADLESS-1") == reference, "Different RGB", 30)
        live = pixels(command, "HEADLESS-1")
        if live != reference:
            raise ValueError(f"The first picture did not hold for {name}")
        command("wtype", "-s", "150", "-k", "Escape")
        wait(lambda: active() == STUDIO, "Did not return to Studio")
        command("swaymsg", "-q", f'[app_id="{STUDIO}"] kill')
        wait(lambda: active() is None, "Studio window still open")
        if (
            not selected(player, film.name)
            or player.picture(frame) != encoded
            or loop() != limits
        ):
            raise ValueError(f"The film moved while watching {name}")
    return (
        gallery,
        film.name,
        number,
        name,
        frame,
        cut.first + cut.picture,
        hashlib.sha256(live).hexdigest(),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path, help="Trusted selection_kit.py output")
    group = parser.add_mutually_exclusive_group(required=True)
    gallery_options(group)
    for key in ("ten", "weather", "light", "passage"):
        group.add_argument(f"--{key}", dest="gallery", action="store_const", const=key)
    parser.add_argument("--scene", action="append", help="Studio scene basename")
    args = parser.parse_args()
    kit = args.kit.resolve(strict=True)
    shots = illustrations(args.gallery)
    if args.scene and set(args.scene) - shots.keys():
        parser.error("Choose a scene in this programme without the .json extension")
    table = csv.writer(sys.stdout, lineterminator="\n")
    table.writerow(
        (
            "gallery",
            "film",
            "chapter",
            "scene",
            "film_frame",
            "flight_frame",
            "rgb_sha256",
        )
    )
    for scene in args.scene or shots:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with keyboard_desktop(root, root) as env:
                row = handoff(kit, args.gallery, *shots[scene], root, env)
        table.writerow(row)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
