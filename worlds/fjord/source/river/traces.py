from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
d = ROOT / "drafts"
output = d / "river"
output.mkdir(exist_ok=True)
encounter = np.load(d / "Encounter.npz")
turns = np.load(d / "Turns.npz")["points"]
q = np.arange(-27 * 60, 11 * 60 + 1) / 60.0
flight = []
t = q + 34.3
late = encounter["sec"]
active = np.clip(t, late[0], late[-1])
p = CubicSpline(late, encounter["position"])(active)
v = CubicSpline(late, encounter["attitude"])(active)
g = Rotation.from_matrix(encounter["look"]).as_euler("xyz")
look = CubicSpline(late, np.unwrap(g, axis=0))(active)
p += np.maximum(t - late[-1], 0.0)[:, None] * encounter["velocity"][-1]
flight.append(np.column_stack([p, v, look]))
for i, (raw, passage) in enumerate(zip(turns, [28.3, 30.8], strict=True)):
    segment = CubicSpline((np.arange(len(raw)) - 12) * 0.1, raw)
    t = q + passage
    p = segment(t)
    speed = segment(t, 1)
    acc = segment(t, 2)
    heading = np.unwrap(np.arctan2(speed[:, 1], speed[:, 0]))
    climb = -np.arctan2(speed[:, 2], np.linalg.norm(speed[:, :2], axis=1))
    cross = -acc[:, 0] * np.sin(heading) + acc[:, 1] * np.cos(heading)
    bank = np.arctan2(-cross, np.maximum(3.0, 9.81 + acc[:, 2])).clip(-1.05, 1.05)
    attitude = np.column_stack([bank, climb, heading])
    local = np.column_stack(
        [
            -0.742 * bank,
            -0.04 + 0.051 * np.sin(q * 2.06),
            -0.131 * bank + 0.057 * np.sin(3.42 * q + i),
        ]
    )
    flight.append(np.column_stack([p, attitude, local]))
data = np.float32(flight)
assert data.shape == (3, 2281, 9)
assert np.all(np.isfinite(data))
assert np.allclose(data[0, 27 * 60, :3], [1.219853, 8.470505, 6.539639], atol=1.0e-5)
data.tofile(output / "tracks.bin")
print("Reference paths", data.shape)
