"""Assemble a relocatable pair and the offline checks for the current desktop."""

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parent / "native"
MODULES = (
    "screen_visit",
    "screen_compare",
    "screen_report",
    "discharge",
    "return_crossing",
    "join_motion",
    "inlet",
    "inlet_report",
    "windows",
    "playback",
    "report",
    "separation",
    "builds",
    "measure",
    "unreal_player",
    "shots",
    "frames",
    "crossing",
)

START = """#!/bin/sh
set -eu
base=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
(cd "$base" && sha256sum --check --strict --quiet SHA256SUMS)
usage() {
  cat <<'END'
A visit or crossing opens a silent flight on every current Wayland display.
Input ends it early. Choose physical or virtual and a new output directory.

  ./Check visit physical OUTPUT [--profile eco|balanced] [--power ac|battery]
  ./Check visit virtual OUTPUT [--length check|five|twenty] [--pressure]
  ./Check report VISIT [VISIT ...] [--hitches] [--gap-ms MS]
                 [--sections minutes|moments] [--between A B]
  ./Check compare FIRST SECOND [--gap-ms MS] [--between A B]
  ./Check compare --crossings FIRST SECOND [--gap-ms MS]
  ./Check crossing physical OUTPUT
  ./Check crossing virtual OUTPUT
  ./Check replay OUTPUT [--strips | --motion NEW_FOLDER]

Report reads one or more visits with the same settings. Compare reads two
visits or two crossings. Replay reads one crossing. All three run offline
without opening windows. See Read me.txt.
END
}
case "${1:-}" in
  ""|-h|--help) usage; exit 0 ;;
  compare|report)
    action=$1
    shift
    exec python3 -BS "$base/trial/screen_$action.py" "$base/player/fjord" \\
      "$base/player/Fjord.pack" "$@" ;;
  replay)
    shift
    exec python3 -B "$base/trial/return_crossing.py" "$base/player/fjord" \\
      "$base/player/Fjord.pack" --replay "$@" ;;
  visit|crossing) action=$1 ;;
  *) usage >&2; exit 2 ;;
esac
case "${2:-}" in
  physical|virtual) display=$2 ;;
  *) usage >&2; exit 2 ;;
esac
shift 2
if [ "$action" = visit ]; then
  exec python3 -BS "$base/trial/screen_visit.py" "$base/player/fjord" \\
    "$base/player/Fjord.pack" --display "$display" "$@"
fi
exec python3 -BS "$base/trial/return_crossing.py" "$base/player/fjord" \\
  "$base/player/Fjord.pack" --current "$display" --measure-only "$@"
"""

