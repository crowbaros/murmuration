import argparse
from pathlib import Path

import cv2 as cv
import numpy as np

from relief import skyline


def clouds(size=2048):
    rng = np.random.default_rng(13147)

    def field(cols, rows):
        lattice = rng.standard_normal((rows, cols), dtype=np.float32)
        y, x = np.indices((size, size), np.float32)
        return cv.remap(
            lattice,
            x * (cols / size),
            y * (rows / size),
            cv.INTER_CUBIC,
            borderMode=cv.BORDER_WRAP,
        )

    def scale(image):
        return np.clip(0.5 + 0.174 * (image - image.mean()) / image.std(), 0, 1)

    stone = scale(sum(field(2**j, 2**j) * (0.865**j) for j in range(4, 11)))
    threads = scale(sum(field(2**j, 2 ** (j + 3)) for j in range(4, 8)))
    flecks = scale(0.61 * field(137, 336) + field(434, 602) + 0.39 * field(1002, 937))
    return np.stack([flecks, threads, stone], axis=-1)


def srgb(linear):
    curve = np.where(
        linear > 0.0031308, 1.055 * linear ** (1 / 2.4) - 0.055, 12.92 * linear
    )
    return np.rint(np.clip(curve, 0, 1) * 255).astype("u1")


def land(root, output):
    def read(key):
        raw = cv.imread(str(root / (key + ".png")), cv.IMREAD_UNCHANGED)
        if raw is None or raw.dtype != np.uint16 or raw.ndim != 3 or raw.shape[2] != 3:
            raise ValueError(key)
        return raw.astype(np.float32) / 65535

    def write(key, linear):
        if not cv.imwrite(str(output / (key + ".png")), srgb(linear)):
            raise ValueError(key)

    write("Snowline", skyline(root)[:, :, ::-1])
    write("Slate", read("Gneiss"))
    write("Shale", read("Scree"))
    swells = [
        cv.resize(read(k), (1024, 1024), interpolation=cv.INTER_AREA)
        for k in ["Fetch", "Catspaws", "Rills"]
    ]
    write(
        "Ripples",
        np.stack([swells[2][:, :, 1], swells[1][:, :, 2], swells[0][:, :, 1]], axis=-1),
    )


def prepare(root, river, dest):
    output = Path(dest)
    output.mkdir(parents=True, exist_ok=True)
    if any(
        (output / name).exists()
        for name in (
            "Slate.png",
            "Shale.png",
            "Snowline.png",
            "Ripples.png",
            "Filaments.png",
            "North.png",
            "Skylight.hdr",
            "Gneiss.png",
        )
    ):
        raise FileExistsError("Use a fresh asset directory")
    land(root, output)
    rock = cv.imread(str(Path(river) / "rock.webp"))
    if rock is None or not cv.imwrite(str(output / "Gneiss.png"), rock):
        raise ValueError("Stone")
    sky = cv.imread(
        str(Path(root) / "Winter light.hdr"), cv.IMREAD_ANYDEPTH | cv.IMREAD_COLOR
    )
    if sky is None:
        raise ValueError("Light")
    sky = cv.resize(sky, (8192, 4096), interpolation=cv.INTER_AREA)
    linear = sky / (1 + sky)
    if not cv.imwrite(str(output / "Filaments.png"), srgb(clouds())):
        raise ValueError("Filaments")
    if not cv.imwrite(str(output / "North.png"), srgb(linear)):
        raise ValueError("Sky")
    if not cv.imwrite(
        str(output / "Skylight.hdr"),
        cv.resize(sky, (2048, 1024), interpolation=cv.INTER_AREA),
    ):
        raise ValueError("Reflection")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("drafts", type=Path)
    cli.add_argument("river", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    prepare(args.drafts, args.river, args.output)
