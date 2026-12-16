import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from choreography import FPS, MARKS, SECONDS, framing, membrane
from plumage import BONES, SIZE, pose

CAMERAS = {"Approach": "moving", "Shore": "fixed", "Close": "detail"}
STEPS = list(range(SECONDS * FPS + 1)) + [559, 99, 700, 190, 339]
LIMITS = {
    "position_mm": 0.01,
    "direction_deg": 0.001,
    "lens_deg": 0.0001,
    "focus_mm": 0.01,
    "blink": 0.00001,
    "drift_s": 1e-6,
    "bone_mm": 0.02,
    "bone_deg": 0.02,
    "key_mm": 0.0001,
    "key_deg": 0.0001,
}


def vector(rows):
    return np.array(rows)[:, [0, 2, 1]] * 0.01


def errors(shot, take):
    rows = take["samples"]
    marks = {name: index / FPS for index, name in MARKS.items()}
    if (
        take["duration"] != SECONDS
        or not np.isclose(take["rate"], 1 / FPS, atol=1e-8, rtol=0)
        or take["marks"] != marks
        or [row[0] for row in rows] != STEPS
        or any(len(row) != 10 or set(row[-1]) != BONES.keys() for row in rows)
    ):
        raise ValueError(f"{shot} has a different timeline or skeleton")
    seconds = np.array(STEPS) / FPS
    lenses = [framing(t, CAMERAS[shot]) for t in seconds]
    origin = vector([v.eye for v in lenses])
    target = vector([v.target for v in lenses])
    rays = target - origin
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    directions = np.array([row[2] for row in rows])
    angle = np.rad2deg(2 * np.arctan(18 / np.array([v.focal for v in lenses])))
    focus = np.array([v.focus for v in lenses]) * 0.01
    fov, far, near, blink, sea, sky = np.array([row[3:9] for row in rows]).T
    result = {
        "position_mm": 1000 * np.linalg.norm(origin - [r[1] for r in rows], axis=1),
        "direction_deg": np.rad2deg(
            2 * np.arcsin(np.linalg.norm(directions - rays, axis=1) / 2)
        ),
        "lens_deg": abs(angle - fov),
        "focus_mm": 1000
        * np.maximum(abs(far - focus - 0.046), abs(near - focus + 0.055)),
        "blink": abs(blink - [membrane(t) for t in seconds]),
        "drift_s": np.maximum(abs(sea - seconds), abs(sky - seconds)),
    }
    expected = [pose(t) for t in seconds]
    shift, rotate = [], []
    for name, (pivot, parent) in BONES.items():
        base = (pivot - BONES[parent][0]) * SIZE if parent else pivot
        angles, offsets = zip(
            *(entry.get(name, ((0, 0, 0), (0, 0, 0))) for entry in expected),
            strict=True,
        )
        locations, rotations = zip(*(r[-1][name] for r in rows), strict=True)
        shift.append(1000 * np.linalg.norm((base + offsets) * 0.01 - locations, axis=1))
        original = Rotation.from_euler("xyz", angles, degrees=True)
        observed = Rotation.from_quat(rotations)
        rotate.append(np.rad2deg((original.inv() * observed).magnitude()))
    result["bone_mm"] = np.max(shift, axis=0)
    result["bone_deg"] = np.max(rotate, axis=0)
    for unit in ("mm", "deg"):
        result["key_" + unit] = np.where(np.array(STEPS) % 2, 0, result["bone_" + unit])
    return result


def verify(path):
    data = json.loads(Path(path).read_text())
    if data.keys() != CAMERAS.keys():
        raise ValueError("Missing or unexpected takes")
    report = {}
    for name, take in data.items():
        peak = {}
        for key, values in errors(name, take).items():
            index = int(np.argmax(values))
            value = float(values[index])
            if not np.isfinite(value) or value > LIMITS[key]:
                raise ValueError(
                    f"{name} frame {STEPS[index]} exceeds {key} limit at {value:g}"
                )
            peak[key] = value
        report[name] = peak
    return report
