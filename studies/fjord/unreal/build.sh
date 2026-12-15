#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# != 2 ]]; then
    echo 'Usage: bash build.sh /path/to/UnrealEngine /path/to/build-directory' >&2
    exit 2
fi
engine="$(realpath "$1")"
root="$(realpath -m "$2")"
project="$root/FjordTrial"
uproject="$project/FjordTrial.uproject"
tools="$engine/Engine/Build/BatchFiles"
jobs="${FJORD_JOBS:-6}"
if [[ ! -x "$tools/Linux/Build.sh" || ! -f "$engine/Engine/Build/Build.version" ]]; then
    echo 'Expected a configured Linux Unreal Engine source build' >&2
    exit 2
fi
if [[ "$root/" == "$PWD/"* || ( -e "$project" && ! -f "$root/.fjord-build" ) ]]; then
    echo 'Choose a separate, dedicated build directory' >&2
    exit 2
fi
mkdir -p "$project/Binaries/Linux" "$root/cache"
touch "$root/.fjord-build"
cp -R FjordTrial/. "$project/"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$root/target}"
cargo build --manifest-path bridge/Cargo.toml --locked --release
install -m755 "$CARGO_TARGET_DIR/release/libfjord_unreal.so" "$project/Binaries/Linux/"
python3 shaders.py "$project/Content/Fjord"
unset DISPLAY WAYLAND_DISPLAY SWAYSOCK I3SOCK DBUS_SESSION_BUS_ADDRESS
export SDL_VIDEO_DRIVER=dummy
export DOTNET_CLI_TELEMETRY_OPTOUT=1
cd "$engine"
build_target() {
    local target="$1"
    shift
    bash "$tools/Linux/Build.sh" "$target" Linux Development -NoUBA -NoXGE -NoDebugInfo \
        -NoHotReload "-MaxParallelActions=$jobs" "$@"
}
build_target ShaderCompileWorker
build_target UnrealPak
build_target FjordTrialEditor "-Project=$uproject"
build_target FjordTrial "-Project=$uproject"
Engine/Binaries/Linux/UnrealEditor-Cmd "$uproject" -run=cook "-corelimit=$jobs" -targetplatform=Linux \
    -map=/Engine/Maps/Entry -SkipZenStore -NoSound -NoAnalytics -NoSplash -NoTraceServer \
    -nullrhi -norenderthread -unattended -NoCrashDialog -NoCrashReports -NoScreenMessages \
    -stdout '-DDC=(Local)' "-LocalDataCachePath=$root/cache"
bash "$tools/RunUAT.sh" BuildCookRun "-project=$uproject" -platform=Linux \
    -clientconfig=Development -nop4 -skipbuild -skipcook -stage -pak -skipiostore \
    -skipzenstore -nodebuginfo -unattended -utf8output
dest="$project/Saved/StagedBuilds/Linux/FjordTrial"
install -m755 "$project/Binaries/Linux/libfjord_unreal.so" "$dest/Binaries/Linux/"
mkdir -p "$dest/Content/Fjord"
cp -p "$project/Content/Fjord/"{*.spv,layout.json} "$dest/Content/Fjord/"
test -x "$dest/Binaries/Linux/FjordTrial"
echo "$dest/Binaries/Linux/FjordTrial"
