import cv2 as cv
import numpy as np
import stratus_check
from air_check import ASPECTS, margin
from glide_check import Silhouette
from scope import DRAFTS, Scope

SEEDS = [9801, 1, 2, 4, 5, 13, 47, 83, 142, 571, 1137, 816, 77018]


def picture(source, t, seed=9801, origin=990, **options):
    return source.fetch(float(t), origin, "divide", seed, **options)


def frame(source, silhouette, locked):
    minimum, join, angle = 1, 1, 1
    lines = {
        (7680, 2160): [(0, 0.5)],
        (11520, 2160): [(0, 1 / 3), (0, 2 / 3)],
        (3840, 4320): [(1, 0.5)],
        (5344, 2560): [(0, 3872 / 5344)],
    }
    times = np.linspace(-0.06, 0.06, 7) if locked else np.linspace(-1.67, 1.67, 29)
    for seed in SEEDS:
        turn = picture(source, 0, seed)["crossing"]["catchUp"]
        if turn is None:
            continue
        for t in times:
            shot = picture(source, turn + t, seed, locked=locked)
            [bird] = [b for b in shot["cast"] if b["uPassing"][0] == 0]
            pts, eye, ice, dorsal = silhouette.measure(source, shot, bird)
            minimum = min(minimum, margin(pts).min())
            if abs(t) < 0.23:
                angle = min(angle, dorsal)
            if abs(t) <= 0.73:
                for axis, line in lines.get(source.size, []):
                    join = min(join, abs(eye[axis] - line), abs(ice[axis] - line))
    print(
        "Lookout" if locked else "Bank",
        source.size,
        round(float(minimum), 3),
        round(float(join), 3),
        round(float(angle), 3),
        flush=True,
    )
    assert minimum > 0.047 and join > 0.037 and angle > 0.22


def clearance(source):
    terrain = cv.imread(str(DRAFTS / "relief.webp"), cv.IMREAD_GRAYSCALE)
    assert terrain.shape == (1664, 2048)
    ground = cv.dilate(terrain, np.ones((3, 3), np.uint8)) * 6.4
    lowest, passage = 1e6, 1e6
    count = 0
    for seed in SEEDS:
        end = picture(source, 0, seed)["crossing"]["duration"]
        for t in np.arange(0, end, 0.811):
            shot = picture(source, t, seed)
            cx, cy, cz, _ = shot["common"]["uSummit"]
            lowest = min(lowest, cz - ground[int(cy / 8), int(cx / 8 + 1024)])
            for bird in shot["cast"]:
                role, weight, _, time = bird["uPassing"]
                if (
                    role not in (0, 3)
                    or weight < 0.18
                    or time != shot["crossing"]["time"]
                ):
                    continue
                x, y, z, span = bird["uCentre"]
                floor = ground[int((cy + y) / 8), int((cx + x) / 8 + 1024)]
                passage = min(passage, cz - 5.3 + z - span - floor)
                count += 1
    print(
        "Terrain clearance",
        count,
        round(float(lowest), 3),
        round(float(passage), 3),
        flush=True,
    )
    assert count > 2000 and lowest > 5 and passage > 11


def mist(camera):
    def draw(shot, mode="quiet"):
        camera.paint(shot, mode)
        return camera.read().astype("f")

    start = picture(camera, 0)["crossing"]
    span = start["duration"]
    period = 2046.37 / start["surge"]
    for t in [
        8,
        34,
        49,
        span - 51,
        span - 35,
        span - 7,
        start["catchUp"] - 4.83,
        start["catchUp"] + 4.614,
    ]:
        before = draw(picture(camera, t - 1e-6))
        after = draw(picture(camera, t + 1e-6))
        delta = abs(after - before)
        print(
            "Layer boundary",
            round(t, 3),
            round(float(delta.mean()), 5),
            int(delta.max()),
            flush=True,
        )
        assert delta.mean() < 0.007 and (delta > 11).mean() < 0.00008
    lo, hi = 6696.0, 6736.0
    for _ in range(35):
        t = (lo + hi) / 2
        if picture(camera, 120, origin=t - 120)["common"]["uAnvil"][2] > 0.5:
            lo = t
        else:
            hi = t
    for wrap in [0, period, 5924.53, hi, 3 * period, 2 * 5924.53]:
        a = draw(picture(camera, 120 - 1e-5, origin=wrap - 120))
        b = draw(picture(camera, 120 + 1e-5, origin=wrap - 120))
        delta = abs(a - b)
        print(
            "Cloud drift",
            round(wrap, 3),
            round(float(delta.mean()), 5),
            int(delta.max()),
            flush=True,
        )
        assert delta.mean() < 0.02 and (delta > 11).mean() < 0.00012
    high = picture(camera, 150)
    air = draw(high)
    assert camera.shelf is not None
    clouds = np.frombuffer(camera.shelf.read(), np.uint8).reshape(-1, 4)[:, 3]
    assert (clouds > 145).mean() > 0.034 and (clouds < 8).mean() > 0.13
    assert abs(air - draw(picture(camera, 166))).mean() > 4
    for view, at, t in [
        ("cove", 28940, 46),
        ("narrows", 1040, 112),
        ("treeline", 1186, 24),
    ]:
        shore = camera.fetch(t, at, view, 9801)
        near = draw(shore, "all")
        assert camera.alpine is None
        np.testing.assert_array_equal(air, draw(high))
        delta = abs(near - draw(shore, "all"))
        assert delta.max() <= 1 and delta.mean() < 0.002


