import hashlib
import json

import numpy as np
from encounter import (
    ANCHOR,
    APPROACH,
    ATTITUDE,
    BANK,
    DEPART,
    DRAFTS,
    GAZE,
    GRAVITY,
    IDENTITY,
    WIND,
    route,
)
from flight_cache import count, peel, rows, shape
from kinetics import motion
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

root = DRAFTS.parent


def check():
    k = np.arange(2305)
    t = k / 60
    q = t - BANK
    match = round(60 * BANK)
    split = round(60 * DEPART)
    final = (t >= APPROACH + 0.1) & (t <= 38.3)
    close = (q >= -1.15) & (q < 1.05)
    data = np.load(DRAFTS / "Encounter.npz")
    xyz, velocity, att = route(t)
    assert np.allclose(xyz, data["position"][2 : len(k) + 2])
    assert np.allclose(xyz[match], ANCHOR)
    assert np.allclose(att[match], ATTITUDE)
    assert int(data["identity"]) == IDENTITY
    original = np.memmap(
        DRAFTS / "wide-flight.bin", mode="r", dtype="<f", shape=(rows, count, 3)
    )
    assert np.allclose(
        xyz[: split + 1 : 6], shape(original[12 : 12 + split // 6 + 1, IDENTITY])
    )
    assert np.allclose(velocity[split], np.gradient(xyz, t, axis=0)[split], atol=0.01)
    assert np.min(xyz[split:, 2]) > 5.4
    assert np.linalg.norm(velocity[split:], axis=1).max() < 32
    roll = att[:, 0]
    assert np.rad2deg(abs(np.diff(att[split:, 0]))).max() < 4.2
    normal = np.gradient(velocity, t, axis=0) + [0.0, 0.0, GRAVITY]
    body = Rotation.from_euler("xyz", att)
    net = body.inv().apply(normal)
    forward = body.inv().apply(velocity - WIND)
    assert np.max(abs(forward[final, 1:])) < 0.001
    assert np.max(abs(net[final, 1])) < 0.023
    assert np.max(net[final, 2]) / GRAVITY < 1.93
    rate = np.gradient(att[:, 2], t)
    assert rate[match] < -1.0
    turn = final & (abs(roll) > 0.03)
    assert np.all(rate[turn] * roll[turn] < 0)
    look = data["look"][2 : len(k) + 2]
    eyes = (body * Rotation.from_matrix(look)).as_euler("xyz")
    assert np.allclose(eyes[match], GAZE, atol=1.0e-6)
    horizon = np.std(eyes[close, 0]) / np.std(roll[close])
    assert horizon < 0.24
    relative = eyes[:, 2] - att[:, 2]
    glance = relative[match - 55] - relative[match - 41]
    assert np.radians(14) < glance < np.radians(21)
    assert np.ptp(relative[match - 43 : match - 34]) < np.radians(2.8)
    assert relative[match - 21] - relative[match - 41] > np.radians(10)
    rotations, flex, bob = motion(q, roll)
    assert np.max(abs(bob)) < 0.017
    assert abs(bob[match]) < 1.0e-7
    assert np.allclose(rotations["Tail"][match, 0], -0.132, atol=0.02)
    fan = flex["Rectrices"]["Fan"]
    assert fan[match] - fan[match + 29] > 0.58
    sequence = (q > 0.51) & (q < 1.43)
    lags = []
    for suffix, label in [("R", "Right wing"), ("L", "Left wing")]:
        arm, elbow, hand, outer = [
            rotations[bone + "." + suffix][:, 0]
            for bone in ("Humerus", "Ulna", "Hand", "Primaries")
        ]
        scores = []
        for v in [elbow, hand, outer]:
            score = [
                np.corrcoef(arm[sequence], np.roll(v, -delay)[sequence])[0, 1]
                for delay in range(5)
            ]
            scores.append(int(np.argmax(score)))
        lags.append(scores)
        assert 0 <= scores[0] <= scores[1] <= scores[2] and scores[2] >= 2
        assert np.ptp(arm[abs(q) < 0.19]) < 0.18
        assert np.ptp(arm[sequence]) > 1.25
        signals = np.array(
            [w[close] for key, w in flex[label].items() if "flex" in key]
        )
        assert signals.shape == (10, np.count_nonzero(close))
        assert np.std(np.diff(signals, axis=0), axis=1).min() > 0.018
        feathers = np.load(DRAFTS / (label + ".npz"))
        assert len(feathers["vanes"]) == 23
        assert ("Ice" in feathers["names"]) == (suffix == "R")
        if suffix == "R":
            ice = feathers["F"][
                feathers["material"] == list(feathers["names"]).index("Ice")
            ]
            part = feathers["vanes"][17]
            assert ice.size > 1500 and ice.min() >= part[1] and ice.max() < part[2]
    asymmetric = np.abs(rotations["Humerus.R"][:, 0] + rotations["Humerus.L"][:, 0])
    assert np.radians(7) < np.max(asymmetric[close]) < np.radians(14)
    companions = np.load(DRAFTS / "Turns.npz")["points"]
    assert len(set([p[0] for p in peel] + [IDENTITY])) == 3
    for track, (bird, tm, _) in zip(companions, peel, strict=True):
        split = round(12 + tm * 10)
        assert np.allclose(track[: split + 1], shape(original[: split + 1, bird]))
    traces = [*companions[:, 12:397], xyz[::6]]
    terrain = cKDTree(np.load(DRAFTS / "Black head.npz")["P"].reshape(-1, 3))
    heights = [float(terrain.query(p)[0].min()) for p in traces]
    assert min(heights) > 10.0
    near = min(
        float(np.linalg.norm(traces[j] - traces[i], axis=1).min())
        for i in range(3)
        for j in range(i + 1, 3)
    )
    assert near > 2.0
    with (DRAFTS / "Witness body.npz").open("rb") as f:
        assert (
            hashlib.file_digest(f, "sha256").hexdigest()
            == "e43fce459e980d3975b91b76c2b9def05211bb57260fb0a5d68cab30b850955b"
        )
    results = {
        "departure_s": DEPART,
        "at_34.3_s": {
            "right_bank_degrees": round(float(np.degrees(roll[match])), 3),
            "heading_rate_deg_per_s": round(float(np.degrees(rate[match])), 3),
            "airspeed_m_per_s": round(float(np.linalg.norm(velocity[match] - WIND)), 3),
            "ground_speed_m_per_s": round(float(np.linalg.norm(velocity[match])), 3),
        },
        "peak_side_force_residual_m_per_s2": round(
            float(np.max(abs(net[final, 1]))), 4
        ),
        "peak_normal_load_g": round(float(np.max(net[final, 2]) / GRAVITY), 3),
        "head_to_body_roll_standard_deviation": round(float(horizon), 4),
        "glance_degrees": round(float(np.degrees(glance)), 2),
        "elbow_wrist_tip_lag_60hz_samples": lags,
        "three_bird_nearest_centres_m_10hz": round(near, 3),
        "headland_vertex_clearance_m_10hz": [round(n, 3) for n in heights],
    }
    print(json.dumps(results, indent=2))
    (root / "review/flight.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    check()
