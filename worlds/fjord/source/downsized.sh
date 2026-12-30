set -euo pipefail
cd "$(dirname "$0")/.."
for name in profile witness; do
    temp="drafts/$name-1080.mp4"
    ffmpeg -nostdin -v error -xerror -i "$name-4k.mp4" -an -map_metadata -1 \
        -vf 'scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p' \
        -c:v libx264 -crf 13 -preset slow -threads 12 -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 \
        -movflags +faststart -metadata title="Murmuration · The Fjord · $name" -y "$temp"
    [[ $(ffprobe -v error -of csv=p=0 -show_entries stream=nb_frames "$temp") == 132 ]]
    mv "$temp" "$name.mp4"
done
