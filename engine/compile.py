import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "worlds/fjord/source/river"
STAGES = {
    "coast": ("screen", "coast", ""),
    "nimbus": ("screen", "nimbus", ""),
    "focus": ("screen", "focus", ""),
    "trim": ("screen", "trim", ""),
    "birds": ("birds", "birds", ""),
    "shadow": ("birds", "penumbra", "PENUMBRA"),
    "scouts": ("birds", "scouts", "SMALL_GROUP"),
    "spray": ("spray", "spray", ""),
    "flight": ("witness", "witness", ""),
    "rest": ("roost", "witness", "ROOST"),
    "reef": ("skerries", "skerries", ""),
    "canopy": ("canopy", "canopy", ""),
    "divide": ("divide", "divide", ""),
    "stratus": ("screen", "stratus", ""),
    "bank": ("narrows", "narrows", ""),
    "pines": ("narrows", "narrows", "SPRUCE"),
    "torrent": ("whitewater", "whitewater", ""),
}
# Only these fragments use the extra seasonal material parameters. Keep the
# original modules intact so an older scene still has the same identity.
SEASONAL = ("coast", "divide", "bank", "pines", "reef", "canopy")
UNIFORM = re.compile(r"^uniform (\w+) (\w+)(?:\[(\d+)\])?;", re.MULTILINE)
VARYING = re.compile(r"^(?:(?:centroid|flat) )?(?:in|out) \w+ (\w+);", re.MULTILINE)
INPUT = re.compile(r"^layout\(location = (\d+)\) in (vec\d) (\w+);", re.MULTILINE)


def body(name):
    return re.sub(
        r'^#include "([a-z_]+\.glsl)"$',
        lambda m: (SOURCE / m[1]).read_text(),
        (SOURCE / name).read_text(),
        flags=re.MULTILINE,
    )


def module(name):
    script = (SOURCE / (name + ".mjs")).read_text()
    script = re.sub(
        r"^import\s*\{[^}]*\}\s*from\s*'[^']*'", "", script, flags=re.MULTILINE
    )
    parts = re.fullmatch(r"(.*)\nexport (\{[^}]+\})\s*", script, re.DOTALL)
    if not parts:
        raise ValueError(f"Unsupported module {name}")
    exports = parts[2]
    if name == "transport":
        exports = exports[:-1] + ", light }"
    return f"const {exports} = (()=>{{{parts[1]}\nreturn {exports}\n}})();"


def choreography():
    names = "calendar weather framing inspection alongside kin treeline cove narrows divide crosswind gathering falls promontory last director currents flight lookout vigil transport"
    return (
        "\n".join(module(name) for name in names.split())
        + "\n"
        + (HERE / "script/frame.js").read_text()
    )


def input_cast(m):
    location, kind, name = m.groups()
    if name in ("aVertex", "aFeather"):
        return m[0]
    prefix = "u" if name in ("aLight", "aSky") else "i"
    size = "vec4" if name == "aLift" else kind
    return f"layout(location={location}) in {prefix}{size} raw{name};\n#define {name} {kind}(raw{name})"


def declarations():
    types = {}
    for path in sorted(SOURCE.iterdir()):
        if path.suffix not in (".vert", ".frag", ".glsl"):
            continue
        for kind, name, count in UNIFORM.findall(path.read_text()):
            if types.setdefault(name, (kind, count)) != (kind, count):
                raise ValueError(f"Inconsistent type for {name}")
    fields = {}
    block = ["layout(std140, set=0, binding=0) uniform Frame {"]
    slot = 0
    for name, (kind, count) in sorted(types.items()):
        if kind.startswith("sampler"):
            continue
        fields[name] = slot
        extent = f"[{count}]" if count else ""
        block.append(f"    layout(offset={slot * 16}) {kind} {name}{extent};")
        slot += int(count or 1)
    if "uSeason" in types:
        raise ValueError("uSeason is reserved for the native seasonal variants")
    fields["uSeason"] = slot
    block.extend(
        [
            "#ifdef SEASONAL",
            f"    layout(offset={slot * 16}) vec4 uSeason;",
            "#endif",
            "};",
        ]
    )
    return "\n".join(block), fields, (slot + 1) * 16


