import numpy as np

NAMES = (
    "Black head",
    "East cape",
    "Blue spur",
    "Rain coast",
    "East wall",
    "Vesper",
    "Hidden channel",
    "Western divide",
    "Inland ice",
    "Needles",
    "Strait",
)


def skyline(root, bins=2048):
    levels = np.zeros((bins, 3), np.float32)
    for i, name in enumerate(NAMES):
        with np.load(root / (name + ".npz")) as data:
            x, y, z = data["P"].reshape(-1, 3).T
            slope = x / (y + 2.21)
            on = (z >= 0) & (np.abs(slope) < 0.5)
            angle = np.floor((slope[on] + 0.5) * bins).astype(int).clip(0, bins - 1)
            column = 0 if i == 0 else 1 if i < 5 else 2
            np.maximum.at(levels[:, column], angle, (z[on] + 5.32) / (y[on] + 2.21))
    spread = np.pad(levels, ((3, 3), (0, 0)), mode="edge")
    ridge = np.maximum.reduce([spread[j : j + bins] for j in range(7)])
    return np.broadcast_to(np.minimum(3 * ridge, 1), (16, bins, 3))
