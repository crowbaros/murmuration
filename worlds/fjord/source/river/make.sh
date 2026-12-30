set -euo pipefail
cd "$(dirname "$0")/../.."
if (( $# > 1 )) || [[ $# == 1 && "$1" != "--cpu" ]]; then
    printf 'Usage: bash source/river/make.sh [--cpu]\n' >&2
    exit 2
fi
scene=(blender -b --factory-startup --disable-autoexec --python-exit-code 1 'The Fjord.blend')
"${scene[@]}" --python source/render.py -- frames/first-turn.png --at 12.5 --camera 1 --width 7680 --height 2160 --samples 144 --depth 16 --no-blur "$@"
"${scene[@]}" --python source/river/plates.py -- "$@"
for step in shores feathers schools traces roost visibility lunar sprigs skerries narrows divide falls pack; do
    python "source/river/$step.py"
done
