#!/usr/bin/env bash
# Join frames and sound:  ./encode.sh FRAMES_DIR FPS SOUND.wav OUT.mp4
set -euo pipefail
F="$1"; FPS="$2"; A="$3"; O="$4"
ffmpeg -hide_banner -loglevel error -y -framerate "$FPS" -i "$F/%04d.png" -i "$A" -map 0:v -map 1:a \
  -vf "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p" -c:v libx264 -preset slow -crf 18 -maxrate 32M -bufsize 64M \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -af volume=-0.8dB -c:a aac -b:a 256k -movflags +faststart -shortest "$O"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,duration -of default=nw=1 "$O"
ffmpeg -hide_banner -nostats -i "$O" -af ebur128=peak=true -f null - 2>&1 | tail -14 | grep -E ' I:|Peak:' || true
