import cv2 as cv
import moderngl as gl
import numpy as np

import water_check
from scope import DRAFTS, Scope, shader

CLEARING = {
    "cover": 0.36,
    "rain": 0.02,
    "fog": 0.38,
    "wind": 0.33,
    "heading": 0.67,
    "wetness": 0.76,
}


def crosswind(camera):
    ctx = camera.ctx
    object_shader = ctx.program(
        vertex_shader=shader("birds.vert"),
        varyings=["gl_Position", "sampleOffset", "joint"],
    )
    array = ctx.vertex_array(
        object_shader,
        [camera.stream],
    )
    probe = ctx.buffer(reserve=40 * 4096)
    camera.back.use()
    picture = camera.fetch(9.6, 691, "free", 871)
    band = next(
        g
        for g in picture["flocks"]
        if g["uWind"][1] == 0 and abs(g["uBand"][0]) < 0.001
    )
    common = picture["common"]

    def project(east):
        camera.tune(object_shader, {**common, **band, "uTravel": [east, 0.0, 0.0, 0.0]})
        array.transform(probe, mode=gl.POINTS, vertices=1, instances=4096)
        values = np.frombuffer(probe.read(), "f").reshape(4096, 10)
        visible = values[:, 0] != 2
        x = (0.5 * values[:, 0] - values[:, 4] / camera.size[0]) * common["uWorld"][2]
        return visible, x, values[:, 8]

    seen0, x0, d0 = project(0)
    seen1, x1, d1 = project(17)
    both = seen0 & seen1
    assert np.count_nonzero(both) > 900
    depth = d0[both]
    assert np.allclose(depth, d1[both])
    expected = 2.85 * 17 * np.maximum(0, 1 / depth - 1 / 2890)
    dx = (x0 - x1)[both]
    print("Flock parallax", np.percentile(dx, [5, 50, 95]).round(5), flush=True)
    np.testing.assert_allclose(dx, expected, atol=1.5e-6)


def boundaries(camera):
    channels = [
        ("uAnvil", range(4)),
        ("uFront", range(4)),
        ("uVeil", range(4)),
        ("uAir", range(3)),
        ("uDrift", [3]),
        ("uTorrent", range(4)),
        ("uLightSwell", range(4)),
        ("uShortSwell", range(4)),
        ("uComfort", [2, 3]),
    ]
    for time in [691, 1150, 5078, 7632, 18102]:
        picture = camera.fetch(0, time, None, 9801, locked=True)
        common = picture["common"]
        worst = 0
        for name, indices in channels:
            for index in indices:
                value = common[name][index]
                common[name][index] = 0.0
                camera.paint(picture, "quiet")
                a = camera.read()
                common[name][index] = 1.0
                camera.paint(picture, "quiet")
                b = camera.read()
                common[name][index] = value
                delta = np.abs(np.int16(a) - b)
                worst = max(worst, float(delta.mean()))
                assert delta.mean() < 0.005 and delta.max() < 6, (
                    time,
                    name,
                    index,
                    delta.mean(),
                    delta.max(),
                )
        print("Weather boundary", time, round(worst, 6), flush=True)


def shoreline(camera):
    w, h = camera.size
    peaks = []
    for t in (28.0, 39.0, 45.0, 46.6, 51.0):
        shot = camera.fetch(t, 28940, "cove")
        camera.paint(shot, "quiet")
        _, centre, _, height = shot["common"]["uWorld"]
        y = round(h * (0.5 + (0.7939 - centre) / height))
        sample = camera.read()[y - 12 : y + 12, round(0.673 * w) : round(0.791 * w)]
        peaks.append(np.abs(np.diff(sample.mean(axis=(1, 2)))).max())
    print("Largest brightness step across the far waterline", np.round(peaks, 2))
    assert max(peaks) < 10


