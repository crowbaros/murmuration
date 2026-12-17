import json
import math

from measure import players
from playback import CUES, MOMENTS, validate
from report import cadence, rows
from shots import UHD
from windows import feedback_log, review

from .shots import RATE


def peaks(answers, origin, frames):
    bars = [None] * math.ceil(4 * frames / RATE)
    previous = None
    intervals = []
    for world, tick in answers:
        offset = world - origin
        if not 0 <= offset < frames / RATE or tick is None:
            continue
        if previous is not None:
            index = min(round(offset * RATE), frames - 1)
            gap = (tick - previous) / 1e6
            slot = math.floor(offset * 4)
            if bars[slot] is None or gap > bars[slot][1]:
                bars[slot] = [index, gap]
            intervals.append((index, gap))
        previous = tick
    stats = cadence(intervals, RATE)
    return {
        "bars": bars,
        "intervals": stats["intervals"],
        "over": stats["over_125"],
        "p99": stats["interval_ms"]["p99"],
    }


def observations(root, summary, run):
    panel = run["panel"]
    mode = panel["mode"]
    current = mode["current_mode"]
    size = current["width"], current["height"]
    if size != UHD or current["refresh"] != RATE * 1000:
        raise ValueError("Expected a 4K60 output")
    take = root / f"{run['cue']}-uhd-{run['engine']}"
    table = take / "samples/windows.csv"
    stamps = take / "samples/feedback.csv"
    warm, duration = summary["warmup"], summary["seconds"]
    (measured,) = review(table, [mode], RATE, warm, duration, stamps)
    pipelines = validate(
        measured,
        (take / "runtime.log").read_text(),
        run["cue"],
        warm,
        duration,
        at=summary.get("at", 0),
    )
    if json.loads(json.dumps(measured)) != panel or pipelines != run["pipelines"]:
        raise ValueError("Live playback records differ from the summary")
    submitted = {(0, int(r["frame"]), int(r["submission"])): r for r in rows(table)}
    feedback, _ = feedback_log(stamps, submitted)
    begin = float(next(iter(submitted.values()))["elapsed_ms"]) + 1000 * warm
    for key, row in submitted.items():
        if begin <= float(row["elapsed_ms"]) < begin + 1000 * duration:
            stamp = feedback[key]
            yield float(row["world_s"]), stamp[0] if stamp is not None else None


def visit(films, root, digest):
    summary = json.loads((root / "summary.json").read_text())
    if summary["pack"] != digest or summary["hz"] != RATE:
        raise ValueError("Expected 60 Hz feedback for the film pack")
    engines = players(summary.get("unreal"))
    runs = {}
    for run in summary["runs"]:
        cue, engine = run["cue"], run["engine"]
        if cue not in CUES or engine not in engines or run["size"] != "uhd":
            raise ValueError("Expected single-output 4K playback trials")
        if engine in runs.setdefault(cue, {}):
            raise ValueError("Repeated live playback trial")
        runs[cue][engine] = run
    matched = {}
    for item in films:
        cue = item["id"]
        if cue not in runs:
            continue
        if item["cue"] != cue or item["moment"] != MOMENTS[cue]:
            raise ValueError("The film and playback use different world times")
        if runs[cue].keys() != set(engines) or not all(
            e in item["versions"] for e in engines
        ):
            raise ValueError("Incomplete film or playback set")
        matched[cue] = {
            e: peaks(
                observations(root, summary, runs[cue][e]),
                item["moment"] + item["at"],
                item["frames"],
            )
            for e in engines
        }
    if not matched:
        raise ValueError("No films match the supplied playback trial")

    spec = {
        key: value for key, value in summary.items() if key not in ("runs", "seconds")
    }
    spec.setdefault("at", 0)
    return spec, summary["seconds"], matched


def attach(films, root, digest, *, repeats=()):
    paths = [root, *repeats]
    if len({p.resolve() for p in paths}) != len(paths):
        raise ValueError("Expected a separate directory for each playback visit")
    settings, duration, first = visit(films, root, digest)
    more = []
    for path in repeats:
        other, seconds, sample = visit(films, path, digest)
        if other != settings or sample.keys() != first.keys():
            raise ValueError(
                "The playback visits use different builds, timing or shots"
            )
        more.append((seconds, sample))
    for item in films:
        cue = item["id"]
        if cue in first:
            item["pacing"] = first[cue]
            item["measured"] = duration
            item.pop("repeats", None)
            if more:
                item["repeats"] = [
                    {"seconds": seconds, "pacing": graphs[cue]}
                    for seconds, graphs in more
                ]
