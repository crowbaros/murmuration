import re
from pathlib import Path


def command(binary, pack, profile, size):
    return [
        binary,
        "-sdlvideodriver=wayland",
        "-vulkan",
        "-sm5",
        "-NoSplash",
        "-NoLoadingScreen",
        "-NoAnalytics",
        "-NoSound",
        "-NoScreenMessages",
        "-NoTraceServer",
        "-NoCrashDialog",
        "-NoCrashReports",
        "-unattended",
        "-stdout",
        "-FullStdOutLogOutput",
        "-SaveToUserDir",
        f"-UserDir={profile}",
        f"-ResX={size[0]}",
        f"-ResY={size[1]}",
        f"-FjordPack={pack}",
    ]


def capture(binary, pack, job):
    return [
        *command(binary, pack, job.parent / "profile", (1920, 1080)),
        "-windowed",
        "-NoVSync",
        "-NoThreadTimeout",
        "-NoTimeouts",
        f"-FjordJob={job}",
    ]


def live(binary, pack, profile, size, cue, hz, feedback=None, *, fullscreen=True):
    return [
        *command(binary, pack, profile, size),
        "-ini:Engine:[SystemSettings]:r.PSOPrecache.GlobalShaders=0",
        "-windowed",
        *(["-FjordFullscreen"] if fullscreen else []),
        "-VSync",
        "-vulkanpresentmode=2",
        *([f"-FjordCue={cue}"] if cue else []),
        f"-FjordFPS={hz}",
        *([f"-FjordFeedback={feedback}"] if feedback else []),
    ]


def wayland_settings(*, fullscreen):
    settings = {
        "SDL_VIDEO_DRIVER": "wayland",
        "SDL_VIDEODRIVER": "wayland",
        "SDL_AUDIODRIVER": "dummy",
    }
    if fullscreen:
        settings["SDL_VIDEO_WAYLAND_SCALE_TO_DISPLAY"] = "1"
    return settings


def environment(env, *, fullscreen=False):
    display = Path(env["WAYLAND_DISPLAY"])
    runtime = Path(env["XDG_RUNTIME_DIR"])
    if (
        env.get("WLR_BACKENDS") != "headless"
        or display.parent != Path(".")
        or not (runtime / display).is_socket()
    ):
        raise ValueError("Expected a private compositor")
    settings = {**env, **wayland_settings(fullscreen=fullscreen)}
    settings.pop("DBUS_SESSION_BUS_ADDRESS", None)
    return settings


def verify(log, digest, frames=None):
    if (
        f"Fjord ready pack={digest} " not in log
        or re.search(
            r"\b(ERROR|Error|Fatal):|\[Error:Validation|Control listening", log
        )
        or "Fjord presentation failed" in log
    ):
        raise RuntimeError("Unreal reported a runtime error or an unexpected build")
    if frames is not None:
        reported = re.findall(r"Fjord complete frames=(\d+) ", log)
        if list(map(int, reported)) != frames:
            raise RuntimeError("Incomplete Unreal recording")