def stage(path, source):
    path.write_text(source)
    binary = path.with_suffix(path.suffix + ".spv")
    subprocess.run(["glslc", "--target-env=vulkan1.1", path, "-o", binary], check=True)
    subprocess.run(
        [
            "spirv-opt",
            "--eliminate-dead-functions",
            "--eliminate-dead-code-aggressive",
            "--eliminate-dead-variables",
            binary,
            "-o",
            binary,
        ],
        check=True,
    )
    subprocess.run(["spirv-val", "--target-env", "vulkan1.1", binary], check=True)
    listing = subprocess.check_output(["spirv-dis", binary], text=True)
    return set(map(int, re.findall(r"OpDecorate %\w+ Binding (\d+)", listing)))


def shared_header():
    header = body("common.glsl")
    header = re.sub(r"^(#version|precision).*\n", "", header, flags=re.MULTILINE)
    header = header.replace(
        "a += dot(a, a.yzx + 33.33);",
        """
    vec3 b = a.yzx + 33.33;
    a += fma(a.z, b.z, fma(a.y, b.y, a.x * b.x));""",
    )
    return header


def bird_vertex():
    source = body("birds.vert")
    for i, expr in enumerate(("id * .53", "id * .77", ".731 * id")):
        if source.count(expr) != 1:
            raise ValueError("Missing bird seed " + expr)
        source = source.replace(expr, "aKey." + "xyz"[i])
    return source


def survey(out, block):
    source = bird_vertex()
    functions = source[source.index("float envelope(") : source.index("void main()")]
    main = source.split("    float id = float(gl_InstanceID);", 1)[1]
    flight = main.split("#ifdef PENUMBRA", 1)[0]
    if "absolutePosition" not in flight:
        raise ValueError("Incomplete survey")
    header = shared_header()
    samplers = [
        f"layout(set=2,binding={i}) uniform {k} {n};"
        for i, (k, n, _) in enumerate(UNIFORM.findall(header))
        if k.startswith("sampler")
    ]
    code = "\n".join(
        [
            "#version 450",
            "#define STEERING_BANK",
            block,
            *samplers,
            UNIFORM.sub("", header),
            (HERE / "survey.glsl").read_text(),
            functions,
            """void main() {
    uint id = gl_GlobalInvocationID.x;
    if (id * 13u >= words.length()) return;
    loadInstance(id);
""",
            flight,
            """
    vec2 screen = cameraAt(project(p));
    paths[id*2u] = vec4(absolutePosition, live ? strength : t);
    paths[id*2u+1u] = vec4(screen.x, 1.-screen.y, p.y, h.x);
}
""",
        ]
    )
    stage(out / "survey.comp", code)