HELP = """The Fjord · Screen checks

Use a trusted copy of this whole folder. ./Check verifies the included
files for accidental changes. It sends no readings anywhere. The local
player and pack, build record, licences and notices are under player/.

Requires a compatible Linux system, Python 3.11+, GNU sha256sum and a
Vulkan driver. Live visits require Wayland presentation feedback. Choose
physical for a real desktop and virtual for a test compositor. You supply
this label. A flight takes over all screens until the timer ends, a key
is pressed or the pointer moves. Normal lock and sleep rules still apply.

From this folder, set RUN to a private directory outside it. Use a new
name for each visit. Start with a short check. For example, on a laptop
with integrated graphics running on battery power, use

  ./Check visit physical "$RUN/example" --gpu integrated --power battery

Use --power ac for mains power or omit the flag when unsure. Only battery
collects wattage, from discharging system batteries. The check compares
whole-machine drain with the desktop before launch. External panels can
have separate power. The short result checks the setup. Allow a minute
of warmup before a five- or twenty-minute measurement by choosing
--length five or --length twenty. Compare --profile eco and --profile
balanced in alternating order under the same conditions. Add --natural
to skip spectacles, --locked to hold the camera still.

On physical or virtual visits add --pressure to measure system-wide
waits for CPU, memory and I/O on Linux with PSI. Report and compare
show the percentage of measured time with at least one task waiting
for each resource. The three percentages can overlap. They describe
the whole system. They do not tell you which task waited or why.

Read tables/live.csv for cadence and tables/hitches.csv for long gaps.
When complete, tables/battery.csv gives the discharge rate and energy
for the measured interval. Missing readings give no estimate. Compare
only visits with the same conditions. See tables/resources.csv for CPU
and memory if the process samples arrived on time. The readings/ folder
contains numerical logs, file digests and the selected settings. Keep
partial runs separate. Review the files before sharing anything.

Review a series of visits with the same profile, camera, spectacles,
power source, screens and GPU. For example, after three five-minute
visits and a twenty-minute visit, run

  ./Check report "$RUN/a" "$RUN/b" "$RUN/c" "$RUN/long" --hitches

Numbering follows the order above. Each screen gets its own 99% timing
check at each visit. Setup checks are listed separately. Hitches end at
the world time shown in seconds from the measured opening. Compare Gap
with Step and Next. The gap is the time between presentations. Step gives
the advance of the world at that picture and Next the advance at the
following picture. A dash means the measurement ended. Omit --hitches
for the shorter report. Inspect detail changes and motion by eye as well.
Report and Compare read the original logs and leave them in place.

Try --sections minutes to find a rough stretch. End (s) locates the
longest wait in each row. Use --sections moments to see the 30 seconds
around each Long evening reference turn and all the time between them.
The times stay the same when you switch off spectacles or use the fixed
camera. Each interval belongs to the later picture on the world clock.

Compare two completed visits on the same system without opening a window.

  ./Check compare "$RUN/eco" "$RUN/balanced"

Use the same screen modes, GPU, driver, brightness and desktop load. Vary
one of profile, camera, spectacles or power source, or compare repeats.
The first folder is the left column. Compare reads the numerical logs
again and leaves both folders alone. The allowance uses the lower of the
profile cap and each screen's refresh rate. Beyond 1.25× and Beyond 2×
sum the time past each threshold, in milliseconds. A hitch exceeds two
frame budgets. An uneven step advances the world
by less than half a frame or more than one and a half. Compare world
seconds per second with the error between individual world steps and
presentation intervals. For several screens, each gap is weighted by
the time the pictures stayed up together.

On two or more screens, add --gap-ms 8 to report or either compare
command. A hold begins when the world times on display differ by more
than eight milliseconds. It can span several changes of picture. The
extra table gives the time spent apart, the number of holds, how many
lasted over 16 ms and when the longest one started. Start times are in
seconds from the first common presentation after warmup. Unchanged gives
the longest time above the threshold with no new pictures on any panel.
Use a different threshold to suit the flight. These numbers cannot predict
visibility.

To study just one join in a panorama, choose two numbers from the screen
headings. Use --between 1 3 with report or compare on visit folders. This
keeps pacing and hitches for every screen and measures the gap over the
common presentation time of screens 1 and 3. Ahead is the share of that
time when the indicated screen shows a later moment in the flight. The
hold clock also starts with this pair. A crossing always uses both screens.

Power source and GPU class are your labels. Check battery sensor methods
and desktop watts before drawing conclusions about energy use. Missing
readings give no estimate.

To follow a bird across two adjacent 1920 × 1080 screens at scale one,
align the top edges and use 60 Hz with 60 or 120 Hz in either order.
The check also accepts 59.94 and 119.88 Hz.

  ./Check crossing physical "$RUN/join"
  ./Check replay "$RUN/join" --strips

The flight lasts 30 seconds. The player checks the number of screens
and their sizes before launch. Other layout and timing checks follow
the flight. Read summary.json for presentation timings.
After the live checks, replay the same folder to write crossing.json.
Optional --strips needs NumPy and Pillow and redraws the held views from
the reported times. No part of the check photographs the desktop. Check
the actual join separately. Presentation times cannot establish scanout.

For a repeat, run another crossing in a new folder with the same player
and pack. To compare two runs, including a change in refresh rates, use

  ./Check compare --crossings "$RUN/join" "$RUN/second"

This reads the original timing logs and uses the player to follow bird
1026 offline. No separate replay is needed. Read each column from left
screen to right screen, then compare the outward and return crossings.
Split is the time both screens held the centre or neither did. A skipped
steering step can prevent reconstruction. The timings remain available.
Keep the hardware, driver and desktop load the same.

To see a second around each crossing at 1/16 speed, use

  ./Check replay "$RUN/join" --motion "$RUN/films"

Choose a new folder. This reads the original measurements without changing
them. Install NumPy, FFmpeg with libx264 and ffprobe for this option. In
right.mp4 and left.mp4, watch the middle view. Each half shows the moment
reported for its own panel. The views on either side show one moment across
both halves. The lower row magnifies the centre six times. Pause at eight
seconds to inspect the crossing. Some changes are too brief to see on a
normal screen even in slow motion. The CSV tables give the exact durations.

For instructions and measurement limits, see
https://github.com/crowbaros/murmuration/tree/main/studies/fjord/trial
"""


def build(record, player, pack, output):
    output = output.absolute()
    output.mkdir(mode=0o700)
    try:
        subprocess.run(
            [
                sys.executable,
                "-B",
                NATIVE / "stage.py",
                record,
                player,
                pack,
                output / "player",
            ],
            check=True,
        )
        tools = output / "trial"
        tools.mkdir()
        for name in MODULES:
            shutil.copyfile(HERE / f"{name}.py", tools / f"{name}.py")
        tests = output / "native/tests"
        tests.mkdir(parents=True)
        shutil.copyfile(NATIVE / "tests/wayland.py", tests / "wayland.py")
        (output / "Read me.txt").write_text(HELP)
        start = output / "Check"
        start.write_text(START)
        pins = []
        for source in sorted(output.rglob("*")):
            if source.is_file():
                with source.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                pins.append(f"{digest}  {source.relative_to(output)}\n")
        (output / "SHA256SUMS").write_text("".join(pins))
        start.chmod(0o700)
    except BaseException:
        shutil.rmtree(output)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="trusted native build record")
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="new folder in private storage")
    args = parser.parse_args()
    try:
        build(args.record, args.player, args.pack, args.output)
    except (OSError, subprocess.CalledProcessError) as problem:
        parser.error(str(problem))
