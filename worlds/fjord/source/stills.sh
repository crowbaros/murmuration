set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p frames
still() {
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 "The Fjord.blend" --python source/render.py -- "frames/$1.png" --at "$2" --camera "$3" --width "$4" --samples 144 --depth 16 --no-blur "${@:5}"
}
framing() {
    local base="frames/$1"
    magick "${base}-32x9.png" -gravity center -crop 3840x2160+0+0 +repage -strip PNG48:"${base}-16x9.png"
    magick "${base}-32x9.png" -gravity center -crop 5120x2160+0+0 +repage -strip PNG48:"${base}-ultrawide.png"
}
still great-crow-32x9 18.8 1 7680
framing great-crow
magick frames/great-crow-16x9.png -crop 1120x630+2540+1050 +repage -strip PNG48:frames/waterfall.png
still witness-study 34.3 3 3840
still witness-profile 34.3 5 3840
still witness-portrait 34.3 3 11520 --height 6480 --region 4200 1200 3000 4200
still witness-detail 34.3 3 11520 --height 6480 --region 5880 2820 1140 672
still witness-32x9 34.3 1 7680
framing witness
magick frames/witness-32x9.png -crop 3840x2160+0+0 +repage -strip PNG48:frames/witness-left-4k.png
magick frames/witness-32x9.png -crop 3840x2160+3840+0 +repage -strip PNG48:frames/witness-right-4k.png
still blue-hour-32x9 1 1 7680 --empty
framing blue-hour
still wing-study 19.1 4 3840
still first-turn 12.5 1 7680
still crossing 29.3 1 7680
still eastbound 28.48 1 3840
still westbound 30.99 1 3840
