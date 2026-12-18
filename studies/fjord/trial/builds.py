import hashlib
from pathlib import Path

GODOT = Path(__file__).resolve().parents[1] / "godot"


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def scene_hash():
    digest = hashlib.sha256()
    for pattern in (
        "*.gd",
        "*.tscn",
        "project.godot",
        "*.gdextension",
        "runtime/*.spv",
        "runtime/layout.json",
    ):
        for path in sorted(GODOT.glob(pattern)):
            digest.update(path.relative_to(GODOT).as_posix().encode() + b"\0")
            digest.update(bytes.fromhex(sha(path)))
    return digest.hexdigest()


def unreal_build(binary):
    root = binary.parents[2]
    shaders = root / "Content/Fjord"
    archive = root / "Content/Paks"
    digest = hashlib.sha256()
    files = [
        shaders / "layout.json",
        *sorted(shaders.glob("*.spv")),
        *sorted(archive.glob("*.pak")),
    ]
    if not any(p.suffix == ".spv" for p in files) or not any(
        p.suffix == ".pak" for p in files
    ):
        raise ValueError("Expected a staged Unreal build with shaders and a cooked map")
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode() + b"\0")
        digest.update(bytes.fromhex(sha(path)))
    return {
        "executable": sha(binary),
        "bridge": sha(binary.with_name("libfjord_unreal.so")),
        "project": digest.hexdigest(),
    }


def player_builds(args):
    result = {
        "pack": sha(args.pack),
        "native": sha(args.binary),
        "godot": sha(args.godot),
        "bridge": sha(GODOT / "runtime/libfjord_godot.so"),
        "project": scene_hash(),
    }
    if args.unreal:
        result["unreal"] = unreal_build(args.unreal)
    return result
