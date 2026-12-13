from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "frames"
cv.setNumThreads(4)


def read(name, width=3840, height=2160):
    p = ROOT / f"{name}.png"
    image = cv.imread(str(p), cv.IMREAD_UNCHANGED)
    assert image is not None and image.shape == (height, width, 3), p
    assert image.dtype == np.uint16, p
    return image


def ice(image):
    b, g, r = cv.split((image >> 8).astype("i2"))
    y, x = np.where((b - r > 104) & (g - r > 69) & (b > g) & (g > 86))
    if len(x) == 0:
        return None
    return len(x), float(x.mean() / image.shape[1]), float(y.mean() / image.shape[0])


def passage(view, x, y, minimum):
    channel = view[y - 105 : y + 105, x - 105 : x + 105, 1]
    _, _, stats, centres = cv.connectedComponentsWithStats(
        (channel < 21 * 256).astype("uint8")
    )
    main = np.argmax(stats[1:, -1]) + 1
    assert stats[main, -1] > minimum and np.linalg.norm(centres[main] - 105) < 12, (
        x,
        y,
        stats[main, -1],
        centres[main] - 105,
    )


def stills():
    for name in ["blue-hour", "great-crow", "witness"]:
        canvas = read(name + "-32x9", 7680)
        for fmt, width in [("16x9", 3840), ("ultrawide", 5120)]:
            view = read(name + "-" + fmt, width)
            left = (7680 - width) // 2
            assert np.array_equal(canvas[:, left : left + width], view)
        if name == "great-crow":
            detail = read("waterfall", 1120, 630)
            assert np.array_equal(canvas[1050:1680, 4460:5580], detail)
            assert np.mean(canvas[1130:1480, 4970:5060]) > np.mean(
                canvas[1130:1480, 4830:4920]
            )
        if name == "witness":
            for i, panel in enumerate(("left", "right")):
                part = read(f"witness-{panel}-4k")
                assert np.array_equal(part, canvas[:, i * 3840 : (i + 1) * 3840])
            print("Both UHD panels reproduce the panorama at the centre join")
            count, x, y = ice(canvas)
            assert count > 500 and 0.58 < x < 0.66 and 0.40 < y < 0.55
            print("Witness on right panel", count, "cyan pixels")
        else:
            assert ice(canvas) is None
        print(name, "exact crops at full height")
    detail = read("witness-study")
    count, x, y = ice(detail)
    assert count > 1000 and 0.43 < x < 0.52 and 0.52 < y < 0.69
    portrait = read("witness-portrait", 3000, 4200)
    count, x, y = ice(portrait)
    assert count > 15000 and 0.4 < x < 0.5 and 0.55 < y < 0.7
    assert ice(read("witness-profile")) is None
    assert ice(read("witness-detail", 1140, 672)) is None
    passages = {
        "eastbound": [(2260, 738, 2800), (2164, 1425, 390)],
        "westbound": [(1422, 1145, 5800), (2094, 1615, 1050)],
        "crossing": [(5830, 590, 2050), (5806, 1327, 320), (4126, 1482, 540)],
    }
    for title, width in [
        ("crossing", 7680),
        ("first-turn", 7680),
        ("eastbound", 3840),
        ("westbound", 3840),
        ("wing-study", 3840),
    ]:
        view = read(title, width)
        assert ice(view) is None
        for location in passages.get(title, []):
            passage(view, *location)
    print("All stills passed")


if __name__ == "__main__":
    stills()
