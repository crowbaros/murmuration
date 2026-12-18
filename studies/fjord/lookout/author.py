import argparse
import json
import shutil
import subprocess
from pathlib import Path

from engine import HERE, PROJECT, check_log, editor, flags, settings
from timeline import SHOTS

PLUGINS = ("SequencerScripting", "LevelSequenceEditor")


def prepare(stage, root):
    if root.is_relative_to(stage) or root.is_relative_to(HERE):
        raise ValueError("Use a separate working directory for the editor")
    source = stage / PROJECT
    project = root / PROJECT
    for path in (
        source,
        source.parent / "Binaries/Linux/libUnrealEditor-Lookout.so",
        source.parent / "Content/Vigil/TheShore.umap",
    ):
        if not path.is_file():
            raise FileNotFoundError(path.name)
    data = json.loads(source.read_bytes())
    group = data["Plugins"]
    for name in PLUGINS:
        entry = next((p for p in group if p["Name"] == name), None)
        if entry is None:
            entry = {"Name": name}
            group.append(entry)
        entry.update(Enabled=True, TargetAllowList=["Editor"])
    root.mkdir(parents=True)
    project.parent.mkdir()
    shutil.copyfile(HERE / "first_light.py", root / "first_light.py")
    for name in ("Binaries", "Config", "Content", "Source"):
        shutil.copytree(source.parent / name, project.parent / name)
    project.write_text(json.dumps(data, indent=2) + "\n")
    config = project.parent / "Config/DefaultEngine.ini"
    config.write_text(
        config.read_text().replace("/Engine/Maps/Entry", "/Game/Vigil/TheShore")
    )
    preferences = config.with_name("DefaultEditorSettings.ini")
    if not preferences.exists():
        shutil.copyfile(HERE / "Lookout/Config" / preferences.name, preferences)
    return project


def run(source, stage, root, jobs, check, scrub):
    interactive = editor(source)
    if root.is_relative_to(source):
        raise ValueError("Keep the project outside the engine")
    command = source / "Engine/Binaries/Linux/UnrealEditor-Cmd"
    common = flags(root, jobs)
    project = root / PROJECT if check else prepare(stage, root)
    if not project.is_file():
        raise FileNotFoundError(project.name)
    env = settings(root)
    actions = ["check"] if check else ["create", "check"]
    if scrub:
        actions.append("scrub")
    for action in actions:
        log = root / (action + ".log")
        if action == "scrub":
            launch = [
                interactive,
                project,
                "-RenderOffscreen",
                f"-ExecutePythonScript={HERE / 'sequence.py'}",
            ]
        else:
            launch = [
                command,
                project,
                "-run=pythonscript",
                f"-script={HERE / 'sequence.py'}",
            ]
        env["LOOKOUT_SEQUENCE"] = action
        with log.open("w") as out:
            result = subprocess.run(
                [*launch, "-nullrhi", *common],
                check=False,
                cwd=command.parent,
                env=env,
                stdout=out,
                stderr=subprocess.STDOUT,
                timeout=1200,
            )
        if result.returncode:
            raise RuntimeError(f"Sequencer {action} failed. See {log.name}")
        text = check_log(log)
        for title in SHOTS.values():
            if f"Lookout {action} {title} complete" not in text:
                raise RuntimeError(f"Missing {title} in {log.name}")
    print("Open Vigil/Shots in Lookout/Lookout.uproject")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--scrub", action="store_true")
    args = parser.parse_args()
    run(
        args.engine.resolve(),
        args.stage.resolve(),
        args.output.resolve(),
        args.jobs,
        args.check,
        args.scrub,
    )


if __name__ == "__main__":
    main()
