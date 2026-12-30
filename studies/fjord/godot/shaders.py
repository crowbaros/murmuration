import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "engine"))
compiler = importlib.import_module("compile")


def prepare():
    out = HERE / "runtime"
    out.mkdir(exist_ok=True)
    (out / ".gdignore").touch()
    block, _, size = compiler.declarations()
    textures = {
        key: compiler.program(out, key, block, flip_y=False) for key in compiler.STAGES
    }
    (out / "layout.json").write_text(
        json.dumps({"size": size, "textures": textures}, indent=2)
    )
    for stage in ("vert", "frag"):
        name = f"filter.{stage}"
        compiler.stage(out / name, (HERE / "filters" / name).read_text())


if __name__ == "__main__":
    prepare()
