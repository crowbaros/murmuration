import argparse

import numpy as np
from scope import Scope

SHOTS = [
    ("awakening", 1083, [12.4, 19.86, 21.31, 22.78, 23.01, 24.19, 25.32, 31.16]),
    ("great", 691, [8.66, 9.6, 10.02]),
    (None, 0, [681.79, 693.11, 1693.21, 1725.4, 2536.58, 3176.85, 3786.92, 4604.29]),
    (
        "falls",
        1080,
        [20.341, 56.8, 87.45, 107.103, 116.29, 116.791, 117.23, 150.48, 179.02, 220.01],
    ),
    ("gathering", 590, [18.2, 28.7, 36.1, 40, 46.8, 55.21, 68.6]),
    ("crosswind", 1200, [38.97, 52.69, 57.94, 58.37, 59.21, 60.71, 69.46]),
    ("divide", 990, [28.83, 44.9, 63.27, 150.67, 201.63, 260.789, 284.56, 308.34]),
    ("narrows", 1040, [68.5, 82.71, 95.9, 116.32, 123.1, 135.67]),
    ("cove", 28940, [6.7, 20.9, 36.52, 46.51, 47.32, 48.53, 65.4]),
    ("last", 1091, [23.7, 30.87, 45, 75]),
    ("leviathan", 1096, [13.07, 22.61, 23.8, 31.2, 44.7]),
    ("encounter", 691, [4, 18.8, 33.92, 34.3, 34.57, 35.12, 77.2, 79.4]),
    ("treeline", 1186, [16.1, 22.35, 24.82, 29.3, 41.67, 44.17]),
    ("landing", 1275, [7.82, 9.58, 11.68, 17.63, 27.94]),
    ("roost", 691, [8.1, 17.341, 18.42, 18.69, 19.27]),
    ("alongside", 1150, [9.4, 11.24, 12.07, 13.81, 16.62]),
    ("still", 691, [9.42, 9.66]),
    ("passage", 691, [8.7, 10.7]),
    ("eclipse", 7632, [9.47, 12.57]),
    ("inversion", 1150, [9.84]),
    (None, 4700, [16.57, 197.6, 247.1]),
]


FULL_SHOTS = [
    ("awakening", 1083, [20.41, 22.78, 24.19, 26.13]),
    ("great", 691, [9.6]),
    (None, 0, [692.98, 1725.11, 3175.03, 3787.3]),
    ("falls", 1080, [42.611, 106.73, 116.821, 151.26, 216.63]),
    ("gathering", 590, [26.73, 40, 48.36, 61.37]),
    ("crosswind", 1200, [52.71, 58.23, 58.79, 63.54]),
    ("divide", 990, [44.9, 153.37, 260.789, 291.92]),
    ("narrows", 1040, [82.71, 116.32, 135.67]),
    ("cove", 28940, [36.69, 46.57, 47.31]),
    ("last", 1091, [23.7, 75]),
    ("leviathan", 1096, [23.8, 31.2]),
    ("treeline", 1186, [24.82, 41.67]),
    ("landing", 1275, [8.13, 17.83]),
    ("roost", 691, [8.1, 19.27]),
    ("alongside", 1150, [12.17]),
    ("encounter", 691, [18.8, 34.3, 77.2]),
    ("still", 691, [9.6]),
    ("passage", 691, [8.7]),
]


def sample(camera, shots, wall=None):
    for view, time, times in shots:
        for t in times:
            shot = camera.fetch(t, time, view, 9801, wall=wall)
            camera.paint(shot)
            yield (view, t), camera.read()


def compare(size, areas, shots=SHOTS):
    board = Scope(*size)
    try:
        baseline = dict(sample(board, shots))
    finally:
        board.close()
    errors = []
    for w, h, regions in areas:
        panel = Scope(w, h)
        try:
            for x, y in regions:
                for key, image in sample(panel, shots, [x, y, w, h, *size]):
                    base = baseline[key][y : y + h, x : x + w]
                    delta = np.max(np.abs(np.int16(image) - base), axis=2)
                    edge = max(
                        delta[:8].max() if y > 0 else 0,
                        delta[-8:].max() if y + h < size[1] else 0,
                        delta[:, :8].max() if x > 0 else 0,
                        delta[:, -8:].max() if x + w < size[0] else 0,
                    )
                    errors.append(
                        (
                            int(delta.max()),
                            float(delta.mean()),
                            int(edge),
                            int(np.count_nonzero(delta > 4)),
                            str(key),
                            x,
                            y,
                        )
                    )
        finally:
            panel.close()
    print(
        size,
        "views",
        len(errors),
        "peak",
        max(r[0] for r in errors),
        "join",
        max(r[2] for r in errors),
        "worst mean",
        round(max(r[1] for r in errors), 5),
        flush=True,
    )
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full-size", action="store_true")
    args = parser.parse_args()
    layouts = [
        ((1536, 432), [(768, 432, [(0, 0), (768, 0)])]),
        ((2304, 432), [(768, 432, [(0, 0), (768, 0), (1536, 0)])]),
        ((768, 864), [(768, 432, [(0, 0), (0, 432)])]),
        ((1069, 512), [(768, 432, [(0, 40)]), (288, 512, [(781, 0)])]),
    ]
    if args.full_size:
        layouts = [
            ((7680, 2160), [(3840, 2160, [(0, 0), (3840, 0)])]),
            ((11520, 2160), [(3840, 2160, [(0, 0), (3840, 0), (7680, 0)])]),
            ((3840, 4320), [(3840, 2160, [(0, 0), (0, 2160)])]),
            ((5344, 2560), [(3840, 2160, [(0, 200)]), (1440, 2560, [(3904, 0)])]),
        ]
    errors = []
    for size, areas in layouts:
        errors.extend(compare(size, areas, FULL_SHOTS if args.full_size else SHOTS))
    failures = [
        row for row in errors if row[1] >= 0.035 or row[2] >= 16 or row[3] >= 64
    ]
    assert not failures, failures


if __name__ == "__main__":
    main()
