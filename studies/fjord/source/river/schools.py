import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from birds import far
from path import enter, leave
from shape import C, N, start

out = Path(__file__).resolve().parents[2] / "drafts/river"
out.mkdir(exist_ok=True)
rng = np.random.default_rng(841814)
order = rng.permutation(N)
body = np.column_stack([C, (np.arange(N) >= start).astype(float)])
a = np.column_stack([body, enter, leave])[order]
scale = np.array([28672] * 4 + [5500] * 8)
assert abs(a * scale).max() < 32766
birds = np.rint(a * scale).astype("<i2")
assert birds.shape == (38170, 12)
birds.tofile(out / "school.bin")
print("Great Crow", len(birds), "individuals")

vertices, triangles = far()
with (out / "scouts.bin").open("wb") as file:
    np.uint32([len(vertices), len(triangles)]).tofile(file)
    np.float32(vertices).tofile(file)
    np.uint16(triangles).tofile(file)
