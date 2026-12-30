from pathlib import Path

import numpy as np
from shape import (
    N,
    locate,
    normal,
    project,
    rng,
    smooth,
    start,
    uniform,
    wingpose,
)

A = wingpose(15.25)
X, Y, Z = A.T


def mix(a, b, t):
    return a + (b - a) * t


def unit(x):
    return x[:, None]


def build_order(dest, template):
    perm = np.arange(len(dest))
    tar = np.arange(len(dest))

    def assign(low, high, level):
        if high - low < 7:
            return
        axis = np.argmax(
            np.ptp(template[tar[low:high]], axis=0)
            + np.ptp(dest[perm[low:high]], axis=0)
        )
        for q, p in [(template, tar), (dest, perm)]:
            ids = p[low:high]
            p[low:high] = ids[np.argpartition(q[ids, axis], len(ids) // 2)]
        m = (high + low) // 2
        assign(low, m, level + 1)
        assign(m, high, level + 1)

    assign(0, len(dest), 0)
    return tar[np.argsort(perm)]


def latent():
    v = np.stack(
        [
            np.tanh(normal(N) * 0.61),
            rng.normal(size=N) * 0.87,
            rng.normal(size=N) * 0.77,
            uniform(-1, 1, N),
        ],
        axis=1,
    )
    return v


def flowing(t, sample, side):
    u, r, s, w = sample.T
    if side < 0:
        q = t - 7.3
        b = 3.15 * u - 0.42 * q + 0.30 * np.sin(q * 0.52 + u * 1.7) + 0.2 * s
        g = 1 - 0.59 * u**2
        k = -0.82 * q + u * 2.9 + r * 0.24
        m = r * np.cos(k) - s * np.sin(k)
        n = r * np.sin(k) + s * np.cos(k)
        dx = 119 * u + 9 * g * m + 9 * np.sin(1.55 * b) + 4 * w
        dy = (
            -11
            + 19 * np.sin(q * 0.32)
            - 23 * np.sin(b)
            + 8 * np.cos(1.83 * b + 0.26 * q)
        )
        dy += g * (
            m * (8.4 + 5 * np.sin(b - 0.48))
            + 3.3 * np.sin(n * 1.08 + 0.6 * b)
            + w * 1.85
        )
        dz = 40 * np.sin(u * 3.65 + 0.45 * q) + 36 * g * n + 27 * w
        dx += 7 * np.sin(0.8 * m + 2.8 * u - 0.56 * q)
        dy += 5 * np.sin(0.32 * n + 1.54 * q + u * 7)
        return np.stack([dx, dy, dz], axis=1)
    q = t - 22
    b = 3.73 * u + q * 0.42 - 0.18 * r
    a = 2.54 * u - 0.51 * q + np.pi
    g = 0.85 - 0.45 * u**2
    m = r * np.sin(a) + s * np.cos(a)
    n = -r * np.cos(a) + s * np.sin(a)
    dd = np.tanh((w + 0.3 * u) * 9)
    dx = 131 * u + 14 * np.sin(b * 0.98) + g * 8.7 * m + 10 * dd
    dy = -7 + 18 * np.cos(0.27 * q + u * 3.8) + 18 * np.sin(b * 0.62 - 0.7 * q)
    dy += (
        dd * (15 + 17 * np.sin(u * 2.5 - 0.33 * q + 1.4))
        + g * (n * (9 + 5 * np.sin(u * 5 + q * 0.53)))
        + 3.6 * np.sin(m + u * 7 - 0.82 * q)
    )
    dz = 30 * np.sin(u * 2 - 0.3 * q) + 44 * m + dd * 44 + 13.5 * w
    return np.stack([dx, dy, dz], axis=1)


enter = latent()
leave = latent()
enter = enter[build_order(A, flowing(10.9, enter, -1))]
leave = leave[build_order(A, flowing(20.1, leave, 1))]
motion = rng.normal(size=(N, 3))
signal = rng.random(N)
wandering = signal**29
owner = np.arange(N)
wing = owner >= start
vresp = normal(N).clip(-2.2, 2.2)
delay = (
    -0.50 * np.clip(X / 56, -1, 1) + vresp * 0.28 + 0.39 * np.sin(Z * 0.052 + Y * 0.04)
)
rise = 8.75 + delay + wandering * 2
ready = 14.5 + delay + 0.38 * wing
release = (
    18.05
    - 0.72 * (abs(Z) / 123) ** 1.4
    + vresp * 0.37
    - wandering * 1.8
    - 0.77 * smooth(0, 1, np.maximum(X, 0) / 94)
)
through = 23.65 + delay * 0.69
east = (X + 0.17 * Z + 12 * vresp) > np.quantile(X + 0.17 * Z + 12 * vresp, 0.746)
crossing = latent()[east]
crossing = crossing[build_order(A[east], flowing(11.6, crossing, -1))]


def approach(t):
    u, r, s, w = crossing.T
    b = 3.8 * u - 0.61 * t + 0.23 * w
    a = 0.418 * t + 3.73 * u + 0.12 * r
    m = s * np.cos(a) - r * np.sin(a)
    n = s * np.sin(a) + r * np.cos(a)
    g = 1 - 0.68 * u * u
    dx = 417.0 - 32.5 * t + 60.0 * u + 4.3 * m + 6 * np.cos(b) + 2 * w
    dy = (
        11
        + 12 * np.sin(b + 0.5)
        + 11 * np.cos(u * 2 + 0.82 * t)
        + g * (m * (5.4 + 3 * np.cos(b)) + 3.7 * np.sin(n * 0.92 - 2.0 * b))
    )
    dz = 791.0 - 10.25 * t + 16.0 * m + 23.0 * np.cos(b * 0.85) + 13 * w
    return np.stack([dx, dy, dz], axis=1)


def course(t, wide=False):
    arrival = smooth(rise, ready, t)
    release_fraction = smooth(release, through, t)
    target = wingpose(np.clip(t, 11.9, 19.90))
    target[:, 0] += 1.75 * np.sin(0.92 * t + Z * 0.055 + X * 0.07)
    target[:, 1] += 1.6 * np.cos(1.2 * t + Y * 0.08 + Z * 0.063)
    target[:, 2] += 2.5 * np.sin(Z * 0.07 + X * 0.07 - 1.4 * t)
    east_target = target[east] + locate(t)
    dest = target
    if t < 16.4:
        cruise = flowing(t, enter, -1)
        dest = mix(cruise, dest, unit(arrival))
    if t > 15.3:
        cruise = flowing(t, leave, 1)
        dest = mix(dest, cruise, unit(release_fraction))
    if wide and t < 15.0:
        fraction = smooth(
            8.2 + 0.36 * delay[east],
            13.62 + 0.32 * delay[east] + wandering[east] * 0.64,
            t,
        )
        dest[east] = mix(approach(t), east_target, unit(fraction)) - locate(t)
    dest += motion * unit(0.96 + wandering * 21)
    dest += np.stack(
        [
            0.51 * np.cos(1.3 * t + signal * 62),
            0.48 * np.sin(1.61 * t + signal * 140),
            0.71 * np.cos(1.5 * t + signal * 821),
        ],
        axis=1,
    )
    dest += locate(t)
    left = ~east if wide else slice(None)
    dest[left, 0] += -98 * (1 - smooth(-3, 7.7, t))
    dest[:, 0] += 64 * smooth(24, 32, t)
    dest[left, 1] += -18 * (1 - smooth(-1, 5, t))
    if wide:
        dest[:, 0] += 10.5 * smooth(11.0, 15.0, t) + 12.7 * np.logaddexp(0.0, t - 22.5)
        dest[:, 1] += smooth(21.0, 26.0, t) * (
            17.0 + 11.0 * np.sin(0.62 * t + leave[:, 0] * 5.3)
        )
    lens = project(dest)
    eye = project(
        np.array([[59.7, 22.5 + 22.3 + 2.7 * np.sin((t - 14.4) * 0.84), 629]])
        + locate(t)
        - np.array([0, 22.5, 650])
    )[0]
    if wide:
        eye[0] += 10.5 * smooth(11.0, 15.0, t) * 2.85 * 1080 / 630
    dx = (lens[:, 0] - eye[0]) / 17
    dy = (lens[:, 1] - eye[1]) / 14
    amount = 0.42 * smooth(12.94, 14.8, t) * (1 - smooth(16.9, 18, t))
    r2 = dx * dx + dy * dy
    a = np.exp(-0.28 * r2) * amount / np.sqrt(0.012 + r2)
    dest[:, 0] += dx * a * 4.6
    dest[:, 1] -= dy * a * 3.52
    return dest


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[1] / "drafts"
    with (folder / "wide-guides.bin").open("wb") as f:
        np.int32([N, 12, 408]).tofile(f)
        for j in range(408):
            np.float32(course(j / 12 - 1, True)).tofile(f)
