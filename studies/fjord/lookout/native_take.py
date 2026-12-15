import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from choreography import CAMERAS, FPS, SECONDS

sys.path.append(str(Path(__file__).resolve().parents[1] / "trial"))
from builds import sha
from screening.capture import input_video

SIZE = (3840, 1600)
STEPS = FPS * SECONDS
MOMENT = 387108
SEED = 9801


def shot(track):
    if track not in CAMERAS:
        raise ValueError("Unknown lens")
    return {
        "camera": track,
        "cue": "profile" if track == "detail" else "lookout",
        "locked": track == "fixed",
        "size": list(SIZE),
        "rate": FPS,
        "count": STEPS,
        "moment": MOMENT,
        "seed": SEED,
    }


def commands(binary, pack, track, dest):
    plan = shot(track)
    render = [
        binary.resolve(),
        "record",
        "--pack",
        pack.resolve(),
        "--cue",
        plan["cue"],
        "--moment",
        str(plan["moment"]),
        "--seed",
        str(plan["seed"]),
        "--size",
        "x".join(map(str, plan["size"])),
        "--fps",
        str(plan["rate"]),
        "--frames",
        str(plan["count"]),
    ]
    if plan["locked"]:
        render.append("--locked")
    save = [
        *input_video(SIZE, "pipe:0"),
        "-xerror",
        "-filter_threads",
        "2",
        "-map_metadata",
        "-1",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "rgb24",
        "-compression_level",
        "2",
        "-threads",
        "3",
        "-start_number",
        "0",
        dest / "%06d.png",
    ]
    return render, save


def capture(render, save):
    with subprocess.Popen(render, stdout=subprocess.PIPE) as worker:
        try:
            subprocess.run(save, stdin=worker.stdout, check=True, timeout=1800)
            if worker.wait(timeout=60):
                raise subprocess.CalledProcessError(worker.returncode, render)
        finally:
            worker.stdout.close()
            if worker.poll() is None:
                worker.kill()


def fingerprint(hashes):
    if len(hashes) != STEPS or len(set(hashes)) != STEPS:
        raise ValueError("Missing or repeated picture")
    return hashlib.sha256(b"".join(bytes.fromhex(s) for s in hashes)).hexdigest()


def pictures(folder):
    if len(list(folder.glob("*.png"))) != STEPS:
        raise ValueError("Wrong number of images")
    hashes = []
    for n in range(STEPS):
        path = folder / f"{n:06}.png"
        with Image.open(path) as image:
            if image.format != "PNG" or image.size != SIZE or image.mode != "RGB":
                raise ValueError(f"Check frame {n}")
            image.verify()
        hashes.append(sha(path))
    return fingerprint(hashes)


def settings(meta, track):
    if any(meta.get(k) != v for k, v in shot(track).items()):
        raise ValueError("Unmatched native take")
    fields = {
        k: meta[k]
        for k in ("binary", "pack", "moment", "seed", "rate", "count", "size")
    }
    for k in ("binary", "pack", "sequence"):
        if len(meta[k]) != 64 or len(bytes.fromhex(meta[k])) != 32:
            raise ValueError("Expected SHA-256")
    return fields


def record(output, binary, pack, track):
    dest = output / track
    meta = {**shot(track), "binary": sha(binary), "pack": sha(pack)}
    if dest.exists():
        expected = json.loads((dest / "native.json").read_text())
        if expected != {**meta, "sequence": pictures(dest)}:
            raise ValueError(f"Existing {track} take does not match this build")
        return
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as temporary:
        stage = Path(temporary) / track
        stage.mkdir()
        capture(*commands(binary, pack, track, stage))
        meta["sequence"] = pictures(stage)
        if sha(binary) != meta["binary"] or sha(pack) != meta["pack"]:
            raise ValueError("Recording inputs changed")
        (stage / "native.json").write_text(json.dumps(meta, indent=2) + "\n")
        stage.rename(dest)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", type=Path, required=True)
    cli.add_argument("--pack", type=Path, required=True)
    cli.add_argument("--track", choices=CAMERAS)
    args = cli.parse_args()
    for track in [args.track] if args.track else CAMERAS:
        print("Recording", track, flush=True)
        record(args.output, args.binary, args.pack, track)
        print("Verified", track, STEPS, flush=True)


if __name__ == "__main__":
    main()
