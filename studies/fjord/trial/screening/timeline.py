import argparse
import csv
import json
import math
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from builds import sha
from visit_trace import STEP, trace
from windows import direction

from . import capture, theatre, witness

SCENES = witness.LONG_RETURN
VISIT = SCENES[0]
DURATION = 20 * 60
PANELS = [[0, 0, 3840, 2160], [3840, 0, 3840, 2160]]
MARKS = witness.VISIT_MARKS
STEPS = tuple(t * VISIT.rate for t in range(STEP // 2, DURATION, STEP))
TITLE = witness.TIMELINE


def films(root):
    views = []
    for key, label in (
        ("long-return", "Panorama"),
        ("long-return-4k", "4K"),
        ("stillness", "Landscape"),
        ("stillness-portrait", "Portrait"),
    ):
        title, scenes = witness.PROGRAMMES[key]
        file = title + ".html"
        if (root / file).is_file():
            views.append(
                {
                    "file": file,
                    "label": label,
                    "start": witness.visit_offset(scenes[0]),
                    "frames": scenes[0].frames,
                    "chapters": [scene.key for scene in scenes],
                }
            )
    return views


def descriptions():
    captions = {}
    with Path(__file__).with_name("moments.csv").open(newline="") as source:
        for record in csv.DictReader(source):
            n = int(record["frame"])
            first = record["title"], record["description"]
            quiet = record["quiet_title"], record["quiet_description"]
            if n in captions or not all(first) or any(quiet) != all(quiet):
                raise ValueError(f"Incomplete or duplicate caption at {n}")
            captions[n] = first, quiet if all(quiet) else first
    if set(captions) != set(MARKS + STEPS):
        raise ValueError("Captions must match the visit frames")
    return captions


def panorama(scene, n):
    plan = scene.shot(scene.cameras[0])
    for key in ("sampling", "shutter", "exposures"):
        plan.pop(key, None)
    return dict(
        plan,
        at=scene.start + n // scene.rate,
        frames=1,
        width=7680,
        height=2160,
        panels=PANELS,
        portrait_area=PANELS[0],
    )


def links(scene, n):
    if n in MARKS:
        time = scene.start + n / scene.rate - 12
        panels = scene.panels
    else:
        time = scene.start + n // scene.rate
        panels = PANELS
    _, _, w, h = panels[0]
    end = (
        "&natural" if scene.natural else ""
    ) + f"&wall=0,0,{2 * w},{h},{2 * w},{h}&portrait=0,0,{w},{h}"
    start = "The%20Fjord.html#"
    return [
        f"{start}from={time}{end}",
        f"{start}lookout&seed=9801&moment=0&from={time}&locked{end}",
    ]


def readings(folder, scene, cap, player, pack):
    run = json.loads((folder / "summary.json").read_bytes())
    expected = {
        "seconds": DURATION,
        "warmup": 60,
        "executable": player,
        "pack": pack,
        "flight": direction(float(scene.start - 60), scene.natural),
    }
    if any(run.get(k) != v for k, v in expected.items()):
        raise ValueError(f"Different flight or build in {folder.name}")
    pair = run["layouts"]["pair"]
    screens = pair["panels"]
    if len(screens) != 2 or pair["cap"] != cap or pair["extra"] != ["--adaptive"]:
        raise ValueError(
            "Expected the adaptive player at the requested cap on two screens"
        )
    for screen, (x, y, width, height) in zip(screens, PANELS, strict=True):
        mode = screen["mode"]
        hz = mode["current_mode"]
        fps = screen["presentation"]["average_fps"]
        if (
            [hz[k] for k in ("width", "height", "refresh")] != [width, height, 60000]
            or mode["rect"] != {"x": x, "y": y, "width": width, "height": height}
            or mode["scale"] != 1
            or mode["transform"] != "normal"
            or not math.isclose(screen["first_world_s"], scene.start, abs_tol=0.5)
            or not math.isclose(
                screen["last_world_s"], scene.start + DURATION, abs_tol=0.5
            )
            or not math.isfinite(fps)
            or fps <= 0
        ):
            raise ValueError("Expected a twenty-minute visit across two 4K60 outputs")
    steps = trace(folder)
    if [r["begin_s"] for r in steps] != list(range(0, DURATION, STEP)):
        raise ValueError("Incomplete timeline")
    ambient = pair["ambient"]
    sensors = pair["sensors"]
    samples = sum(s["samples"] for s in steps)
    total = sum(s["common_ns"] for s in steps)
    same = sum(s["same_ns"] for s in steps)
    if (
        any(
            s["peak_ms"] is None or not 0 <= s["same_ns"] <= s["common_ns"]
            for s in steps
        )
        or not (DURATION - 1) * 1e9 < total < (DURATION + 1) * 1e9
    ):
        raise ValueError("Incomplete presentation feedback")
    if not samples or samples != sensors["samples"] or ambient["samples"] != 60:
        raise ValueError("Incomplete board readings")
    mean = sum(s["mean_w"] * s["samples"] for s in steps) / samples
    idle = ambient["watts"]["mean"]
    above = sensors["estimated_delta_wh"]
    if (
        not 0 <= idle < math.inf
        or not math.isclose(mean, sensors["watts"]["mean"])
        or not math.isclose(above, (mean - idle) * DURATION / 3600, abs_tol=1e-9)
    ):
        raise ValueError("Board readings differ from the recorded power or energy")
    results = [panel["presentation"] for panel in screens]
    for label, panel in zip(
        ("left_intervals", "right_intervals"), results, strict=True
    ):
        if 1 + sum(s[label] for s in steps) != panel["presented"]:
            raise ValueError("Presentation count differs from the recorded flight")
    return {
        "mean": mean,
        "above": above,
        "offset": idle,
        "fps": [p["average_fps"] for p in results],
        "same": 100 * same / total,
        "trace": [[s["mean_w"], s["different_pct"], s["peak_ms"]] for s in steps],
    }, steps


def render(args, scene, n, build):
    tag = "sky" if scene.natural else "inlet"
    png = args.output / "stills/visit" / f"{tag}-{n // scene.rate:04}.png"
    receipt = png.with_suffix(".json")
    plan = panorama(scene, n)
    if not png.exists():
        with TemporaryDirectory(dir=png.parent) as tmp:
            picture = Path(tmp) / png.name
            subprocess.run(
                capture.native_command(args, plan, picture=picture),
                check=True,
                timeout=180,
            )
            with Image.open(picture) as im:
                if im.size != (plan["width"], plan["height"]):
                    raise ValueError(f"Unexpected dimensions for {png.name}")
                im.verify()
            info = {**build, "shot": plan, "sha256": sha(picture)}
            receipt.write_text(json.dumps(info, indent=2) + "\n")
            picture.rename(png)
    if not receipt.is_file() or json.loads(receipt.read_bytes()) != {
        **build,
        "shot": plan,
        "sha256": sha(png),
    }:
        raise ValueError(f"Unrecognised picture or renderer for {png.name}")
    return png


def picture(root, scene, n, captions, png):
    title, caption = captions[n][int(scene.natural)]
    full = png.relative_to(root).as_posix()
    name = root / "stills/visit" / png.with_suffix(".webp").name
    item = {
        "name": title,
        "caption": caption,
        "n": n,
        "img": name.relative_to(root).as_posix(),
        "links": [*links(scene, n), full],
    }
    with Image.open(png) as image:
        if image.size != (scene.size if n in MARKS else (7680, 2160)):
            raise ValueError(f"Wrong aspect or size for {png.name}")
        rgb = image.convert("RGB")
        rgb.resize((1600, 450), Image.Resampling.LANCZOS).save(
            name, quality=94, method=5
        )
        if n in MARKS:
            thumb = name.with_suffix(".small.webp")
            rgb.resize((384, 108), Image.Resampling.LANCZOS).save(
                thumb, quality=90, method=6
            )
            item["thumb"] = thumb.relative_to(root).as_posix()
    return item, {
        "file": full,
        "frame": n,
        "flight": scene.title,
        "sha256": sha(png),
        "webp": sha(name),
    }


def originals(root, scene, build):
    camera = scene.cameras[0]
    movie = root / "films" / (camera.name + ".mp4")
    checks = json.loads((root / "checks" / (camera.name + ".json")).read_bytes())
    expected = {
        "engine": "native",
        "executable": build["binary"],
        "pack": build["pack"],
        "shot": scene.shot(camera),
        "sha256": checks["sha256"],
    }
    if not capture.finished(movie, expected):
        raise ValueError(f"Check the player, pack and recording for {camera.name}")
    pictures = {}
    for n in MARKS:
        path = root / "stills" / f"{camera.name}-{n}.png"
        expected = (
            checks["parts"][str(n)][2] if n < scene.frames else checks["later"][str(n)]
        )
        if sha(path) != expected:
            raise ValueError(f"Unexpected image at {path.name}")
        pictures[n] = path
    return pictures


def assemble(args):
    root = args.output
    build = {"binary": sha(args.binary), "pack": sha(args.pack)}
    captions = descriptions()
    if not (root / "The Long Return.html").is_file():
        raise ValueError("Build The Long Return panorama first")
    (root / "stills/visit").mkdir(parents=True, exist_ok=True)
    images = []
    charts = []
    samples = []
    sources = [originals(root, scene, build) for scene in SCENES]
    for scene in SCENES:
        chart = {"name": scene.title, "runs": [], "moments": [], "points": []}
        if args.runs:
            for cap in (60, 30):
                label = "quiet" if scene.natural else "full"
                course, steps = readings(
                    args.runs / f"visit-{label}-{cap}",
                    scene,
                    cap,
                    build["binary"],
                    build["pack"],
                )
                chart["runs"].append(course)
                samples.extend(
                    {"flight": scene.title, "cap": cap, **step} for step in steps
                )
        charts.append(chart)
    for scene, chart, stills in zip(SCENES, charts, sources, strict=True):
        for n in MARKS + STEPS:
            path = stills[n] if n in stills else render(args, scene, n, build)
            item, proof = picture(root, scene, n, captions, path)
            chart["moments" if n in MARKS else "points"].append(item)
            images.append(proof)
    manifest = {"renderer": build, "images": images}
    (root / "checks/visit.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if args.runs:
        with (root / "checks/trace.csv").open("w", newline="") as file:
            writer = csv.DictWriter(
                file, fieldnames=list(samples[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(samples)
        theatre.page(
            root,
            "timeline.html",
            TITLE,
            charts,
            films=films(root),
        )


def main():
    parser = argparse.ArgumentParser(
        description="Follow the same twenty minutes on the two screens."
    )
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stills-only", action="store_true")
    mode.add_argument("--runs", type=Path)
    assemble(parser.parse_args())


if __name__ == "__main__":
    main()
