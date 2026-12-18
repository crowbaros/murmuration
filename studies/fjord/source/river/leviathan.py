import numpy as np
from scipy.interpolate import PchipInterpolator


def fairing(rng, count, sections):
    x, *curves = np.transpose(sections)
    t = rng.uniform(x[0], x[-1], 5 * count)
    a, b, *other = PchipInterpolator(x, curves, axis=1)(t)
    width = np.maximum(0, a - b)
    weights = width**0.82
    index = rng.choice(len(t), count, replace=False, p=weights / weights.sum())
    return tuple(v[index] for v in (t, a, b, *other))


def hull(rng, n):
    x, top, keel, beam = fairing(
        rng,
        n,
        [
            [-0.403, 0.003, -0.004, 0.009],
            [-0.359, 0.027, -0.023, 0.022],
            [-0.311, 0.034, -0.031, 0.026],
            [-0.239, 0.048, -0.041, 0.034],
            [-0.166, 0.069, -0.052, 0.046],
            [-0.11, 0.073, -0.069, 0.062],
            [-0.045, 0.084, -0.088, 0.073],
            [0.072, 0.102, -0.117, 0.096],
            [0.154, 0.105, -0.124, 0.104],
            [0.212, 0.096, -0.12, 0.099],
            [0.289, 0.081, -0.099, 0.091],
            [0.35, 0.069, -0.072, 0.084],
            [0.411, 0.06, -0.041, 0.074],
            [0.467, 0.051, -0.013, 0.042],
            [0.493, 0.044, 0.004, 0.027],
            [0.505, 0.035, 0.017, 0.012],
            [0.509, 0.026, 0.026, 0],
        ],
    )
    angle = rng.uniform(0, 2 * np.pi, n)
    radius = rng.random(n) ** 0.337
    flank = radius * np.sin(angle)
    y = (top + keel) * 0.5 + 0.5 * (top - keel) * flank
    z = beam * radius * np.cos(angle)
    jaw = PchipInterpolator(
        [0.238, 0.28, 0.36, 0.47, 0.51], [-0.009, -0.005, 0.001, 0.02, 0.026]
    )(np.clip(x, 0.238, 0.51))
    gap = np.clip((x - 0.237) * 26, 0, 1) * np.clip((0.51 - x) * 23, 0, 1)
    y += 0.0059 * gap * np.tanh((y - jaw) * 629)
    below = (flank < -0.35) & (x > 0.016)
    marks = np.where(below, 0.119, 0.0)
    return np.column_stack([x, y, z, marks])


def dorsal(rng, n):
    y, front, back = fairing(
        rng,
        n,
        [
            [0.048, -0.07, -0.208],
            [0.067, -0.104, -0.174],
            [0.082, -0.131, -0.157],
            [0.093, -0.146, -0.162],
            [0.104, -0.177, -0.177],
        ],
    )
    x = rng.uniform(back, front)
    z = rng.normal(size=n) * (0.0027 + 0.094 * (0.104 - y))
    return np.column_stack([x, y, z, np.full(n, 0.284)])


def flukes(rng, side, n):
    s, leading, trailing = fairing(
        rng,
        n,
        [
            [0, -0.365, -0.415],
            [0.077, -0.352, -0.447],
            [0.23, -0.346, -0.46],
            [0.42, -0.352, -0.471],
            [0.62, -0.385, -0.479],
            [0.79, -0.433, -0.494],
            [0.94, -0.493, -0.519],
            [1, -0.534, -0.534],
        ],
    )
    q = rng.random(n)
    x = leading + q * (trailing - leading) - q**5 * 0.004 * np.sin(53 * s)
    y = 0.043 * s**3 - 0.013 * np.sin(3 * s) - 0.016 * q**2
    y += rng.normal(size=n) * (0.01 - 0.0073 * s)
    return np.column_stack([x, y, side * s * 0.196, np.full(n, 0.43)])


def fin(rng, side, n):
    s, front, back = fairing(
        rng,
        n,
        [
            [0, 0.206, 0.106],
            [0.18, 0.171, 0.097],
            [0.36, 0.153, 0.05],
            [0.53, 0.108, 0.008],
            [0.71, 0.047, -0.044],
            [0.83, -0.003, -0.084],
            [0.94, -0.081, -0.119],
            [1, -0.143, -0.143],
        ],
    )
    q = rng.random(n)
    x = back + q * (front - back) + 0.0057 * q**3 * np.sin(72 * s)
    z = side * (0.068 + 0.248 * s - 0.034 * s**4)
    y = -0.032 + 0.034 * s**2 + 0.026 * (q - 0.5)
    y += rng.normal(size=n) * (0.011 - 0.009 * s)
    return np.column_stack([x, y, z, 0.61 + s * 0.351])


def shoal():
    rng = np.random.default_rng(239761)
    body = np.vstack(
        [
            hull(rng, 26330),
            dorsal(rng, 560),
            flukes(rng, -1, 2810),
            flukes(rng, 1, 2810),
            fin(rng, -1, 2830),
            fin(rng, 1, 2830),
        ]
    )
    assert body.shape == (38170, 4) and np.isfinite(body).all()
    guide = body[:, :3].copy()
    guide[:, 1] += 0.19 * guide[:, 0]
    guide[:, 2] *= 0.621
    return body, guide
