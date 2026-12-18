import argparse
import hashlib
import json
import struct
import tempfile
import zlib
from pathlib import Path

SCENE = Path(__file__).resolve().parent.parent
ASSETS = Path(__file__).with_name("fjord.assets").read_text(encoding="utf-8").splitlines()
MIB = 1024 * 1024


def build(folder, destination, *, legacy=False):
    credits = (SCENE / "source/ReadMe.txt").read_text(encoding="utf-8").split("\nCredits\n")[1]
    info = {
        "version": 1,
        "title": "The Fjord · Vulkan study",
        "treatment": "Blender surfaces, volumetric noise, meshes and path data adapted for native flight. Procedural modelling and choreography by Murmuration contributors with OpenAI GPT-6.3-astra in Codex. A private portrait informed the posture. No reference pixels included.",
        "credits": credits,
        "landscape": json.loads((SCENE / "inputs/files.json").read_text(encoding="utf-8")),
        "moon": json.loads((SCENE / "inputs/lunar.json").read_text(encoding="utf-8")),
        "files": [],
    }
    if not legacy:
        info.update(
            version=2,
            id="murmuration.fjord",
            pack_version=1,
            title="The Fjord",
            required_capabilities=["fjord.v1"],
            dependencies=[],
            licence="CC-BY-4.0",
            attribution="Murmuration contributors",
        )
    sections = []
    remaining = 160 * MIB
    for name in ASSETS:
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"expected a local file for {name}")
        with path.open("rb") as f:
            data = f.read(min(32 * MIB, remaining) + 1)
        if not 0 < len(data) <= min(32 * MIB, remaining):
            raise ValueError(f"invalid size for {name}")
        remaining -= len(data)
        packed = zlib.compress(data, 3)
        sections.append(packed)
        info["files"].append(
            {
                "name": name,
                "size": len(data),
                "packed": len(packed),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    manifest = json.dumps(info, ensure_ascii=False, indent=2).encode()
    if len(manifest) > 65536 or 12 + len(manifest) + sum(map(len, sections)) > 96 * MIB:
        raise ValueError("pack exceeds the player budget")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary) / "fjord"
        with stage.open("wb") as f:
            f.write(b"FJORD01\n")
            f.write(struct.pack("<I", len(manifest)))
            f.write(manifest)
            f.writelines(sections)
        print(
            hashlib.sha256(stage.read_bytes()).hexdigest(),
            stage.stat().st_size,
            destination.name,
        )
        stage.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build an offline Fjord pack")
    parser.add_argument("folder", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--legacy", action="store_true", help="write the Phase II manifest")
    args = parser.parse_args()
    build(args.folder, args.destination, legacy=args.legacy)
