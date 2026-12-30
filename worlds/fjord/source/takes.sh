set -euo pipefail
cd "$(dirname "$0")/.."
take() {
    local name="$1" lens="$2" first="$3" stop="$4" samples="$5"
    local root="drafts/$name" fps="${6:-60}" width="${7:-1920}" height="${8:-1080}"
    local frames=$((stop - first))
    local key
    key=$(sha256sum "The Fjord.blend" source/render.py source/takes.sh | sha256sum | cut -c1-12)
    local stage="$root-$key"
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 "The Fjord.blend" --python source/render.py -- "$stage" --camera "$lens" --first "$first" --stop "$stop" --width "$width" --height "$height" --fps "$fps" --samples "$samples" --resume
    ffmpeg -nostdin -v error -xerror -framerate "$fps" -start_number "$first" -i "$stage/%05d.png" -an -frames:v "$frames" -map_metadata -1 \
        -vf 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p' \
        -c:v libx264 -crf 13 -preset slow -threads 12 -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 \
        -movflags +faststart -metadata title="Murmuration · The Fjord · $name" -y "$stage/take.mp4"
    [[ $(ffprobe -v error -of csv=p=0 -show_entries stream=nb_frames "$stage/take.mp4") == "$frames" ]]
    mv "$stage/take.mp4" "$name.mp4"
}
case "${1:-all}" in
    witness) take witness 3 1989 2121 72 ;;
    profile) take profile 5 1989 2121 96 ;;
    profile-4k) take profile-4k 5 1989 2121 96 60 3840 2160 ;;
    witness-4k) take witness-4k 3 1989 2121 72 60 3840 2160 ;;
    witness-shore) take witness-shore 1 1989 2121 48 60 3840 1080 ;;
    close-pass)
        for view in profile-4k witness-4k witness-shore; do
            bash source/takes.sh "$view"
        done
        ;;
    wings) take wings 4 858 1398 48 ;;
    dolly) take dolly 2 0 1152 36 30 3840 ;;
    all)
        take witness 3 1989 2121 72
        take profile 5 1989 2121 96
        take wings 4 858 1398 48
        take dolly 2 0 1152 36 30 3840
        ;;
    *) exit 2 ;;
esac
