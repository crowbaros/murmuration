from pathlib import Path

import numpy as np
from flight_cache import count, fairing, rows, shape
from numpy import arctan2, cos, exp, radians, sin, tan
from scipy.integrate import cumulative_trapezoid
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

DRAFTS = Path(__file__).resolve().parents[1] / "drafts"
IDENTITY = 32514
DEPART = 5.9
BANK = 34.3
APPROACH = 28.3
ANCHOR = np.array([1.21985298, 8.47050538, 6.53963888])
ATTITUDE = radians([55.53980936, -0.98954959, 16.89899951])
GAZE = radians([12.96664671, 4.49808179, 11.55201824])
WIND = -6.48 * np.array([cos(ATTITUDE[2]), sin(ATTITUDE[2]), 0])
GRAVITY = 9.81


def smooth(x, a, b):
    f = np.clip((x - a) / (b - a), 0.0, 1.0)
    return f**3 * (10 + f * (-15 + 6 * f))


def pulse(t, centre, width, power=2):
    return exp(-(((t - centre) / width) ** power))


def carve():
    hz = 600
    q = np.arange(-6 * hz, 5 * hz + 1) / hz
    match = 6 * hz

    def integral(a):
        f = cumulative_trapezoid(a, dx=1 / hz, axis=0, initial=0)
        return f - f[match]

    speed = (
        9.2
        + 4.2 * (1 - smooth(q, -4, -0.4))
        + 3.7 * smooth(q, 0.22, 2.78)
        + 4.2 * (1 - smooth(q, -6, -3))
    )
    rise = (
        2.05 * smooth(q, 0.54, 2.48)
        - 1.3 * (1 - smooth(q, -4.7, -2.0))
        + 0.783 * pulse(q, -0.89, 0.58)
    )
    rise = rise - rise[match] - 9.2 * tan(ATTITUDE[1])
    pitch = -arctan2(rise, speed)
    support = (GRAVITY + np.gradient(rise, 1 / hz)) * cos(pitch) + np.gradient(
        speed, 1 / hz
    ) * sin(pitch)
    roll = -radians(52.85) * pulse(q, -1.133, 0.805, 4) - radians(32.3) * pulse(
        q, 2.17, 1.0, 4
    )
    roll += (ATTITUDE[0] - roll[match]) * pulse(q, 0, 0.316)
    heading = ATTITUDE[2] + integral(-tan(roll) * support / speed)
    relative = np.column_stack([speed * cos(heading), speed * sin(heading), rise])
    velocity = relative + WIND
    position = ANCHOR + integral(velocity)
    return q, position, velocity, np.column_stack([roll, pitch, heading])


