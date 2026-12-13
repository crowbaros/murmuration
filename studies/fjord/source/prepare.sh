set -euo pipefail
cd "$(dirname "$0")/.."
target="${1:-The Fjord.blend}"
if [[ -e "$target" ]]; then
    printf 'A scene exists at %s. Supply a new file name to keep both.\n' "$target" >&2
    exit 1
fi
python source/check_inputs.py
mkdir -p drafts frames review
python source/topography.py --fine
python source/surfaces.py --sky 16384
python source/spruce.py
python source/plumage.py
g++ -Wall -Wextra -std=c++20 -O3 -ffast-math -march=native -fopenmp source/steer.cpp -o drafts/steer
python source/path.py
OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}" drafts/steer drafts/wide-guides.bin drafts/wide-flight.bin
python source/flight_cache.py
python source/encounter.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python source/build.py -- --flock --hero --save "$target" --only-save
blender -b --factory-startup --disable-autoexec --python-exit-code 1 "$target" --python source/inspect_scene.py
