import importlib
import json
import re
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "engine"))
compiler = importlib.import_module("compile")
SLOTS = re.compile(r"OpDecorate (%\d+) Binding (\d+)")
LOCATION = re.compile(r"OpDecorate (%\d+) Location (\d+)")
VARIABLE = re.compile(r"(%\d+) = OpVariable %\d+ (Input|Output)")
ENTRY = "main_00000000_00000000"


def vertex_input(m):
    location, _, name = m.groups()
    if name in {"aNormal", "aBend", "aSpread", "aPlane"}:
        return (
            f"layout(location={location}) in uvec4 raw{name};\n"
            f"#define {name} vec4(ivec4(raw{name} << 24) >> 24)"
        )
    return compiler.input_cast(m)


def prepare_stage(path, layers, pixel):
    source = subprocess.check_output(["spirv-dis", "--raw-id", path], text=True)
    places = dict(VARIABLE.findall(source))
    direction = "Output" if pixel else "Input"
    mask = sum(
        1 << int(n)
        for name, n in LOCATION.findall(source)
        if places.get(name) == direction
    )
    bindings = sorted(int(n) for _, n in SLOTS.findall(source))
    if len(bindings) != len(set(bindings)):
        raise ValueError(f"Overlapping descriptors in {path}")
    source = SLOTS.sub(
        lambda m: f"OpDecorate {m[1]} Binding {bindings.index(int(m[2]))}", source
    )
    source = re.sub(r"DescriptorSet \d+", f"DescriptorSet {int(pixel)}", source)
    source, count = re.subn(r'(OpEntryPoint \w+ %\d+) "main"', rf'\1 "{ENTRY}"', source)
    if count != 1:
        raise ValueError(f"Expected a single main entry point in {path}")
    data = subprocess.check_output(
        ["spirv-as", "--target-env", "vulkan1.1", "--preserve-numeric-ids", "-o", "-"],
        input=source.encode(),
    )
    if data.count(ENTRY.encode()) != 1:
        raise ValueError(f"Ambiguous entry point in {path}")
    crc = zlib.crc32(data)
    entry = f"main_{len(data):08x}_{crc:08x}"
    path.write_bytes(data.replace(ENTRY.encode(), entry.encode()))
    subprocess.run(["spirv-val", "--target-env", "vulkan1.1", path], check=True)
    return {
        "crc": crc,
        "mask": mask,
        "bindings": [layers[n] if n else "uniforms" for n in bindings],
    }


def prepare(out):
    out.mkdir(exist_ok=True, parents=True)
    block, _, size = compiler.declarations()
    sources = {
        key: compiler.program(
            out,
            key,
            block,
            vertex_input=vertex_input
            if key in {"flight", "rest", "bank", "divide"}
            else compiler.input_cast,
        )
        for key in compiler.STAGES
    }
    screen = compiler.body("screen.vert").replace("gl_VertexID", "gl_VertexIndex")
    for key, sample in [
        ("reduce", "vec2(uv.x, 1.-uv.y)"),
        ("display", "uv"),
    ]:
        compiler.stage(
            out / f"{key}.vert", "#version 450\nlayout(location=0) " + screen
        )
        result = "vec4(c.rgb,1.)" if key == "display" else "c"
        compiler.stage(
            out / f"{key}.frag",
            f"""#version 450
layout(set=1,binding=1) uniform sampler linearMap;
layout(set=1,binding=3) uniform texture2D source;
layout(location=0) in vec2 uv;
layout(location=0) out vec4 colour;
void main() {{
    vec4 c=textureLod(sampler2D(source,linearMap),{sample},0.);
    colour={result};
}}
""",
        )
        sources[key] = {1: "clamp", 3: "source"}
    programs = {
        key: {
            ext: prepare_stage(out / f"{key}.{ext}.spv", layers, ext == "frag")
            for ext in ("vert", "frag")
        }
        for key, layers in sources.items()
    }
    layout = {"size": size, "programs": programs}
    (out / "layout.json").write_text(json.dumps(layout, indent=2) + "\n")
    return layout


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
