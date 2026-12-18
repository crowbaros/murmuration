import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from check_loft import CAMERAS, verify
from choreography import FPS, MARKS, SECONDS, framing, membrane

HERE = Path(__file__).resolve().parent
ART = (
    "Witness.fbx",
    "Stone.fbx",
    "Firth.fbx",
    "Horizon.fbx",
    "Banks.fbx",
    "Filaments.png",
    "North.png",
    "Slate.png",
    "Gneiss.png",
    "Shale.png",
    "Ripples.png",
    "Snowline.png",
    "Skylight.hdr",
)


def gesture():
    end = SECONDS * FPS
    cameras = {}
    for title, track in CAMERAS.items():
        frames = range(0, end + 1, 10) if track == "moving" else [0]
        cameras[title] = [[i / FPS, *framing(i / FPS, track)] for i in frames]
    blinks = [
        [i / FPS, membrane(i / FPS)]
        for i in range(end + 1)
        if i in (0, end) or any(membrane(j / FPS) > 0 for j in (i - 1, i, i + 1))
    ]
    marks = {name: i / FPS for i, name in MARKS.items()}
    return {"cameras": cameras, "blinks": blinks, "marks": marks}


def settings(name):
    if name.endswith(".fbx"):
        options = {
            "meshes/generate_lods": "false",
            "meshes/force_disable_compression": "true",
            "animation/fps": str(FPS),
            "fbx/importer": "0",
            "fbx/naming_version": "2",
        }
        if name == "Witness.fbx":
            options["_subresources"] = (
                '{"nodes":{"PATH:AnimationPlayer":{"optimizer/enabled":false}}}'
            )
        return "scene", options
    return "texture", {
        "compress/mode": "0",
        "detect_3d/compress_to": "0",
        "mipmaps/generate": "true",
        "process/fix_alpha_border": "false",
    }


def prepare(assets, root):
    if root.resolve().is_relative_to(HERE) or root.resolve().is_relative_to(
        assets.resolve()
    ):
        raise ValueError("Choose a fresh destination outside the template and assets")
    for name in ART:
        if not (assets / name).is_file():
            raise FileNotFoundError(name)
    root.mkdir(parents=True)
    study = root / "Lookout"
    shutil.copytree(
        HERE / "godot", study, ignore=shutil.ignore_patterns(".godot", "*.uid")
    )
    (study / "takes").mkdir()
    (study / "art").mkdir()
    for name in ART:
        shutil.copyfile(assets / name, study / "art" / name)
        importer, options = settings(name)
        lines = ["[remap]", "", f'importer="{importer}"', "", "[params]", ""]
        lines.extend(f"{key}={value}" for key, value in options.items())
        (study / "art" / (name + ".import")).write_text("\n".join(lines) + "\n")
    (study / "tools/gesture.json").write_text(json.dumps(gesture()) + "\n")
    return study


def build(binary, assets, root):
    version = subprocess.check_output(
        [binary, "--version"], text=True, timeout=15
    ).strip()
    if not version.startswith("4.8.stable."):
        raise ValueError("Use the stable release of Godot 4.8")
    study = prepare(assets, root)
    env = dict(os.environ)
    for key in (
        "DISPLAY",
        "WAYLAND_DISPLAY",
        "SWAYSOCK",
        "I3SOCK",
        "DBUS_SESSION_BUS_ADDRESS",
    ):
        env.pop(key, None)
    for key in (
        "HOME",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
        "XDG_STATE_HOME",
    ):
        folder = root / "profile" / key
        folder.mkdir(parents=True)
        env[key] = str(folder)

    def run(label, *arguments):
        log = root / (label + ".log")
        with log.open("x") as stream:
            result = subprocess.run(
                [
                    binary,
                    "--headless",
                    "--path",
                    study,
                    "--audio-driver",
                    "Dummy",
                    *arguments,
                ],
                check=False,
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=480,
            )
        contents = log.read_text()
        if result.returncode or "ERROR:" in contents or "WARNING:" in contents:
            raise RuntimeError(f"Godot {label} failed. See {log.name}")

    run("import", "--import")
    run("assembly", "--script", "tools/assemble.gd")
    run("samples", "--script", "tools/sample.gd", "--", root / "poses.json")
    report = {"version": version, "maximum_errors": verify(root / "poses.json")}
    (root / "check.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print("Lookout.tscn · three cameras and six bones checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("godot", type=Path)
    parser.add_argument("assets", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.godot.resolve(), args.assets.resolve(), args.output.resolve())
