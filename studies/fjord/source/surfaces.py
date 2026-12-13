import argparse
from pathlib import Path

import cv2 as cv
import numpy as np

root = Path(__file__).resolve().parents[1]
cache = root / "drafts"
data = root / "inputs"
cv.setNumThreads(6)


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def sky(resolution):
    image = cv.imread(str(data / "kloppenheim_06_puresky_16k.hdr"), -1)
    if resolution != image.shape[1]:
        image = cv.resize(
            image, (resolution, resolution // 2), interpolation=cv.INTER_AREA
        )
    w = image.shape[1]
    a = (np.arange(w, dtype="f") / w - 0.608) * np.float32(2 * np.pi)
    for i in range(0, w // 2, 128):
        q = image[i : i + 128, :, ::-1]
        alt = (0.25 - (i + np.arange(len(q), dtype="f"))[:, None] / w) * np.float32(
            2 * np.pi
        )
        angle = np.cos(a) * np.cos(alt)
        opening = np.exp((angle - 1) * 7.2) * np.exp(-18 * (alt - 0.085) ** 2)
        sun = (
            smooth(-0.04, 0.1, alt)
            * (1 - smooth(0.125, 0.32, alt))
            * np.exp((np.cos(a) - 1) * 6)
        )
        Y = q[:, :, 0] * 0.245 + q[:, :, 1] * 0.675 + q[:, :, 2] * 0.08
        lift = smooth(0.25, 6.0, Y)
        amount = np.clip(0.12 + 0.42 * sun + 0.16 * lift, -1, 1)
        c = q * amount[:, :, None] + Y[:, :, None] * (1 - amount[:, :, None])
        gamma = np.clip((Y + 0.025) ** 0.24, 0.60, 1.68)
        c *= (0.272 * gamma * (0.89 + 0.11 * opening))[:, :, None]
        high_sky = smooth(0.28, 1.26, alt)
        warm = np.clip(0.56 * opening + 0.3 * sun + 0.38 * lift, 0, 1)
        c[:, :, 0] *= 0.48 + 0.50 * warm + 0.11 * high_sky
        c[:, :, 1] *= 0.81 + 0.14 * warm + 0.10 * high_sky
        c[:, :, 2] *= 1.40 - 0.36 * warm + 0.18 * high_sky
        wgt = smooth(-0.14, 0.009, alt)
        c *= (1.0 - 0.46 * smooth(0.22, 0.53, alt) * (1 - smooth(0.5, 1.0, alt)))[
            :, :, None
        ]
        shaft = np.exp(-((a + 0.012) ** 2 / 0.062 + (alt - 0.091) ** 2 / 0.0063))
        c += (
            np.float32([1.62, 0.656, 0.175])
            * shaft[:, :, None]
            * (np.clip(Y * 0.7, 0.28, 1.5)[:, :, None])
        )
        c[:, :, 2] *= 1 - 0.23 * shaft
        q[:, :, :] = c * wgt[:, :, None] + np.array(
            [0.019, 0.038, 0.062], dtype="f"
        ) * (1 - wgt[:, :, None])
    cv.imwrite(str(cache / "Winter light.hdr"), image)


def cliffs():
    for id, title in [("marble_cliff_04", "Gneiss"), ("rock_face_04", "Scree")]:
        src = (
            cv.imread(str(data / (id + "_diff_2k.jpg")), -1)[:, :, ::-1].astype("f")
            / 255
        )
        height = cv.imread(str(data / (id + "_disp_2k.png")), -1).astype("f") / 65535
        ao = cv.imread(str(data / (id + "_ao_2k.jpg")), 0).astype("f") / 255
        value = src.mean(axis=2)
        mean = np.median(value)
        energy = np.clip(value / mean, 0.05, 2.1) ** 1.5 * (0.16 + 0.84 * ao)
        gravel = height - cv.GaussianBlur(height, (0, 0), 3.7)
        grit = cv.GaussianBlur(value, (0, 0), 1.7)
        height = (
            0.5
            + (height - height.mean()) * 0.61
            + gravel * 0.58
            + 0.13 * (value - grit) / mean
            + 0.07 * (ao - 0.95)
        )
        bands = np.stack(
            [np.clip(energy * 0.36, 0, 1), np.clip(height, 0, 1), ao], axis=2
        )
        cv.imwrite(str(cache / (title + ".png")), np.uint16(65535 * bands[:, :, ::-1]))


def waves():
    rng = np.random.default_rng(160920)
    n = 1536
    kx = np.fft.rfftfreq(n, 1 / n)[None, :]
    ky = np.fft.fftfreq(n, 1 / n)[:, None]
    for name, L, peak, spread, direction, bw in [
        ("Fetch", 48, 0.97, 0.47, 0.174, 0.7),
        ("Catspaws", 24, 0.26, 0.62, -0.34, 0.8),
        ("Rills", 9, 0.098, 0.79, 0.40, 0.6),
    ]:
        k = np.maximum(np.hypot(kx, ky), 1e-7)
        angular = (kx * np.sin(direction) + ky * np.cos(direction)) / k
        envelope = np.exp(-0.5 * ((1 - angular**2) / (spread**2)))
        amplitude = np.exp(-0.5 * (np.log(k * peak / L) / bw) ** 2) * envelope / (k * k)
        amplitude[k < 1] = 0
        spec = rng.normal(size=k.shape) + 1j * rng.normal(size=k.shape)
        eta = spec * amplitude
        dx, dy, z = [np.fft.irfft2(eta * p) for p in (kx * 1j, ky * 1j, 1)]
        field = np.stack([dx / dy.std(), dy / dy.std(), z / z.std()], axis=2)
        cv.imwrite(
            str(cache / (name + ".png")),
            np.uint16(65535 * np.clip(0.5 + field[:, :, ::-1] / 9, 0, 1)),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sky", type=int, default=8192)
    a = p.parse_args()
    if a.sky:
        sky(a.sky)
    cliffs()
    waves()