def night_climb(camera):
    # At the base of a rain cloud the near crows used to disappear
    # against the unlit mist for most of the climb. Compare their
    # silhouettes with the same patch of cloud without the birds.
    for t in (12, 15, 17, 20, 22):
        shot = camera.fetch(t, 91280, seed=11322, natural=True)
        camera.paint(shot, "quiet")
        mist = camera.read()[:, :, 1].astype(np.int16)
        camera.paint(shot, "all")
        contrast = mist - camera.read()[:, :, 1]
        dark = np.count_nonzero(contrast > 12)
        lo, mid, hi = np.percentile(mist, [5, 50, 95])
        print("Storm ascent", t, "cloud", lo, mid, hi, "wing pixels", dark)
        assert dark > 240 and 20 < mid < 49 and hi - lo > 8


def shore_cloud(camera):
    # Stop where trees, rock or water intercept the ray. Otherwise a sheet
    # seen edge-on ends at the same height in nearly every column, even
    # across the cape. Leave the dense air above the inlet in place.
    w, h = camera.size
    for moment, cue, seconds in [
        (165900, None, (154, 158, 161)),
        (990, "divide", (307, 312, 315)),
    ]:
        for t in seconds:
            shot = camera.fetch(t, moment, cue, 9801, natural=cue is None)
            common = shot["common"]
            assert common["uThermal"][2] == 0 and common["uSummit"][3] > 0
            _, y, _, rise = common["uWorld"]
            horizon = round(h * (0.5 + (0.786 - y) / rise))
            camera.paint(shot, "quiet")
            assert camera.shelf.size == (w, h)
            alpha = np.frombuffer(camera.shelf.read(), "u1").reshape(h, w, 4)[
                ::-1, :, 3
            ]
            band = alpha[horizon - 64 : horizon].astype("f")
            change = band[:-5] - band[5:]
            edge = change.mean(axis=1).max()
            span = (change > 80).mean(axis=1).max()
            dense = (alpha[: h // 2] > 140).mean()
            print("Cloud above shore", t, np.round([edge, span, dense], 3), flush=True)
            assert edge < 45 and span < 0.12 and dense > 0.35


def descent(camera):
    # The active cloud deck used to hide the entire shore on the way
    # back from this moonlit crossing. Keep some clear and some dense air.
    for t in (139, 141, 143, 145):
        shot = camera.fetch(t, 165900, locked=False, natural=True)
        camera.paint(shot, "quiet")
        fog = np.frombuffer(camera.shelf.read(), np.uint8).reshape(-1, 4)[:, 3]
        broken = (fog < 185).mean()
        dense = (fog > 220).mean()
        print("Cloud banks on descent", t, round(broken, 3), round(dense, 3))
        assert broken > 0.12 and dense > 0.12

    # Once the high terrain has faded out, its silhouette must also
    # disappear from the depth used to draw the remaining cloud.
    sky = camera.fetch(146, 165900, natural=True)["common"]
    assert sky["uThermal"][2] == 0 and sky["uSummit"][3] > 0.8
    camera.high_country(sky)
    before = np.frombuffer(camera.shelf.read(), np.uint8)
    camera.peaks.write(bytes(4 * np.prod(camera.peaks.size)))
    camera.valley.use()
    camera.draw_stratus.render(vertices=3)
    after = np.frombuffer(camera.shelf.read(), np.uint8)
    np.testing.assert_array_equal(before, after)


def main():
    camera = Scope(960, 540)
    try:
        mist(camera)
        stratus_check.reference(camera)
        night_climb(camera)
        descent(camera)
        shore_cloud(camera)
        clearance(camera)
        silhouette = Silhouette(camera.ctx)
        for size in ASPECTS + [(5344, 2560)]:
            camera.size = size
            for fixed in [False, True]:
                frame(camera, silhouette, fixed)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
