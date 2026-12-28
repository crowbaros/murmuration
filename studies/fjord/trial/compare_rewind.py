"""Check live retakes against every intervening draw, before video compression."""

import argparse
import csv
import hashlib
import json
import re
import sys
from contextlib import ExitStack
from dataclasses import dataclass, replace
from pathlib import Path

from builds import sha
from check_guide import flight_frames
from late_picture import (
    CANVAS,
    FPS,
    STRIDE,
    capture_time,
    command,
    opening,
    pixels,
    rgb,
    run,
)
from replay_pixels import differences


@dataclass(frozen=True)
class Retake:
    folder: Path
    view: str
    mark: str
    first: int
    player: str

    @property
    def pause(self):
        return self.first + FPS


def retake(player, pack, folder, pack_hash):
    info = json.loads((folder / "flight.json").read_bytes())
    view = info["view"]
    if view not in ("moving", "shore") or info["pack"] != pack_hash:
        raise ValueError("Expected the same pack and one of the two live cameras")
    if not re.fullmatch("[a-f0-9]{64}", info["player"]):
        raise ValueError("Missing the live player digest")
    scene = folder / "scene.json"
    if not scene.is_file():
        raise ValueError("This visit returned no replayable scene")
    saved = scene.read_bytes()
    mark = json.loads(saved)["mark"]
    at = capture_time(mark) * FPS
    if abs(round(at) - at) > 1e-7:
        raise ValueError("The mark is between pictures")
    expected = replace(opening(view), mark=mark)
    if run(player, pack, expected.opening()) != saved:
        raise ValueError("The marked scene differs from this opening")
    if run(player, pack, ["scene", "--replay", str(scene)]) != saved:
        raise ValueError("This player cannot replay the saved scene")

    with (folder / "preview.rgba").open("rb") as clip:
        picture = clip.read(STRIDE)
        if clip.seek(0, 2) != FPS * STRIDE:
            raise ValueError("Expected one second of encoder input")
    if (
        picture != pixels(folder / "F12.png")
        or picture != pixels(folder / "same.png")
        or rgb(picture) != (folder / "earlier.rgb").read_bytes()
    ):
        raise ValueError("The clip, F12, held picture and mirrors disagree")
    if (folder / "paused.rgb").stat().st_size != STRIDE * 3 // 4:
        raise ValueError("Incomplete pause")
    return Retake(folder, view, mark, round(at), info["player"])


def paused_picture(folder):
    # Screenshots carry RGB only. Compare colour and omit alpha from both hashes.
    data = (folder / "paused.rgb").read_bytes()
    picture = bytearray(STRIDE)
    for channel in range(3):
        picture[channel::4] = data[channel::3]
    return picture


def compare(visits, reference, player_hash):
    """Read each flight once, even when two retakes overlap."""
    with ExitStack() as stack:
        streams = [
            stack.enter_context((v.folder / "preview.rgba").open("rb")) for v in visits
        ]
        for index, frame in reference:
            for number, (visit, stream) in enumerate(
                zip(visits, streams, strict=True), 1
            ):
                if not visit.first <= index <= visit.pause:
                    continue
                pause = index == visit.pause
                if pause:
                    actual = paused_picture(visit.folder)
                    expected = bytearray(frame)
                    expected[3::4] = bytes(STRIDE // 4)
                else:
                    actual = stream.read(STRIDE)
                    expected = frame
                if len(actual) != STRIDE or len(expected) != STRIDE:
                    raise ValueError("Incomplete comparison frame")
                changed, peak, alpha = (
                    (0, 0, 0) if expected == actual else differences(expected, actual)
                )
                yield {
                    "visit": number,
                    "view": visit.view,
                    "mark": visit.mark,
                    "frame": index,
                    "source": "pause" if pause else "clip",
                    "reference_player": player_hash,
                    "live_player": visit.player,
                    "reference_sha256": hashlib.sha256(
                        rgb(frame) if pause else frame
                    ).hexdigest(),
                    "live_sha256": hashlib.sha256(
                        rgb(actual) if pause else actual
                    ).hexdigest(),
                    "changed_pixels": changed,
                    "peak_rgb": peak,
                    "changed_alpha": alpha,
                }
        for stream in streams:
            if stream.read(1):
                raise ValueError("Unused clip pictures")


def trial(player, pack, folders, output):
    pack_hash = sha(pack)
    visits = [retake(player, pack, folder, pack_hash) for folder in folders]
    view = visits[0].view
    if any(visit.view != view for visit in visits):
        raise ValueError("Choose one camera and spectacle schedule per flight")
    wanted = {i for v in visits for i in range(v.first, v.pause + 1)}
    args = ["record", *opening(view).arguments(), "--size", CANVAS]

    def progress(index, count):
        print(f"{index}/{count}", file=sys.stderr, flush=True)

    frames = flight_frames(
        command(player, pack, args), wanted, STRIDE, continuous=True, progress=progress
    )
    count = changes = 0
    for row in compare(visits, frames, sha(player)):
        if not count:
            writer = csv.DictWriter(output, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        count += 1
        changes += int(row["changed_pixels"] != 0)
    if count != len(visits) * (FPS + 1):
        raise ValueError("Missing a comparison")
    print(f"{changes} of {count} pictures differed", file=sys.stderr)
    return int(bool(changes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument(
        "folders", type=Path, nargs="+", help="complete late_picture visits"
    )
    args = parser.parse_args()
    sys.exit(
        trial(args.player.resolve(), args.pack.resolve(), args.folders, sys.stdout)
    )
