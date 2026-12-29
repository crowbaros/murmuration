"""Exercise the film list in a trusted, assembled Review kit on null outputs."""

import argparse
import time
from pathlib import Path

from check_viewer import launch
from selection_kit import GUIDES

# Include a distinctive fragment of each label. A search should not have to
# match a file path, shell command, duration or punctuation.
NAMES = {
    "ridge": "ridge",
    "water": "water",
    "quiet": "quiet",
    "weather": "rain",
    "ten": "ten",
    "light": "light",
    "evening": "evening",
    "last": "last",
    "passage": "passage",
    "openings": "openings",
    "seasons": "seasons",
    "figures": "figures",
    "encounters": "encounters",
}


def menu(player):
    player.send("keypress", "TAB")
    player.wait_binding("ENTER", "console/")
    assert player.get("pause")


def dismiss(player, key, *, paused):
    player.send("keypress", key)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if not player.bound("ENTER", "console/") and player.get("pause") == paused:
            return
        time.sleep(0.02)
    raise AssertionError("Closing the film list changed playback")


def visit(player, folder):
    player.wait_binding("TAB", "programmes")
    player.wait_binding("ENTER", "edit")
    assert player.get("user-data/murmuration-programmes")
    assert Path(player.get("path")).parent == folder
    assert player.get("pause") and player.get("aid") is False
    assert player.get("ab-loop-a") == player.get("ab-loop-b") == "no"
    player.send("keypress", "c", restart=True)
    if folder.name == "evening" and player.bound("j", "jump"):
        player.jump("13:36:10")
        assert round(player.get("time-pos") * 30) == 24490
    if folder.name == "evening":
        player.wait_binding("l", "repeat-turn")
        player.send("keypress", "l")
        player.wait_binding("p", "repeat-picture")
        assert abs(player.get("ab-loop-b") - player.get("ab-loop-a") - 12) < 0.001
    if folder.name == "passage":
        player.send("keypress", "m", restart=True)
        assert player.get("current-ao") == "null"
    if player.bound("l", "repeat-shot"):
        player.send("keypress", "3", restart=True)
        player.send("keypress", "l")
        player.send("keypress", "p", restart=True)
        assert player.get("ab-loop-a") > 0
    frame = round(player.get("time-pos") * 30)
    picture = player.picture(frame)

    def settings():
        return tuple(
            player.get(k) for k in ("path", "vid", "aid", "ab-loop-a", "ab-loop-b")
        )

    before = settings()
    for key in ("ESC", "ENTER"):
        menu(player)
        dismiss(player, key, paused=True)
        assert player.picture(frame) == picture and settings() == before

    player.send("set_property", "pause", False)
    menu(player)
    dismiss(player, "ESC", paused=False)
    assert settings() == before
    print(f"{folder.name} · retained picture {frame}, view, sound and playback")


def check(home):
    films = [name for name in GUIDES if (home / name).is_dir()]
    if len(films) < 2:
        raise ValueError("Choose a kit containing at least two programmes")
    # Review keeps the private socket open as one mpv process replaces
    # another. mpv's next playback-restart confirms the new film is ready.
    with launch(home, viewer=[home / "Review"]) as player:
        for index, name in enumerate(films):
            visit(player, home / name)
            following = films[(index + 1) % len(films)]
            menu(player)
            for key in ("DOWN",) if index == 0 else NAMES[following]:
                player.send("keypress", key)
            player.send("keypress", "ENTER", restart=True)
            assert Path(player.get("path")).parent == home / following
            assert player.get("pause") and player.get("aid") is False
            print(f"{name} → {following} · paused and silent")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    check(parser.parse_args().kit.resolve(strict=True))