def foreshadow(camera, locked):
    time = 403

    def band_at(offset):
        shot = camera.fetch(offset, time, locked=locked)
        school = max(
            (b for b in shot["flocks"] if abs(b["uBand"][0] - offset) < 1),
            key=lambda b: b["number"],
        )
        shot["flocks"] = [school]
        return shot

    def coverage():
        return np.frombuffer(camera.pictures["uFlock"].read(), "u1").reshape(-1, 4)[
            :, 3
        ]

    def field():
        return np.frombuffer(camera.penumbra.read(), "u1").reshape(-1, 4)

    for tick in range(-50, -33):
        camera.paint(band_at(tick / 2), "flock")
        if np.any(coverage()):
            break
    else:
        raise AssertionError("The approaching flock never came into view")

    shadows = []
    for lead in (2.5, 2.0, 1.5, 1.0, 0.5):
        arrival = band_at(tick / 2 - lead)
        camera.paint(arrival, "flock")
        assert not np.any(coverage())
        fog = camera.read()
        density = field()
        assert np.all(density[:, :3] >= density[:, 1:])
        assert np.all(density.max(axis=0) > 18)
        assert np.any(density[:, 0] > density[:, 3])
        camera.paint(arrival, "quiet")
        assert not np.any(field())
        empty = camera.read()
        shadow = empty.astype(float) - fog
        assert shadow.mean() > 0.22 and shadow.max() > 5
        shadows.append(shadow.mean())
        arrival["flocks"] = []
        camera.paint(arrival, "flock")
        assert np.array_equal(camera.read(), empty)
        assert not np.any(field())
    print("Shadow before the first visible bird", tick / 2, np.round(shadows, 3))
    assert np.all(np.diff(shadows) > 0)
    camera.paint(band_at(-6), "flock")
    assert np.count_nonzero(coverage()) > 200


def passing_light(camera):
    # Hold the mist and open shafts out of this test. With just the
    # cloud moving, snow and distant water should respond in both lights.
    w, h = camera.size
    for moment in (383600, 165900):
        shot = camera.fetch(0, moment, locked=True, natural=True)
        c = shot["common"]
        c["uLight"][2:] = [0, 0]
        c["uBank"][0] = c["uScatter"][0] = 0
        c["uCoast"][1] = 0
        change = []
        for phase in (0, 0.07, 0.15, 0.24, 0.30):
            c["uAnvil"][0] = phase
            camera.paint(shot, "quiet")
            change.append(camera.read().mean(axis=2))
        swing = np.ptp(change, axis=0)

        def region(x, y, right, bottom, swing=swing):
            return swing[round(h * y) : round(h * bottom), round(w * x) : round(w * right)].mean()

        snow = region(0.686, 0.478, 0.822, 0.545)
        water = region(0.46, 0.86, 0.90, 0.96)
        rock = region(0.08, 0.61, 0.21, 0.733)
        print("Cloud across snow, water and rock", moment, np.round([snow, water, rock], 2))
        assert snow > 1 and water > 0.6 and rock < snow * 0.6

    # Retain detail in the sunlit ripples as a break crosses the inlet.
    shot = camera.fetch(15, 383600, seed=9801, locked=True, natural=True, weather=CLEARING)
    for phase in (0.07, 0.15, 0.24):
        shot["common"]["uAnvil"][0] = phase
        camera.paint(shot, "quiet")
        reflection = camera.read()[round(h * 0.84) :]
        assert 220 < reflection.max() < 254, reflection.max()


