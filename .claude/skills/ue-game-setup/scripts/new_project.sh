#!/bin/bash
# new_project.sh <Name> <parent dir>: a new C++ Unreal game at <parent dir>/<Name>, ready to compile, run and film.
# Name: a letter, then letters and digits (it becomes the module and class names).
# The project holds a game mode that lights a starter scene from code and films it on request (-clip=<N>, see
# film_clip.sh), the film recorder from ue-visual-quality, the pose log from ue-character-locomotion, Docs/, Tools/ and
# RawAssets/. Next steps are printed at the end.
set -eu
[ $# -eq 2 ] || { echo "usage: new_project.sh <Name> <parent dir>" >&2; exit 2; }
N=$1; P=$2
[[ "$N" =~ ^[A-Za-z][A-Za-z0-9]{1,39}$ ]] || { echo "SETUP_PROBLEM name must be a letter then letters or digits: $N" >&2; exit 2; }
S=$(cd "$(dirname "$0")" && pwd)
TPL="$S/../templates/project"
REC="$S/../../ue-visual-quality/scripts/reference"
POSE="$S/../../ue-character-locomotion/scripts/PoseLog.h"
G="$P/$N"
[ -e "$G" ] && { echo "SETUP_PROBLEM $G already exists" >&2; exit 2; }
[ -f "$REC/FilmRecorder.h" ] || { echo "SETUP_PROBLEM no FilmRecorder in $REC (the ue-visual-quality skill must sit beside this one)" >&2; exit 2; }
[ -f "$POSE" ] || { echo "SETUP_PROBLEM no $POSE (the ue-character-locomotion skill must sit beside this one)" >&2; exit 2; }
mkdir -p "$G"
( cd "$TPL" && find . -type f ) | while read -r f; do
  out="$G/${f//__NAME__/$N}"
  mkdir -p "$(dirname "$out")"
  sed "s/__NAME__/$N/g" "$TPL/$f" > "$out"
done
cp "$REC/FilmRecorder.h" "$REC/FilmRecorder.cpp" "$POSE" "$G/Source/$N/"
mkdir -p "$G/Docs" "$G/Tools" "$G/RawAssets" "$G/Content"
echo "NEW_PROJECT ok $G"
cat <<EOF
Next:
  bash $S/compile.sh $G                       # the editor build
  bash $S/py_run.sh $G $S/make_map.py         # the first map, /Game/Maps/Main
  bash $S/film_clip.sh $G 1 3                 # a 3 s test film: Saved/clips/clip1.mp4 and its logs
Skills into the game (from the skills repo): bash .claude/install_skills.sh $G
EOF
