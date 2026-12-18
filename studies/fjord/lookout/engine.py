import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = "Lookout/Lookout.uproject"


def editor(source):
    engine = source.resolve() / "Engine"
    version = json.loads((engine / "Build/Build.version").read_text())
    if (version["MajorVersion"], version["MinorVersion"]) != (5, 9):
        raise ValueError("This scene uses the Unreal Engine 5.9 editor")
    binary = engine / "Binaries/Linux/UnrealEditor"
    if not os.access(binary, os.X_OK):
        raise ValueError("Build the Linux editor first")
    return binary


def settings(root):
    env = os.environ.copy()
    for name in (
        "DISPLAY",
        "WAYLAND_DISPLAY",
        "SWAYSOCK",
        "I3SOCK",
        "DBUS_SESSION_BUS_ADDRESS",
        "PYTHONPATH",
        "PYTHONHOME",
    ):
        env.pop(name, None)
    home = root / "home"
    folders = {
        "HOME": home,
        "XDG_CACHE_HOME": root / "cache",
        "XDG_DATA_HOME": home / ".local/share",
        "XDG_CONFIG_HOME": home / ".config",
        "TMPDIR": root / "tmp",
    }
    for name, value in folders.items():
        value.mkdir(parents=True, exist_ok=True)
        env[name] = str(value)
    env.update(
        DOTNET_CLI_TELEMETRY_OPTOUT="1",
        LD_BIND_NOW="1",
        SDL_VIDEO_DRIVER="dummy",
        OUT=str(root / "assets"),
    )
    return env


def flags(root, jobs):
    if jobs < 1:
        raise ValueError("Expected at least one worker")
    return [
        "-nosound",
        "-NoAnalytics",
        "-NoSplash",
        "-NoTraceServer",
        "-unattended",
        "-NoCrashDialog",
        "-NoCrashReports",
        "-NoScreenMessages",
        "-nop4",
        "-norenderthread",
        f"-corelimit={jobs}",
        "-stdout",
        "-FullStdOutLogOutput",
        "-DDC=(Local)",
        "-SkipZenStore",
        f"-LocalDataCachePath={root / 'cache'}",
    ]


def treatment(take):
    planned = {
        "r.DynamicGlobalIlluminationMethod": 1,
        "r.Lumen.DiffuseIndirect.Allow": 1,
        "r.ReflectionMethod": 1,
        "r.Lumen.Reflections.Allow": 1,
        "r.Lumen.HardwareRayTracing": 0,
        "r.Shadow.Virtual.Enable": 1,
        "r.AntiAliasingMethod": 2,
        "r.ScreenPercentage": 100,
        "r.RayTracing": 0,
    }
    for key, value in planned.items():
        readings = [
            line.split(maxsplit=1)[1]
            for line in take["review"]
            if line.startswith(key + " ")
        ]
        if len(readings) != 1 or float(readings[0]) != value:
            raise ValueError(f"Check Unreal setting {key}")
    return planned


def check_log(log):
    report = log.read_text(errors="replace")
    if re.search(
        r"\b(error|fatal):|Failed to compile Material|Default Material will be used",
        report,
        re.IGNORECASE,
    ):
        raise RuntimeError(f"Unreal reported a problem. See {log.name}")
    return report
