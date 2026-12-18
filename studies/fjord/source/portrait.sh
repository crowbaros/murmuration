set -euo pipefail
cd "$(dirname "$0")/.."
blender -b --factory-startup --disable-autoexec --python-exit-code 1 "The Fjord.blend" --python source/flock_portrait.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 "In Flight.blend" --python source/render_portrait.py
