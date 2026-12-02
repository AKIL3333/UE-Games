#!/bin/bash
# film_clip.sh <game dir> <N> <seconds> [game args...]: films clip N with the game's own recorder and encodes it for the
# clip checks: <game>/Saved/clips/clip<N>.mp4 beside clip<N>_director.csv, _track.csv and (if the game wrote one) _meta.json.
# The game must start FFilmRecorder on -clip=<N> (frames with -filmframes) and quit at -quitat=<s>, as the template's game
# mode does. 1920x1080 at 60 fps, fixed time step, so every frame is game time /60 however slowly it draws.
# Then: bash ../../ue-visual-quality/scripts/checks/run_all.sh <game dir> <N>
# env: as run_game.sh; KEEP_FRAMES=1 keeps the PNG folder (default: moved to Saved/clips/frames_old/ after a good encode).
set -u
S=$(cd "$(dirname "$0")" && pwd)
[ $# -ge 3 ] || { echo "usage: film_clip.sh <game dir> <N> <seconds> [game args...]" >&2; exit 2; }
G=$(cd "$1" && pwd); N=$2; SECS=$3; shift 3
C="$G/Saved/clips"; F="$C/clip${N}_frames"; mkdir -p "$C"
if [ -d "$F" ]; then mkdir -p "$C/frames_old"; mv "$F" "$C/frames_old/clip${N}_frames.$(date +%s)"; fi
RX=1920 RY=1080 FPS=60 TAG="film$N" bash "$S/run_game.sh" "$G" "$(awk "BEGIN{print int($SECS*20+900)}")" \
  -clip=$N -filmframes -quitat=$SECS "$@"
rows=$(( $(wc -l < "$F/frames.csv" 2>/dev/null || echo 1) - 1 )); pngs=$(ls "$F"/f_*.png 2>/dev/null | wc -l)
[ "$pngs" -gt 0 ] || { echo "FILM_CLIP PROBLEM no frames in $F (does the game start the recorder on -clip=?)"; exit 1; }
ffmpeg -v error -y -framerate 60 -start_number 0 -i "$F/f_%06d.png" -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p \
  "$C/clip$N.mp4" || { echo "FILM_CLIP PROBLEM ffmpeg"; exit 1; }
n=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$C/clip$N.mp4")
tr=$(( $(wc -l < "$C/clip${N}_track.csv") - 1 ))
st=ok; [ "$pngs" -eq "$rows" ] && [ "$n" -eq "$pngs" ] && [ "$tr" -eq "$pngs" ] || st=PROBLEM
echo "FILM_CLIP $st clip=$C/clip$N.mp4 frames_csv=$rows pngs=$pngs video=$n track_rows=$tr"
if [ $st = ok ] && [ "${KEEP_FRAMES:-0}" != 1 ]; then mkdir -p "$C/frames_old"; mv "$F" "$C/frames_old/clip${N}_frames.$(date +%s)"; fi
[ $st = ok ]
