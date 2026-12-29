"""Find a saved scene in the trusted Review kit's recordings."""

import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from long_visit import FLOCK_TAKES, FPS
from selections import Scene, evening_view, films_for


def locate(scene, programmes):
    """Match the full opening and an exact frame. Prefer uninterrupted flight."""
    from scene import capture_time

    time = capture_time(scene.mark) if scene.mark is not None else 0
    frame = round(time * FPS)
    if frame / FPS != time:
        raise ValueError("This time falls between film frames. Open it in Studio.")
    opening = replace(scene, mark=None)
    if "evening" in programmes:
        track = evening_view(opening)
        if track and frame < FLOCK_TAKES["evening"].seconds * FPS:
            return "evening", track, frame
    for name in programmes:
        if name == "evening":
            continue
        for track, film in enumerate(films_for(name)[1], 1):
            length = film.seconds * FPS
            for i, cut in enumerate(film.cuts):
                offset = frame - cut.first
                if 0 <= offset < length and opening == replace(
                    cut.opening.scene, mark=None
                ):
                    return name, track, i * length + offset
    raise ValueError(
        "This view and time are outside these recordings. Open the scene in Studio."
    )


def read(player, path):
    """Let the matching native player check the file, pack and flight version."""
    if not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("Choose a small Fjord scene file.")
    result = subprocess.run(
        [player, "scene", "--replay", path.absolute()],
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
    )
    if result.returncode:
        raise ValueError("Choose a valid scene saved with this edition of Studio.")
    return Scene.from_opening(result.stdout)


if __name__ == "__main__":
    player, path, *names = sys.argv[1:]
    try:
        name, track, frame = locate(read(Path(player), Path(path)), names)
    except (OSError, ValueError, subprocess.SubprocessError) as problem:
        sys.exit(str(problem))
    print(f"{name}:{track}:{frame:05d}")
