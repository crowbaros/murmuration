from pathlib import Path

import cv2 as cv
import numpy as np
import OpenEXR

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "drafts"
PLACE = DRAFTS / "horizon"
OUT = DRAFTS / "river"
OUT.mkdir(exist_ok=True)
cv.setNumThreads(6)


def save(name, value, quality):
    data = OUT / (name + ".webp")
    if not cv.imwrite(
        str(data),
        value[:, :, ::-1] if value.ndim == 3 else value,
        [cv.IMWRITE_WEBP_QUALITY, quality],
    ):
        raise RuntimeError(data)
    print(name, value.shape, round(data.stat().st_size / 1024), "KiB", flush=True)


def split(im):
    _h, w, c = im.shape
    s = w // 2
    p = cv.copyMakeBorder(im, 32, 32, 32, 32, cv.BORDER_REPLICATE)
    a = np.concatenate([p[:, : s + 64], p[:, s:]], axis=0)
    assert a.shape == (5024, 6208, c)
    assert np.array_equal(a[:2512, -64:], a[2512:, :64])
    return a


def layers():
    with OpenEXR.File(str(PLACE / "stone.exr")) as exr:

        def field(name):
            return exr.channels()["ViewLayer." + name].pixels.astype("f")

        island = field("Depth.Z")
        depth = np.log2(np.clip(island, 64, 16384) / 64) / 8.0
        motion = np.minimum(field("Inlet.X") + field("Cascade.X") * 0.37, 1.0)
        cover = field("Combined")[:, :, 3]
    raw = np.stack([cover, motion, depth], axis=2)
    mask = np.uint8(np.clip(raw * 255 + 0.5, 0, 255))
    del raw
    stone = cv.imread(str(PLACE / "stone.png"), -1)
    assert stone.shape == (2448, 12288, 4)
    assert abs(cover - stone[:, :, 3] / 65535).max() < 0.001
    ground = stone[:, :, :3][:, :, ::-1].astype("f") / 65535
    terrain = ground * cover[:, :, None]
    save("stone", split(np.uint8(255 * np.clip(terrain, 0, 1) + 0.5)), 96)
    save("soundings", split(mask), 101)
    for name, size, quality in [
        ("cape", (2592, 4608, 4), 97),
        ("spur", (1008, 8064, 4), 96),
    ]:
        foreground = cv.imread(str(PLACE / (name + ".png")), cv.IMREAD_UNCHANGED)
        assert foreground.shape == size and foreground.dtype == np.uint16
        assert np.max(foreground[[0, -1], :, 3]) == 0
        assert np.max(foreground[:, [0, -1], 3]) == 0
        rgba = foreground.astype("f") / 65535
        target = OUT / (name + ".webp")
        if not cv.imwrite(
            str(target), np.uint8(255 * rgba + 0.5), [cv.IMWRITE_WEBP_QUALITY, quality]
        ):
            raise RuntimeError(name)
        print(name, rgba.shape, round(target.stat().st_size / 1024), "KiB", flush=True)
    for src, dst, quality in [("heavens", "weather", 96), ("mirror", "reflection", 95)]:
        plate = cv.imread(str(PLACE / (src + ".png")), -1)[:, :, ::-1]
        save(dst, np.uint8(np.rint(plate / 257)), quality)


def slopes():
    data = []
    for name in ["Fetch", "Catspaws", "Rills"]:
        im = cv.imread(str(DRAFTS / (name + ".png")), -1)[:, :, ::-1]
        q = (
            cv.resize(im[:, :, :2], (768, 768), interpolation=cv.INTER_AREA).astype("f")
            / 65535
            - 0.5
        )
        q *= 0.108 / np.std(q[:, :, 1])
        data.append(q)
    low, mid, high = data
    normals = np.stack([low[:, :, 1], mid[:, :, 0], high[:, :, 1]], axis=2)
    save("wind", np.uint8(255 * np.clip(0.5 + normals, 0, 1) + 0.5), 101)
    rng = np.random.default_rng(997409)
    size = 96
    a = np.fft.fftfreq(size)[:, None, None]
    r = np.sqrt(
        a * a + a.transpose(1, 0, 2) ** 2 + np.fft.rfftfreq(size)[None, None, :] ** 2
    )

    def eddy(k, falloff):
        p = rng.normal(size=(size, size, size))
        q = np.fft.irfftn(
            np.fft.rfftn(p) * (1 + (r / k) ** 2) ** (-falloff / 2),
            s=p.shape,
            axes=(0, 1, 2),
        )
        return np.uint8(
            255 * np.clip(0.5 + 0.174 * (q - q.mean()) / q.std(), 0, 1) + 0.5
        )

    f = np.stack([eddy(0.038, 2.26), eddy(0.078, 2.07)], axis=3)
    (OUT / "clouds.bin").write_bytes(f.tobytes())
    print("Mist", f.shape, flush=True)


if __name__ == "__main__":
    layers()
    slopes()
