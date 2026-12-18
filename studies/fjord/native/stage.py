"""Stage a pinned Fjord pair for local Linux testing. Never install or update one."""

import argparse
import hashlib
import json
import os
import re
import select
import shutil
import subprocess
import tarfile
import time
from pathlib import Path

import notices

HERE = Path(__file__).resolve().parent
READY = b"murmuration/1 ready\n"


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def check_record(record):
    if not re.fullmatch("[0-9a-f]{40}", record["revision"]):
        raise ValueError("expected a full source revision")
    if (
        any(
            not isinstance(record.get(k), str) or not record[k].strip()
            for k in ("compiler", "target")
        )
        or type(record.get("registry_packages")) is not int
        or record["registry_packages"] <= 0
    ):
        raise ValueError("expected a native build record")
    for filename in ("Cargo.lock", "fjord", "Fjord.pack"):
        if not re.fullmatch("[0-9a-f]{64}", record[filename]):
            raise ValueError(f"invalid SHA-256 for {filename}")
    if digest(HERE / "Cargo.lock") != record["Cargo.lock"]:
        raise ValueError("wrong source lockfile")


def greeting(player):
    with subprocess.Popen(
        [player, "watch", "--desktop-v1"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        bufsize=0,
    ) as child:
        try:
            limit = time.monotonic() + 2
            reply = b""
            while len(reply) < len(READY):
                left = limit - time.monotonic()
                if left <= 0 or not select.select([child.stdout], [], [], left)[0]:
                    raise ValueError("desktop greeting timed out")
                data = os.read(child.stdout.fileno(), len(READY) - len(reply))
                if not data or not READY.startswith(reply + data):
                    raise ValueError("expected the v1 desktop greeting")
                reply += data
            # EOF before a start record must cancel without opening a window.
            tail, _ = child.communicate(timeout=2)
            if tail or child.returncode:
                raise ValueError("invalid desktop cancellation")
        finally:
            if child.poll() is None:
                child.kill()


def check_player(folder):
    player = folder / "fjord"
    manifest = subprocess.check_output([player, "inspect"], timeout=30)
    scene = json.loads(manifest)
    if not isinstance(scene, dict) or (
        scene.get("version"),
        scene.get("id"),
        scene.get("pack_version"),
    ) != (
        2,
        "murmuration.fjord",
        1,
    ):
        raise ValueError("expected the first offline Fjord edition")
    greeting(player)
    (folder / "Fjord.json").write_bytes(manifest)


def publish(folder, pins):
    temporary = folder / "pending"
    temporary.write_text(pins)
    for path in folder.iterdir():
        with path.open("rb") as stream:
            os.fsync(stream.fileno())
    directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
        temporary.rename(folder / "pair.sha256")
        os.fsync(directory)
    finally:
        os.close(directory)


def stage(record, player, pack, folder):
    check_record(record)
    folder = folder.absolute()
    folder.mkdir(mode=0o700)
    try:
        pins = ""
        for filename, source in (("fjord", player), ("Fjord.pack", pack)):
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"expected a regular file for {filename}")
            dest = folder / filename
            shutil.copyfile(source, dest)
            if digest(dest) != record[filename]:
                raise ValueError(f"wrong digest for {filename}")
            pins += f"{record[filename]}  {filename}\n"

        (folder / "fjord").chmod(0o700)
        check_player(folder)
        notices.collect(HERE, record, folder)
        shutil.copyfile(HERE.parents[2] / "LICENSE", folder / "LICENSE")
        shutil.copyfile(HERE / "Cargo.lock", folder / "Cargo.lock")
        if digest(folder / "Cargo.lock") != record["Cargo.lock"]:
            raise ValueError("lockfile changed while staging")
        (folder / "edition.json").write_text(json.dumps(record, indent=2) + "\n")
        publish(folder, pins)
    except BaseException:
        shutil.rmtree(folder)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="trusted build record")
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="new directory in private storage")
    args = parser.parse_args()
    try:
        stage(json.loads(args.record.read_text()), args.player, args.pack, args.output)
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        subprocess.SubprocessError,
        tarfile.TarError,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
