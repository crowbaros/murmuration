"""Plan panel captures from the same launches used in live playback trials."""

from shots import FLOCK_TAKES, PANELS


# Record from launch. A seek would start a different flock at the chosen time.
def samples(take):
    # The crest falls halfway between whole seconds.
    rate = 2 if any(t % 1 for _, t in take.poses) else 1
    marks = {}
    for name, t in take.poses:
        frame = (take.lead + t) * rate
        if not 0 <= t < take.seconds or frame % 1:
            raise ValueError(f"No recorded frame for {name} at {t} s")
        if frame in marks or name in marks.values():
            raise ValueError(f"Duplicate capture for {name} at {t} s")
        marks[int(frame)] = name
    return rate, marks


FLIGHTS = {name: samples(take) for name, take in FLOCK_TAKES.items() if take.poses}
DEFAULT_TAKES = ("headland", "split", "crow")
MOTION_FPS = 30


def rectangle(panel):
    x, y, width, height = panel
    return f"{width}x{height}+{x}+{y}"


def motion_length(take):
    return (take.lead + take.seconds) * MOTION_FPS


def command(flight, layout, locked, tiled, *, motion=False):
    (width, height), panels = PANELS[layout]
    take = FLOCK_TAKES[flight]
    if motion:
        rate = MOTION_FPS
        frames = motion_length(take)
    else:
        rate, marks = FLIGHTS[flight]
        frames = max(marks) + 1
    focus = panels[1 if layout == "triple" else 0]
    args = [
        "--size",
        f"{width}x{height}",
        "--fps",
        str(rate),
        "--frames",
        str(frames),
        *take.launch(),
        "--portrait-area",
        rectangle(focus),
    ]
    if locked:
        args.append("--locked")
    if tiled:
        args.extend(["--panels", ",".join(map(rectangle, panels))])
    return args
