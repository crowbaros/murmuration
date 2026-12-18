import argparse
import base64
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from frames import project_point, read_frames, sample_flight
from plumage import identifiers
from shots import UHD, Shot

TURN = 85
SIZE = (224, 144)
PASSES = (
    Shot("moon", "", 91280, 982 + (307 - TURN) / 60, frames=96, paced=True),
    Shot(
        "sweep",
        "passage",
        691,
        4 + (291 - TURN) / 60,
        locked=True,
        frames=96,
        paced=True,
    ),
)


def profile(bird, view):
    x, y = project_point(bird["uCentre"][:3], view, UHD)
    return 3000 < x < 3600 and 200 < y < 500


def focus(bird, view):
    axis = np.array(bird["uBody"][:3])
    scalar = bird["uBody"][3]
    head = np.array([0.266, 0, 0.067])
    offset = head + 2 * np.cross(axis, np.cross(axis, head) + scalar * head)
    centre = bird["uCentre"]
    x, y = project_point(centre[:3] + centre[3] * offset, view, UHD)
    left, top = round(x) - 110, round(y) - 69
    if not (0 <= left <= UHD[0] - SIZE[0] and 0 <= top <= UHD[1] - SIZE[1]):
        raise ValueError("The frame cuts through the tracked crop")
    return left, top


def track(frames, turn=TURN):
    anchor = frames[turn]
    (target,) = (
        bird
        for bird in anchor["cast"]
        if bird["uPassing"][0] == 1 and profile(bird, anchor["common"]["uView"])
    )
    locations = []
    for i, frame in enumerate(frames):
        age = target["uPassing"][3] + (i - turn) / 60
        (subject,) = (
            bird
            for bird in frame["cast"]
            if bird["uPassing"][0] == 1
            and bird["uCentre"][3] == target["uCentre"][3]
            and abs(bird["uPassing"][3] - age) < 1e-7
        )
        locations.append(focus(subject, frame["common"]["uView"]))
    return locations


def render(player, shot, positions, still):
    binary, pack = player
    command = [binary, "record", "--pack", pack, *shot.native()]
    crops = []
    for i, frame in enumerate(read_frames(command, shot.size, shot.frames)):
        x, y = positions[i]
        width, height = SIZE
        crops.append(Image.fromarray(frame[y : y + height, x : x + width, :3]))
        if i == TURN:
            Image.fromarray(frame[:, :, :3]).save(still)
    return crops


def webp(image, **options):
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", **options)
    return "data:image/webp;base64," + base64.b64encode(buffer.getvalue()).decode()


def pair(left, right):
    if left.size != SIZE or right.size != SIZE:
        raise ValueError("Incomplete profile")
    joined = Image.new("RGB", (SIZE[0] * 2, SIZE[1]))
    joined.paste(left)
    joined.paste(right, (SIZE[0], 0))
    return webp(joined, lossless=True, method=3)


def compare(scene, builds, output):
    identities = identifiers(builds)
    output.mkdir(parents=True)
    clips = {}
    tracks = {}
    for shot in PASSES:
        positions = track(sample_flight(scene, shot))
        tracks[shot.name] = {"shot": shot.request(), "positions": positions}
        sequences = {}
        for name, player in builds.items():
            still = output / f"{shot.name}-{name}.png"
            sequences[name] = render(player, shot, positions, still)
        with Image.open(output / f"{shot.name}-feathered.png") as view:
            wide = view.resize((1440, 810), Image.Resampling.LANCZOS)
        clips[shot.name] = {
            "bounds": [
                100 * value / extent
                for value, extent in zip(
                    (*positions[TURN], *SIZE), UHD * 2, strict=True
                )
            ],
            "wide": webp(wide, quality=96, method=5),
            "frames": [
                pair(a, b)
                for a, b in zip(sequences["trial"], sequences["feathered"], strict=True)
            ],
        }
    if identities != identifiers(builds):
        raise ValueError("Player or pack changed during recording")
    record = {"builds": identities, "tracks": tracks, "size": SIZE, "turn": TURN}
    (output / "profiles.json").write_text(json.dumps(record, indent=2) + "\n")
    template = Path(__file__).with_suffix(".html").read_text()
    (output / "The glance.html").write_text(
        template.replace("__TRACKS__", json.dumps({"turn": TURN, "clips": clips}))
    )


def main():
    parser = argparse.ArgumentParser()
    for name in (
        "trial",
        "trial_pack",
        "feathered",
        "feathered_pack",
        "scene",
        "output",
    ):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    builds = {
        "trial": (args.trial, args.trial_pack),
        "feathered": (args.feathered, args.feathered_pack),
    }
    compare(args.scene, builds, args.output)


if __name__ == "__main__":
    main()
