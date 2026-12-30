import numpy as np
from numpy import cos, exp, pi, sin


def ramp(q, a, b):
    w = np.clip((q - a) / (b - a), 0, 1)
    return w**3 * (10 + w * (-15 + 6 * w))


def motion(q, bank, scout=0):
    def impulse(when, width):
        return exp(-(((q - when) / width) ** 2))

    def span(a, b, c, d):
        return ramp(q, a, b) * (1 - ramp(q, c, d))

    if scout:
        freq = 3.28 if scout == 1 else 3.64
        phase = (
            2
            * pi
            * (freq * q + 0.116 * sin(1.57 * q + scout) + 0.061 * cos(3.49 * q + scout))
        )
        ordinary = ramp(
            cos(q * (1.67 - 0.1 * scout) + 0.87 * scout) + 0.36 * sin(2.1 * q),
            -0.46,
            0.5,
        )
        coast = np.maximum(
            ordinary * 0.92,
            span(-0.87, -0.49, 0.29, 0.58)
            if scout == 1
            else span(-0.46, -0.19, 0.39, 0.81),
        )
        power = 0.777 - 0.731 * coast
        correction = 0.059 * sin(3.32 * q + scout)
    else:
        phase = (
            2
            * pi
            * (3.21 * q + 0.096 * sin(2.88 * q - 0.41) + 0.051 * sin(5.26 * q + 1.13))
            - 0.73
        )
        ordinary = ramp(
            cos(1.91 * q + 1.33) + 0.57 * cos(0.74 * q) - 0.19 * sin(q * 3.49),
            -0.361,
            0.47,
        )
        coast = ordinary * (1 - ramp(q, -4.19, -3.54))
        coast += (
            span(-3.6, -3.24, -2.37, -2.05) * 0.97
            + span(-1.73, -1.43, -1.29, -1.07) * 0.92
        )
        coast += (
            span(-0.77, -0.426, 0.307, 0.567)
            + span(1.342, 1.66, 2.31, 2.69) * 0.96
            + span(3.38, 3.68, 4.6, 5.0)
        )
        power = (0.779 + 0.042 * sin(q * 4.36) + 0.041 * cos(q * 2.16 + 1.83)) * (
            1 - np.minimum(coast, 1.0)
        )
        correction = (
            0.117 * impulse(-0.813, 0.151)
            - 0.07 * impulse(-0.44, 0.155)
            + 0.071 * impulse(0.32, 0.198)
            - 0.132 * impulse(0.71, 0.143)
            + 0.025 * sin(2.36 * q)
        )
    phase += 0.113 * cos(phase + 0.13) - 0.041 * sin(2 * phase)
    torque = np.gradient(bank, q)
    trim = np.tanh(0.28 * torque)
    load = 1 / cos(bank)
    lift = -0.0181 * power * sin(phase - 0.245)
    lift += 0.0032 * sin(5.87 * q) * coast
    tailbank = -0.139 * bank + 0.093 * trim
    tailpitch = (
        -0.093
        + 0.113 * power * sin(phase - 0.4)
        + 0.036 * cos(q * 2.4)
        - 0.022 * (load - 1)
    )
    tailyaw = 0.071 * bank - 0.092 * trim + 0.047 * sin(q * 2.8 + 0.227)
    tailfan = np.clip(
        -0.51
        + 0.989 * (load - 1)
        + 0.306 * abs(trim)
        + 0.11 * cos(q * 2.38 - 0.45)
        + 0.15 * power * cos(phase - 0.52),
        -0.82,
        0.88,
    )
    rots = {"Tail": np.column_stack([tailbank, tailpitch, tailyaw])}
    flex = {"Rectrices": {"Fan": tailfan, "Rudder": np.tanh(bank * 0.64 - trim * 0.86)}}
    for sign, side, name in ((-1, "R", "Right wing"), (1, "L", "Left wing")):
        beat = phase + sign * (
            0.055 * correction + 0.021 * trim + 0.012 * sin(q * 1.17)
        )
        drive = power * (1.0 - sign * correction * 0.52)
        stroke = drive * sin(beat)
        force = -drive * cos(beat)
        up = drive * ramp(cos(beat + 0.14), -0.66, 0.93)
        folded = drive * ramp(cos(beat - 0.19), -0.64, 0.976)
        coastbend = (
            0.018 * sin(q * 3.3 + sign * 0.36) + 0.019 * cos(q * 7.56 - 0.4) * coast
        )
        rest = 0.112 + coastbend + sign * (correction + 0.072 * trim)
        elbow = rest + drive * (0.964 * sin(beat - 0.138) + 0.032) + 0.096 * up
        wrist = (
            rest
            - 0.143
            + 1.08 * drive * sin(beat - 0.491)
            - 0.36 * folded
            + 0.09 * force
        )
        tip = (
            rest
            - 0.277
            + 1.139 * drive * sin(beat - 0.746)
            - 0.265 * folded
            + 0.062 * force
        )
        wash = sign * trim * 0.069
        sweep = 0.095 * sign * correction + 0.046 * sign * trim
        rots["Humerus." + side] = np.column_stack(
            [
                sign * (rest + stroke),
                -0.029 + 0.116 * force + wash,
                sign * (0.432 * up - 0.036 + sweep),
            ]
        )
        rots["Ulna." + side] = np.column_stack(
            [
                sign * elbow,
                0.016 + 0.184 * force + wash,
                sign * (-0.29 * up - 0.141 * stroke - 0.019 - sweep * 0.91),
            ]
        )
        rots["Hand." + side] = np.column_stack(
            [
                sign * wrist,
                0.024 + 0.334 * force + wash,
                sign
                * (
                    0.576 * folded
                    - 0.042
                    - 0.049 * stroke
                    + sweep
                    + 0.178 * impulse(-0.31, 0.17)
                ),
            ]
        )
        rots["Primaries." + side] = np.column_stack(
            [
                sign * tip,
                -0.019 + 0.46 * force + wash,
                sign
                * (
                    0.721 * folded
                    + 0.061 * force
                    - 0.067
                    + 0.061 * sign
                    + sweep * 1.72
                    + 0.129 * impulse(-0.303, 0.166)
                ),
            ]
        )
        tips = {
            "Slots": np.clip(
                0.135
                + 0.419 * (load - 1)
                - 0.845 * folded
                + 0.258 * force
                + sign * trim * 0.062
                + 0.104 * sin(4.31 * q + 0.25 * sign),
                -1,
                1,
            ),
            "Trailing edge": np.clip(
                0.166 * (load - 1)
                + 0.763 * force
                + 0.076 * sin(q * 12.39 + sign)
                - 0.035 * sign * trim,
                -1,
                1,
            ),
        }
        for i in range(10):
            lag = 0.536 + 0.047 * i + 0.084 * sin(i * 2.23)
            spring = -drive * (
                0.91 * cos(beat - lag) - 0.154 * sin(2 * beat - 0.25 * i)
            )
            pulse = sin(14.8 * q + i * 0.558 + sign * 1.72) * 0.064 + 0.047 * cos(
                q * (21.6 + 0.29 * i) - 0.381 * i
            )
            bend = (
                spring
                + 0.278 * (load - 1)
                + 0.135 * sign * trim
                + pulse
                + 0.031 * sin(i * 5.3 + sign)
            )
            tips[f"P{i + 1:02d}  •  flex"] = np.clip(bend, -1.0, 1.0)
        flex[name] = tips
    return rots, flex, lift