def program(out, name, block, *, flip_y=True, vertex_input=input_cast):
    vert, frag, define = STAGES[name]
    header = shared_header()
    parts = {
        "vert": header + body(vert + ".vert"),
        "frag": header + body(frag + ".frag"),
    }
    if vert == "birds":
        parts["vert"] = "layout(location=7) in vec3 aKey;\n" + header + bird_vertex()
    pair = "\n".join(parts.values())
    varyings = sorted(set(VARYING.findall(parts["vert"])))
    samplers = {n: k for k, n, _ in UNIFORM.findall(pair) if k.startswith("sampler")}
    prefix = ["#version 450", "#extension GL_EXT_spirv_intrinsics : require", block]
    if vert == "birds":
        prefix.append("#define STEERING_BANK")
    if define:
        prefix.append("#define " + define)
    bindings = {1: "clamp", 2: "repeat"}
    for idx, address in bindings.items():
        prefix.append(f"layout(set=1,binding={idx}) uniform sampler {address}Map;")
    for idx, (key, kind) in enumerate(sorted(samplers.items()), 3):
        bindings[idx] = key
        mode = "repeat" if key in ("uGust", "uRock", "uWeather") else "clamp"
        prefix.append(
            f"layout(set=1,binding={idx}) uniform texture{kind[-2:]} raw{key};"
        )
        prefix.append(f"#define {key} {kind}(raw{key},{mode}Map)")
    used = set()
    for ext, text in parts.items():
        text = UNIFORM.sub("", text)
        text = INPUT.sub(vertex_input, text)

        def location(m, ext=ext):
            attachment = ext == "frag" and m[0].startswith("out ")
            slot = 0 if attachment else varyings.index(m[1])
            return f"layout(location={slot}) {m[0]}"

        text = VARYING.sub(location, text)
        text = text.replace("gl_InstanceID", "gl_InstanceIndex").replace(
            "gl_VertexID", "gl_VertexIndex"
        )
        if ext == "vert":
            text = text.replace("void main()", "void projectScene()")
            direction = "gl_Position.y = -gl_Position.y;" if flip_y else ""
            text += (
                "\nvoid main() { projectScene(); "
                + direction
                + " gl_Position.z = (gl_Position.z + gl_Position.w) * .5; }\n"
            )
            text = "spirv_decorate(11,0) out vec4 scenePosition;\n" + text.replace(
                "gl_Position", "scenePosition"
            )
        used.update(stage(out / f"{name}.{ext}", "\n".join(prefix) + "\n" + text))
    return {i: bindings[i] for i in sorted(used) if i}


def centroid_locations(out, name):
    slots = []
    for stage, direction in (("vert", "out"), ("frag", "in")):
        source = (out / f"{name}.{stage}").read_text()
        pattern = rf"^layout\(location=(\d+)\) centroid {direction} "
        slots.append(sorted(re.findall(pattern, source, re.MULTILINE), key=int))
    if slots[0] != slots[1]:
        raise ValueError(f"Centroid inputs and outputs differ in {name}")
    return slots[0]


def prepare(out):
    out.mkdir(parents=True, exist_ok=True)
    (out / "flight.js").write_text(choreography())
    block, fields, size = declarations()
    survey(out, block)
    textures = {key: program(out, key, block) for key in STAGES}
    (out / "layout.json").write_text(
        json.dumps({"size": size, "fields": fields, "textures": textures}, indent=2)
    )
    code = [
        f"pub const UNIFORM_BYTES: usize = {size};",
        "pub const SHADERS: &[Shader] = &[",
    ]
    alternate = out / "seasons"
    alternate.mkdir(exist_ok=True)
    for name, slots in textures.items():
        seasonal = "None"
        if name in SEASONAL:
            bindings = program(alternate, name, "#define SEASONAL\n" + block)
            if bindings != slots or centroid_locations(
                alternate, name
            ) != centroid_locations(out, name):
                raise ValueError(f"Seasonal bindings differ in {name}")
            seasonal = f'Some(include_bytes!("seasons/{name}.frag.spv"))'
        centroids = ", ".join(centroid_locations(out, name))
        entries = ", ".join(f'({i}, "{key}")' for i, key in slots.items())
        code.append(
            f'Shader {{ name: "{name}", vertex: include_bytes!("{name}.vert.spv"), fragment: include_bytes!("{name}.frag.spv"), seasonal: {seasonal}, centroids: &[{centroids}], bindings: &[{entries}] }},'
        )
    code.append("];")
    code.append("fn offset(key: &str) -> Option<usize> { match key {")
    code.extend(f'    "{key}" => Some({4 * i}),' for key, i in fields.items())
    code.append("    _ => None, } }")
    (out / "shaders.rs").write_text("\n".join(code))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
