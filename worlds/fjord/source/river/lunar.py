import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np

root = Path(__file__).resolve().parents[2]
folder = root / "inputs"


def sample(source, longitude, latitude):
    h, w = source.shape
    return cv.remap(
        source.astype("f"),
        (w * (0.5 + longitude / (2 * np.pi)) - 0.5).astype("f"),
        (h * (0.5 + latitude / np.pi) - 0.5).astype("f"),
        cv.INTER_CUBIC,
        borderMode=cv.BORDER_REPLICATE,
    )


def make(size=896):
    manifest = json.loads((folder / "lunar.json").read_text())
    for name, source in manifest["files"].items():
        path = folder / name
        if (
            path.stat().st_size != source["size"]
            or hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]
        ):
            raise ValueError("Unexpected lunar data in " + name)
    reflectance = cv.imread(str(folder / "lroc_color_2k.jpg"), cv.IMREAD_GRAYSCALE)
    elevation = cv.imread(str(folder / "ldem_4_uint.tif"), cv.IMREAD_UNCHANGED)
    assert reflectance.shape == (1024, 2048)
    assert elevation.shape == (720, 1440) and elevation.dtype == np.uint16
    y, x = np.indices((size, size), dtype="f")
    x = (x + 0.5) * (2 / size) - 1
    y = (y + 0.5) * (2 / size) - 1
    r = np.maximum(1.0, np.sqrt(x * x + y * y) * 1.0004)
    x, y = x / r, y / r
    z = np.sqrt(np.maximum(0.0, 1 - x * x - y * y))
    lon, lat = np.arctan2(x, z), np.arcsin(y)
    surface = sample(reflectance, lon, lat)
    albedo = surface / 255
    albedo += 0.22 * (albedo - cv.GaussianBlur(albedo, (0, 0), 2.3))
    scale = 2 * np.pi * 1737400 / elevation.shape[1]
    south, east = np.gradient((elevation.astype("f") - 20000) * 0.5 / scale)
    east = sample(east, lon, lat) / np.maximum(0.31, np.cos(lat))
    south = sample(south, lon, lat)
    moon = np.stack([albedo, 0.5 + east * 2.62, 0.5 + south * 2.62], axis=-1)
    dst = root / "drafts/river"
    dst.mkdir(exist_ok=True, parents=True)
    output = dst / "moon.webp"
    rgb = np.uint8(np.rint(255 * np.clip(moon, 0, 1)))
    if not cv.imwrite(str(output), rgb[:, :, ::-1], [cv.IMWRITE_WEBP_QUALITY, 88]):
        raise RuntimeError("Could not save lunar map")
    print(output.name, output.stat().st_size, "bytes")


if __name__ == "__main__":
    make()
