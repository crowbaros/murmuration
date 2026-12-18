import hashlib
import json
import struct
import sys
import tempfile
import zlib
from pathlib import Path

SCENE = Path(__file__).resolve().parent.parent
NAMES = {
    "webp": "stone soundings weather reflection wind rock moon cape spur fronds skerries relief",
    "bin": "clouds tracks school scouts spruce narrows divide stands cliff groves tide witness outlier roost ledge unfold",
    "ao": "witness outlier roost ledge",
}


def build(folder, destination):
    credits = (SCENE / "source/ReadMe.txt").read_text().split("\nCredits\n")[1]
    info = {
        "version": 1,
        "title": "The Fjord · Vulkan study",
        "treatment": "Blender surfaces, volumetric noise, meshes and path data adapted for native flight. Procedural modelling and choreography by Murmuration contributors with OpenAI GPT-6.3-astra in Codex. A private portrait informed the posture. No reference pixels included.",
        "credits": credits,
        "landscape": json.loads((SCENE / "inputs/files.json").read_text()),
        "moon": json.loads((SCENE / "inputs/lunar.json").read_text()),
        "files": [],
    }
    sections = []
    for ext, names in NAMES.items():
        for stem in names.split():
            name = f"{stem}.{ext}"
            data = (folder / name).read_bytes()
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
    if len(sys.argv) != 3:
        sys.exit("usage: python3 assets.py drafts/river Fjord.pack")
    build(Path(sys.argv[1]), Path(sys.argv[2]))
