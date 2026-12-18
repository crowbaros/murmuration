import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from path import build_order, enter, leave
from shape import C, N

from awakening import visage
from leviathan import shoal
from scouts import scout
from silhouette import landmark

out = Path(__file__).resolve().parents[2] / "drafts/river"
out.mkdir(exist_ok=True)
rng = np.random.default_rng(841814)
order = rng.permutation(N)
body = landmark()
whale, guide = shoal()
whale = whale[build_order(C, guide)]
a = np.column_stack([body, enter, leave, whale, visage()])[order]
scale = np.array([28000] * 4 + [5500] * 8 + [28672] * 4 + [120000] * 3 + [32000])
assert abs(a * scale).max() < 32766
birds = np.rint(a * scale).astype("<i2")
assert birds.shape == (38170, 20)
birds.tofile(out / "school.bin")
print("Great Crow, Leviathan and Awakening", len(birds), "individuals")

vertices, triangles = scout()
with (out / "scouts.bin").open("wb") as file:
    np.uint32([len(vertices), len(triangles)]).tofile(file)
    np.float32(vertices).tofile(file)
    np.uint16(triangles).tofile(file)
