set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p drafts
movie() {
    local input="$1" output="$2" width="$3" height="$4" quality="$5" step="$6"
    ffmpeg -nostdin -v error -xerror -threads 8 -i "$input" -map_metadata -1 -an \
        -vf "select='not(mod(n,$step))',setpts=N/(30*TB),scale=$width:$height:flags=lanczos+accurate_rnd:out_color_matrix=bt709:out_range=tv,format=yuv420p" \
        -r 30 -c:v libx264 -preset slow -threads 12 -crf "$quality" -g 60 \
        -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 -movflags +faststart \
        -metadata title='Murmuration · The Fjord' -y "$output"
}
movie fjord-dual-4k.mp4 fjord-wide.mp4 3840 1080 15 2
movie fjord-4k.mp4 fjord.mp4 1920 1080 15 2
movie fjord-wide.mp4 drafts/shore-inline.mp4 2048 576 22 1
movie wings.mp4 drafts/wings-inline.mp4 1024 576 22 2
movie witness.mp4 drafts/witness-inline.mp4 1024 576 20 2
python source/player.py
