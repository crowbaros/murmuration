import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from engine import HERE, PROJECT, check_log, editor, flags, settings


def inputs(drafts, river):
    items = [
        river / f"{subject}.{ext}"
        for subject in ["roost", "ledge"]
        for ext in ["bin", "ao"]
    ]
    items.extend([river / "rock.webp", drafts / "Winter light.hdr"])
    items.extend(
        drafts / (name + ".png")
        for name in ["Gneiss", "Scree", "Fetch", "Catspaws", "Rills"]
    )
    for path in items:
        if not path.is_file():
            raise FileNotFoundError(path.name)


def inspect(assets):
    report = json.loads((assets / "import.json").read_text())

    def entry(name):
        return report[f"/Game/Vigil/{name}.{name}"]

    if entry("Listen")["length"] != 12 or entry("Witness")["materials"] != [
        "Mantle",
        "Flights",
        "Bill",
        "Eye",
        "Orbit",
        "Legs",
        "Ice",
    ]:
        raise ValueError("Check the skeleton, animation and material slots")
    if any(
        entry(name)["compression"] != "BC7"
        for name in ["Shale", "Slate", "Filaments", "Snowline", "Ripples"]
    ):
        raise ValueError("Check the imported texture channels")
    materials = json.loads((assets / "materials.json").read_text())
    names = json.loads((assets / "scene.json").read_text())
    for subject in ("Banks", "Horizon", "Firth", "Stone", "Witness"):
        if not all(materials.get(k) for k in entry(subject)["materials"]):
            raise ValueError(subject)
    if not {"Banks", "Horizon", "Firth", "Perch", "Stone", "Watch"}.issubset(names):
        raise ValueError("Incomplete map")
    print(f"{len(names)} actors and {len(materials)} materials", flush=True)


def build(source, root, drafts, river, jobs):
    editor(source)
    tools = source / "Engine/Build/BatchFiles/Linux/Build.sh"
    command = source / "Engine/Binaries/Linux/UnrealEditor-Cmd"
    if not tools.is_file() or not os.access(command, os.X_OK):
        raise ValueError("Missing Linux build tools or UnrealEditor-Cmd")
    inputs(drafts, river)
    if root.is_relative_to(HERE) or root.is_relative_to(source):
        raise ValueError(
            "Choose a new working directory outside the engine and project template"
        )
    common = flags(root, jobs)
    root.mkdir(parents=True)
    profile = settings(root)
    for directory in ["Config", "Source"]:
        shutil.copytree(HERE / "Lookout" / directory, root / "Lookout" / directory)
    project = root / PROJECT
    shutil.copyfile(HERE / PROJECT, project)
    logs = root / "logs"
    logs.mkdir()

    def run(task, cmd, *, unreal=False, limit=3600):
        print(f"Building {task}", flush=True)
        log = logs / (task + ".log")
        with log.open("x") as stream:
            result = subprocess.run(
                cmd,
                env=profile if unreal else None,
                check=False,
                cwd=source if unreal else HERE,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=limit,
            )
        if result.returncode:
            raise RuntimeError(f"{task} failed. See {log.name}")
        if unreal:
            check_log(log)

    run(
        "editor",
        [
            "bash",
            tools,
            "LookoutEditor",
            "Linux",
            "Development",
            f"-Project={project}",
            "-NoUBA",
            "-NoXGE",
            "-NoDebugInfo",
            "-NoHotReload",
            f"-MaxParallelActions={jobs}",
        ],
        unreal=True,
        limit=14400,
    )
    assets = root / "assets"
    blender = [
        "blender",
        "--background",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        str(jobs),
        "--python-exit-code",
        "1",
        "--python",
    ]
    run("sculpt", [*blender, HERE / "sculpt.py", "--", river, assets])
    run("shore", [*blender, HERE / "shore.py", "--", drafts, assets])
    run("air", [sys.executable, HERE / "air.py", drafts, river, assets])
    for task in ["sitting", "surface", "light"]:
        run(
            task,
            [
                command,
                project,
                "-run=pythonscript",
                f"-script={HERE / (task + '.py')}",
                "-nullrhi",
                *common,
            ],
            unreal=True,
        )
    inspect(assets)
    if not (project.parent / "Content/Vigil/TheShore.umap").is_file():
        raise RuntimeError("Missing scene")
    config = project.parent / "Config/DefaultEngine.ini"
    config.write_text(
        config.read_text().replace("/Engine/Maps/Entry", "/Game/Vigil/TheShore")
    )
    print("Open Lookout/Lookout.uproject to view Vigil/TheShore")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("engine", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("drafts", type=Path)
    cli.add_argument("--river", type=Path)
    cli.add_argument("--jobs", type=int, default=6)
    args = cli.parse_args()
    river = args.river or args.drafts / "river"
    build(
        args.engine.resolve(),
        args.output.resolve(),
        args.drafts.resolve(),
        river.resolve(),
        args.jobs,
    )


if __name__ == "__main__":
    main()