def route(t):
    original = np.memmap(
        DRAFTS / "wide-flight.bin", mode="r", dtype="<f", shape=(rows, count, 3)
    )
    group = CubicSpline(
        (np.arange(rows) - 12) / 10, shape(original[:, IDENTITY]).astype(float)
    )
    _q, xyz, vel, angles = carve()
    departure = [
        (DEPART, group(DEPART), group(DEPART, 1), group(DEPART, 2)),
        (10.5, (-115.0, 526.0, 73.0), (10.2, -26.4, -3.1)),
        (15.0, (-68.4, 409.0, 54.0), (9.0, -26.0, -4.9)),
        (19.5, (-7.0, 294.0, 35.0), (9.8, -25.4, -4.4)),
        (23.0, (11.1, 202.0, 19.0), (-0.6, -26.4, -3.1)),
        (26.0, (4.5, 125.0, 11.7), (-1.68, -23.0, -1.39)),
        (APPROACH, xyz[0], vel[0], (vel[1] - vel[0]) * 600),
    ]
    thru = fairing(departure)
    enroute = np.clip(t, DEPART, APPROACH)
    point = np.where((t < DEPART)[:, None], group(t), thru(enroute))
    velocity = np.where((t < DEPART)[:, None], group(t, 1), thru(enroute, 1))
    acc = np.where((t < DEPART)[:, None], group(t, 2), thru(enroute, 2))
    farwind = np.array([0.9, -6.8, 0.0])
    gain = smooth(t, 21.0, APPROACH)[:, None]
    air = (
        velocity
        - (farwind * (1 - gain) + WIND * gain)
        * smooth(t, DEPART - 1, DEPART + 2)[:, None]
    )
    x, y, z = air.T
    course = np.unwrap(arctan2(y, x))
    course -= np.rint((course[-1] - angles[0, 2]) / (2 * np.pi)) * 2 * np.pi
    climb = -arctan2(z, np.hypot(x, y))
    cross = -acc[:, 0] * sin(course) + acc[:, 1] * cos(course)
    force = (GRAVITY + acc[:, 2]) * cos(climb) + (
        acc[:, 0] * cos(course) + acc[:, 1] * sin(course)
    ) * sin(climb)
    lean = arctan2(-cross, np.maximum(force, 2.0)).clip(-1.08, 1.08)
    attitude = np.column_stack([lean, climb, course])
    blurred = gaussian_filter1d(
        attitude, 0.15 / np.median(np.diff(t)), axis=0, mode="nearest"
    )
    attitude += (blurred - attitude) * (1 - smooth(t, DEPART + 0.1, DEPART + 0.85))[
        :, None
    ]
    near = t >= APPROACH - 1.0e-8
    index = np.rint((t[near] - BANK + 6) * 600).astype(int)
    point[near] = xyz[index]
    velocity[near] = vel[index]
    attitude[near] = angles[index]
    return point, velocity, attitude


def look(t, attitude):
    q = t - BANK
    roll, pitch, yaw = attitude.T

    def fixate(start, hold, release, end):
        return smooth(q, start, hold) * (1.0 - smooth(q, release, end))

    glimpse = fixate(-0.874, -0.738, -0.559, -0.384)
    level = fixate(-0.421, -0.227, 0.142, 0.35)
    search = fixate(0.576, 0.716, 1.06, 1.23)
    follow = fixate(-2.83, -2.69, -2.35, -2.16)
    gaze = np.column_stack(
        [
            roll * 0.202
            + radians(0.87 * sin(3.41 * q + 0.4) + 3.3 * glimpse - 1.1 * search),
            pitch * 0.348
            + radians(
                1.04 * sin(2.17 * q + 0.31)
                + 6.14 * glimpse
                - 2.74 * search
                + 1.62 * follow
            ),
            yaw
            + radians(
                0.95 * sin(1.77 * q + 0.56)
                - 0.61 * cos(2.34 * q)
                + 6.24 * follow
                - 15.4 * glimpse
                + 8.33 * search
            )
            + 0.095 * np.gradient(yaw, t).clip(-1.55, 1.55),
        ]
    )
    gaze += level[:, None] * (GAZE - gaze[np.argmin(abs(q))])
    local = Rotation.from_euler("xyz", attitude).inv() * Rotation.from_euler(
        "xyz", gaze
    )
    return local.as_matrix(), gaze


def bake():
    frames = np.arange(-2, 2311)
    sec = frames / 60
    xyz, velocity, angles = route(sec)
    head, gaze = look(sec, angles)
    np.savez(
        DRAFTS / "Encounter.npz",
        frame=1 + frames * 0.5,
        sec=sec,
        position=xyz,
        velocity=velocity,
        attitude=angles,
        look=head,
        gaze=gaze,
        identity=IDENTITY,
    )
    print("Flock member", IDENTITY, "leaves at", DEPART)
    print(
        "Minimum altitude after separation",
        round(float(xyz[sec >= DEPART, 2].min()), 3),
    )
    for time in (
        5.9,
        10.5,
        15,
        19.5,
        23.0,
        26.0,
        28.3,
        30.8,
        32.1,
        33.15,
        33.55,
        34.3,
        35.0,
        36.0,
        38.4,
    ):
        k = round(time * 60) + 2
        p = xyz[k]
        print(
            time,
            p.round(2),
            np.degrees(angles[k]).round(2),
            np.degrees(gaze[k]).round(2),
        )


if __name__ == "__main__":
    bake()