def grazing_shadows(camera):
    # Spring thaw and Winter narrows on the fictional calendar. At low
    # angles the projected edge of a cloud used to stripe the waterfall.
    w, h = camera.size
    columns = np.arange(-320, 320)
    for moment, at, slope in ((9835190, 26, -0.05), (2908850, 16, 0.01)):
        shot = camera.fetch(
            at, moment, locked=True, natural=True, weather=CLEARING, observer=[62, -6]
        )
        c = shot["common"]
        c["uView"] = c["uWorld"] = [570 / 1080, 720 / 1080, w / 1080, h / 1080]
        camera.paint(shot, "quiet")
        before = camera.read().mean(axis=2)
        c["uAnvil"][0] += 0.15
        camera.paint(shot, "quiet")
        change = camera.read().mean(axis=2) - before
        # Trace parallel lines across the spray at the original 1080p
        # scale. Moving the deck should still light broad areas of rock.
        y = h // 2 + np.arange(-54, 55)[:, None] + np.rint(slope * columns).astype(int)
        rows = change[y, w // 2 + columns]
        line = rows.mean(axis=1)
        stripe = np.max(np.abs(line[6:-6] - (line[:-12] + line[12:]) / 2))
        broad = np.abs(rows.mean(axis=0)).mean()
        print("Grazing light at the falls", moment, np.round([stripe, broad], 2), flush=True)
        assert stripe < 3 and broad > 0.8


def low_mist(camera):
    # The mist used to drop away in the same four pixels all along the
    # east shore. Look along that line, then out over the open water.
    shot = camera.fetch(76, 383600, locked=True, natural=True, weather=CLEARING)
    c = shot["common"]
    w, h = camera.size
    c["uWorld"] = c["uView"] = [0.4, 0.794, w / 1080, h / 1080]

    def sample():
        camera.paint(shot, "quiet")
        return camera.read().mean(axis=2)

    y = h // 2
    before = sample()
    profile = before[y - 8 : y + 40].mean(axis=1)
    step = np.max(profile[:-4] - profile[4:])
    c["uVeil"][1] += 0.04
    change = np.abs(sample() - before)
    low = change[y + 12 : y + 29].mean()
    near = change[y + 80 : y + 112].mean()
    print("Mist along the water", np.round([step, low, near], 2), flush=True)
    assert step < 12
    assert low > 1 and near < 0.1


def mist_rises(camera):
    # Hold the sun, local eddies and rocks still. A bank climbs the slope
    # east of the gap while the foot of the ridge comes back into view.
    w, h = camera.size
    for time in (691, 165900):
        shot = camera.fetch(0, time, locked=True, natural=True)

        def sample(phase, shot=shot):
            shot["common"]["uFront"][3] = phase
            camera.paint(shot, "quiet")
            return camera.read().mean(axis=2)

        change = sample(0.23) - sample(0.73)
        east = slice(round(w * 0.52), round(w * 0.766))
        ridge = change[round(h * 0.48) : round(h * 0.645), east].mean()
        shore = change[round(h * 0.68) : round(h * 0.776), east].mean()
        print("Mist at ridge and shore", time, np.round([ridge, shore], 2), flush=True)
        assert ridge > 1 and shore < -1


def mist_at_the_falls(camera):
    # Look along the strand that once made a straight line across the
    # waterfall. At this scale each pixel is one pixel of the 1080p view.
    w, h = camera.size
    shot = camera.fetch(0, 166997, locked=True, natural=True)
    c = shot["common"]
    c["uWorld"] = c["uView"] = [0.45, 0.715, w / 1080, h / 1080]
    camera.paint(shot, "quiet")
    luma = camera.read().mean(axis=2)
    x = w // 2
    y = h // 2
    line = luma[y - 15 : y + 21, x - 91 : x + 38].mean(axis=1)
    contrast = line[5:-5] - (line[:-10] + line[10:]) / 2
    print("Narrow bright strand at the falls", round(contrast.max(), 2), flush=True)
    assert contrast.max() < 5


def runoff_at_the_falls(camera):
    # Repeat one full cycle of the fine spray with the same weather.
    # A surge arriving from the lip must still change the stream and plume.
    w, h = camera.size
    shot = camera.fetch(0, 691, locked=True, natural=True)
    c = shot["common"]
    c["uWorld"] = c["uView"] = [0.548, 0.647, w / 2160, h / 2160]
    c["uCoast"][0] = 0.86
    camera.paint(shot, "quiet")
    start = camera.read().mean(axis=2)
    c["uTorrent"] = camera.fetch(4.97, 691, locked=True)["common"]["uTorrent"]
    camera.paint(shot, "quiet")
    diff = np.abs(camera.read().mean(axis=2) - start)
    x, y = w // 2, h // 2
    fall = diff[y - 100 : y + 64, x - 24 : x + 24].mean()
    plume = diff[y + 112 : y + 166, x - 74 : x + 24].mean()
    print("After one spray cycle", np.round([fall, plume], 2), flush=True)
    assert fall > 1.5 and plume > 1


def ledge_spray(camera):
    # The first impact once left a broad, bright disc halfway down the
    # cliff. Compare the ledge with both reaches, including the stone
    # beside the stream. The thread of water must continue past it.
    w, h = camera.size
    rows = (np.arange(h) - h // 2) / 2160 + 0.712
    channel = np.abs(np.arange(w) - w // 2) < 0.030 * 2160
    for time in (35, 98, 120):
        shot = camera.fetch(time, 383600, locked=True, natural=True, weather=CLEARING)
        c = shot["common"]
        c["uWorld"] = c["uView"] = [0.535, 0.712, w / 2160, h / 2160]
        camera.paint(shot, "quiet")
        light = camera.read()[:, channel].mean(axis=2)
        upper = light[(rows >= 0.657) & (rows < 0.677)]
        ledge = light[(rows >= 0.695) & (rows < 0.713)]
        rapids = light[(rows >= 0.716) & (rows < 0.733)]
        lower = light[(rows >= 0.745) & (rows < 0.768)]
        halo = ledge.mean() - (upper.mean() + lower.mean()) * 0.5
        drop = ledge.max(axis=1).mean() - rapids.max(axis=1).mean()
        print("Ledge halo and loss at rapids", time, np.round([halo, drop], 2), flush=True)
        assert halo < 19 and abs(drop) < 16


def lower_river(camera):
    # From the opposite shore the water used to disappear at the first
    # ledge. Follow the run of rapids down to the second drop and its pool.
    w, h = camera.size
    shot = camera.fetch(0, 691, locked=True, natural=True)
    c = shot["common"]
    c["uWorld"] = c["uView"] = [0.524, 0.754, w / 2160, h / 2160]
    c["uCoast"][0] = 0.89
    camera.paint(shot, "quiet")
    start = camera.read().mean(axis=2)
    c["uTorrent"] = camera.fetch(2.67, 691, locked=True)["common"]["uTorrent"]
    camera.paint(shot, "quiet")
    diff = np.abs(camera.read().mean(axis=2) - start)
    x, y = w // 2, h // 2
    steps = diff[y - 62 : y - 36, x - 1 : x + 22].mean()
    fall = diff[y - 13 : y + 44, x - 10 : x + 10].mean()
    pool = diff[y + 64 : y + 86, x - 24 : x + 21].mean()
    reflection = diff[y + 135 : y + 208, x - 19 : x + 21].mean()
    rock = diff[y - 72 : y + 86, x + 214 : x + 265].mean()
    print(
        "Rapids, lower fall, spray, reflection and rock",
        np.round([steps, fall, pool, reflection, rock], 2),
    )
    assert steps > 1 and fall > 1.5 and pool > 0.5
    assert reflection > 0.1 and rock < 0.1


def rainfall(camera):
    width, height = camera.size
    shot = camera.fetch(0, 691, locked=True)
    section = np.s_[
        round(0.599 * height) : round(0.664 * height),
        round(width / 2 + 0.527 * height) : round(width / 2 + 0.58 * height),
    ]

    def cascade(runoff, phase):
        shot["common"]["uCoast"][0] = runoff
        shot["common"]["uDrift"][3] = phase
        camera.paint(shot, "quiet")
        return camera.read()[section].mean(axis=2)

    dry = cascade(0.02, 0.5)
    wet = cascade(0.91, 0.5)
    falling = cascade(0.91, 0.57)
    print(
        "Cascade after rain and change with flow",
        round((wet - dry).mean(), 3),
        round(np.abs(falling - wet).mean(), 3),
    )
    assert (wet - dry).mean() > 8
    assert np.abs(falling - wet).mean() > 1.5


def ripples(camera):
    w, h = camera.size
    for time in (691, 1150, 7632):

        def sample(dt, time=time):
            camera.paint(camera.fetch(dt, time, locked=True), "quiet")
            return camera.read()[:, 3 * w // 10 : 8 * w // 10].mean(axis=2)

        start = sample(0.0)
        frame = np.abs(start - sample(1 / 60))
        slow = np.abs(start - sample(2.6))
        far = slice(round(0.85 * h), round(0.91 * h))
        near = slice(round(0.91 * h), h)
        print(
            "Motion across one frame, then in the distance and nearby",
            time,
            np.round([frame[near].mean(), slow[far].mean(), slow[near].mean()], 3),
        )
        assert frame[near].mean() < 0.4
        assert 0.12 < slow[far].mean() < 0.8 * slow[near].mean()
        assert np.abs(np.diff(start[near], axis=1)).mean() > 0.4


def wind_on_water(camera):
    shot = camera.fetch(0, 691, locked=True, natural=True)
    common = shot["common"]
    # A short gust crosses the open water opposite the cape. Measure
    # where the pixels change while all the background waves stand still.
    w, h = camera.size

    def sample(x, strength):
        common["uGustFront"] = [1 / 24, 0, -x / 24, strength]
        camera.paint(shot, "quiet")
        return camera.read().mean(axis=2)

    calm = sample(0, 0)
    left = np.abs(sample(-12, 1) - calm)
    right = np.abs(sample(18, 1) - calm)
    # Stay clear of the main glint and the far shore.
    row = slice(round(0.914 * h), round(0.99 * h))
    west = (row, slice(round(0.29 * w), round(0.38 * w)))
    east = (row, slice(round(0.74 * w), round(0.86 * w)))
    response = [delta[side].mean() for side in (west, east) for delta in (left, right)]
    print("Gust across the water", np.round(response, 2), flush=True)
    assert response[0] > response[1] + 0.5
    assert response[3] > response[2] + 0.5


def wind_over_spruce(camera):
    # Leave the light and the water clock alone. Blow across two stands
    # of spruce on the near cape, then look at the rock under the trees.
    shot = camera.fetch(0, 383600, locked=True, natural=True)
    common = shot["common"]
    common["uWorld"] = common["uView"] = [-0.70, 0.34, 1, 0.5625]

    def sample(x, strength, motion=1):
        common["uGustFront"] = [1 / 24, 0, -x / 24, strength]
        common["uComfort"][1] = motion
        camera.paint(shot, "quiet")
        return camera.read().mean(axis=2)

    def movement(x, motion=1):
        delta = np.abs(sample(x, 1, motion) - sample(x, 0, motion))
        w, h = camera.size
        left = delta[: round(h * 0.56), : round(w * 0.35)]
        right = delta[: round(h * 0.85), round(w * 0.67) :]
        assert not delta[round(h * 0.83) :, : round(w * 0.45)].any()
        return np.array([left.sum(), right.sum()])

    west = movement(-99)
    east = movement(-46)
    gentle = movement(-46, 0.5)
    print("Spruce tips in a gust", west.round(), east.round(), gentle.round())
    assert west[0] > 5 * east[0] and east[1] > 5 * west[1]
    assert 0.25 < gentle[1] / east[1] < 0.8


def rain_front(camera):
    scene = camera.fetch(0, 1693.8, locked=True, natural=True)
    c = scene["common"]
    c["uWorld"] = c["uView"] = [-1.236, 0.61, 1.04, 0.585]

    def sample(depth, rain):
        c["uTravel"] = [-25.18, 277 - depth, 9.71, 0]
        c["uLight"][2] = rain
        camera.paint(scene, "quiet")
        return camera.read().astype("f")

    wet = sample(303.01, 0.73)
    step = (wet - sample(302.99, 0.73)).mean(axis=(0, 1))
    onset = np.abs(sample(730, 0.0201) - sample(730, 0.0199))
    cloud = np.abs(wet - sample(303.01, 0))
    print(
        "Rain front at the headland",
        np.round([np.abs(step).max(), onset.mean(), cloud.mean()], 4),
        flush=True,
    )
    assert np.abs(step).max() < 0.05 and onset.mean() < 0.04
    assert cloud.mean() > 2


def summit(camera):
    w, h = camera.size
    x0, y0 = 1896, 748
    mask = cv.imread(str(DRAFTS / "soundings.webp"), cv.IMREAD_COLOR)
    alpha = mask[32 + y0 : 32 + y0 + h, 32 + x0 : 32 + x0 + w, 2]
    crest = np.argmax(alpha > 127, axis=0)
    cols = np.flatnonzero((crest > 10) & (crest < h - 10))
    assert len(cols) > 0.88 * w
    rows = crest[cols] + np.arange(-9, 10)[:, None]
    view = [
        (x0 + w / 2 - 6144) / 2160,
        0.5 + (y0 + h / 2 - 1224) / 2160,
        w / 2160,
        h / 2160,
    ]
    for t in (737, 1160, 2364):
        scene = camera.fetch(0, t, locked=True, natural=True)
        c = scene["common"]
        c["uWorld"] = c["uView"] = view
        c["uTravel"] = [-54, -42, 6, 0]
        camera.paint(scene, "quiet")
        lum = cv.cvtColor(camera.read(), cv.COLOR_BGR2GRAY)
        band = lum[rows, cols]
        limit = np.maximum(band[1:5].mean(axis=0), band[-5:-1].mean(axis=0))
        step = band[7:12].max(axis=0) - limit
        ridge = np.percentile(step, [50, 85, 95])
        print("Light at the western summit", t, ridge.round(2), flush=True)
        assert ridge[0] < 4.5 and ridge[1] < 10.5 and ridge[2] < 15.5


def main():
    camera = Scope(816, 459)
    try:
        rain_front(camera)
        summit(camera)
        shoreline(camera)
        foreshadow(camera, locked=True)
        foreshadow(camera, locked=False)
        passing_light(camera)
        grazing_shadows(camera)
        mist_rises(camera)
        low_mist(camera)
        mist_at_the_falls(camera)
        runoff_at_the_falls(camera)
        ledge_spray(camera)
        lower_river(camera)
        rainfall(camera)
        ripples(camera)
        water_check.reference(camera)
        wind_on_water(camera)
        wind_over_spruce(camera)
        boundaries(camera)
        crosswind(camera)
    finally:
        camera.close()


if __name__ == "__main__":
    main()
