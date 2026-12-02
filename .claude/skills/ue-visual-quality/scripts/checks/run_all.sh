#!/bin/bash
# run_all.sh <project_dir> <N>: every clip check on <project_dir>/Saved/clips/clip<N>, then a table.
# v2: status N/A = nothing measurable (shadow at night). Flicker informs (INFO, never fails the run): a worst over 3
# means look at its map; rain and fast moves past the lens score high too (review-loop.md §10). --thin 5 by default.
# A clip<N>_pose.csv beside the clip adds the motion check (feet, shake, yaw, crab per actor; INFO only).
# A clip<N>_grips.txt (contact_check.py's output for the clip's holds) adds the grips row (INFO only).
# A check whose clip log is missing (director, track, meta) never passes on no evidence: a gate FAILs naming the file,
# the others print N/A, and the run ends with a CHECKS_NOT_RUN line: the game must write those logs (README "Before the
# first film").
# Python: $PY, else the tools venv ($TOOLS_DIR, default ~/ue-tools: venv/py311), else python3; it must import NumPy,
# OpenCV and Pillow or the run stops before any check (exit 2).
# Extra arguments per check through env vars, e.g. FOCUS_ARGS="--rack 300,330" EXPO_ARGS="--range 900,1500".
# JSON results land beside the clip (clip<N>_<check>.json); logs in clip<N>_checklogs/.
set -u
[ $# -eq 2 ] || { echo "usage: run_all.sh <project_dir> <N>   (the game's project folder and the clip number, e.g. run_all.sh . 3)" >&2; exit 2; }
T=$(cd "$(dirname "$0")" && pwd)
if [ -z "${PY:-}" ]; then
  for c in "${TOOLS_DIR:-$HOME/ue-tools}/venv/py311/bin/python" "${TOOLS_DIR:-$HOME/ue-tools}/venv/py311/Scripts/python.exe" python3; do
    if command -v "$c" >/dev/null 2>&1 || [ -x "$c" ]; then PY=$c; break; fi
  done
fi
PY=${PY:-python3}
if ! m=$("$PY" -c "import numpy, cv2, PIL" 2>&1); then
  echo "RUN_ALL_PROBLEM $PY cannot run the checks ($(echo "$m" | tail -1)): point PY= at a Python with NumPy, OpenCV and Pillow (the tools venv from install_tools.sh has them)" >&2; exit 2
fi
for c in ffmpeg ffprobe; do command -v $c >/dev/null 2>&1 || { echo "RUN_ALL_PROBLEM $c is not on the PATH" >&2; exit 2; }; done
P="$1/Saved/clips/clip$2"
N=$2
if [ ! -f "$P.mp4" ]; then
  echo "no $P.mp4" >&2
  case "$1" in *clips|*clips/) echo "  give the project folder, not its clips folder: run_all.sh <project_dir> $2" >&2;; esac
  exit 2
fi
L="${P}_checklogs"; mkdir -p "$L"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
declare -a ROWS

row() { # name status summary
  ROWS+=("$(printf '%-18s %-5s %s' "$1" "$2" "$3")")
}
# the clip logs each check reads; without them a reader returns nothing and the check would pass on no evidence
NOTRUN=""
has() { [ -f "${P}_$1" ]; }
needs() { # name FAIL|N/A file...: a gate whose log is missing FAILs (it cannot pass on no evidence); others are N/A
  local n=$1 st=$2; shift 2; local miss=""
  for f in "$@"; do has "$f" || miss="$miss clip${N}_$f"; done
  [ -z "$miss" ] && return 0
  if [ "$st" = FAIL ]; then row "$n" FAIL "no${miss}: this gate cannot run without it; the game must write it (README: Input format)"
  else row "$n" N/A "no${miss}: the game does not write it (README: Input format)"; fi
  case " shadow " in *" $n "*) ;; *) NOTRUN="$NOTRUN $n";; esac   # optional checks are not listed as not run
  return 1
}
new() { # name script args...
  local n=$1 s=$2; shift 2
  nice -n 19 $PY "$T/$s" "$P" "$@" > "$L/$n.txt" 2>&1
  local line; line=$(grep -E "^[A-Z_]+ (PASS|FAIL|N/A) " "$L/$n.txt" | tail -1)
  local st; st=$(echo "$line" | cut -d' ' -f2)
  # inform-only checks (review-loop.md §10) report INFO in place of FAIL and never fail the run
  case " focus shadow look_color rim_ratio framing " in *" $n "*) [ "$st" = FAIL ] && st=INFO;; esac
  if [ -z "$line" ]; then row "$n" ERROR "$(tail -1 "$L/$n.txt")"; else row "$n" "$st" "$(echo "$line" | cut -d' ' -f3-)"; fi
}
row logs INFO "director=$(has director.csv && echo yes || echo NO) track=$(has track.csv && echo yes || echo NO) meta=$(has meta.json && echo yes || echo NO) pose=$(has pose.csv && echo yes || echo no) grips=$(has grips.txt && echo yes || echo no)"
needs cut_reasons FAIL director.csv && new cut_reasons check_cut_reasons.py ${CUT_ARGS:-}
needs focus N/A director.csv track.csv && new focus focus_check.py ${FOCUS_ARGS:-}
needs shadow N/A track.csv meta.json && new shadow shadow_check.py ${SHADOW_ARGS:-}
new exposure exposure_curve.py ${EXPO_ARGS:-}
needs passthrough N/A director.csv && new passthrough passthrough_check.py ${PASS_ARGS:-}
# optional look checks: run only when their target args are given, e.g. LOOK_ARGS="--frames 395-634 --sat-min 0.4"
[ -n "${LOOK_ARGS:-}" ] && new look_color look_color.py $LOOK_ARGS
[ -n "${RIM_ARGS:-}" ] && new rim_ratio rim_ratio.py $RIM_ARGS

# the motion check (ue-character-locomotion) when the game wrote clip<N>_pose.csv: inform only, never fails the run
if [ -f "${P}_pose.csv" ]; then
  M="$T/../../../ue-character-locomotion/scripts/motion_checks.py"
  nice -n 19 $PY "$M" "${P}_pose.csv" ${MOTION_ARGS:-} > "$L/motion.txt" 2>&1
  m=$(grep '^MOTION_RESULT' "$L/motion.txt" | tail -1)
  if [ -z "$m" ]; then row motion ERROR "$(tail -1 "$L/motion.txt")"; else row motion INFO "${m#MOTION_RESULT }"; fi
fi

# the grips row (ue-tool-control-rig-grips): contact_check.py's output for each kind of hold in the clip, in clip<N>_grips.txt.
# Inform only (review-loop.md §10): INFO when a hold is past the skill's targets, never fails the run
if [ -f "${P}_grips.txt" ]; then
  read gn gh gm gi gt <<< "$(awk '
    /^CONTACT_RESULT/ { n++; for (i = 2; i <= NF; i++) { split($i, a, "=");
      if (a[1] == "gap_max_cm" && a[2] + 0 > gm) gm = a[2] + 0; if (a[1] == "inside_max_cm" && a[2] + 0 > im) im = a[2] + 0 } }
    /^HANDS_RESULT/ { h++; for (i = 2; i <= NF; i++) { split($i, a, "="); if (a[1] == "frames_through") ft += a[2] } }
    END { printf "%d %d %.2f %.2f %d\n", n, h, gm, im, ft }' "${P}_grips.txt")"
  gs="holds=$gn gap_max_cm=$gm inside_max_cm=$gi hands_checked=$gh hands_frames_through=$gt"
  if [ "$gn" -eq 0 ]; then row grips ERROR "no CONTACT_RESULT in ${P}_grips.txt"
  elif awk "BEGIN{exit !($gm > ${GRIP_GAP:-0.1} || $gi > ${GRIP_INSIDE:-0.1} || $gt > 0)}"; then row grips INFO "past the grip targets: $gs"
  else row grips PASS "$gs"; fi
fi

# check_cam_jumps.py reads a take dir with frames.csv: build it from track + director
if needs cam_jumps FAIL track.csv; then
$PY "$T/check_common.py" --frames-csv "$P" "$TMP/take" > "$L/cam_jumps.txt" 2>&1
nice -n 19 $PY "$T/check_cam_jumps.py" "$TMP/take" --no-png ${JUMP_ARGS:-} >> "$L/cam_jumps.txt" 2>&1
c=$(grep -E "^CUTS_(OK|FAIL)" "$L/cam_jumps.txt" | tail -1)
fm=$(grep -o 'not jumps): [0-9]*' "$L/cam_jumps.txt" | grep -o '[0-9]*$'); fm=${fm:-0}   # v2: smooth over-limit steps, not failed
case "$c" in CUTS_OK*) row cam_jumps PASS "$(grep -c '^CAMERA_JUMP' "$L/cam_jumps.txt") jumps, fast smooth steps $fm";; CUTS_FAIL*) row cam_jumps FAIL "${c#CUTS_FAIL } (fast smooth steps $fm)";; *) row cam_jumps ERROR "$(tail -1 "$L/cam_jumps.txt")";; esac
fi

# framing: the subject's logged screen box on the play camera (inform)
needs framing N/A track.csv && new framing framing_check.py ${FRAMING_ARGS:-}

# ../flicker_scan.py reads a frame folder; worst block > 3 levels: look at its map (inform only)
mkdir -p "$TMP/f" && ffmpeg -v error -i "$P.mp4" -q:v 2 -start_number 0 "$TMP/f/f_%06d.jpg"
nice -n 19 $PY "$T/../flicker_scan.py" "$TMP/f" --json "${P}_flicker.json" --quiet ${FLICKER_ARGS:---thin 5} > "$L/flicker.txt" 2>&1
s=$(grep '^SUMMARY' "$L/flicker.txt" | tail -1)
if [ -z "$s" ]; then row flicker_scan ERROR "$(tail -1 "$L/flicker.txt")"
else w=$(echo "$s" | grep -o 'worst=[0-9.]*' | cut -d= -f2)
  if awk "BEGIN{exit !($w > 3)}"; then row flicker_scan INFO "over 3, look at the map: ${s#SUMMARY }"; else row flicker_scan PASS "${s#SUMMARY }"; fi
fi
# ../altscan.py: blocks flipping up-down-up frame to frame (a strobe), as against motion; read it beside flicker_scan
nice -n 19 $PY "$T/../altscan.py" "$P.mp4" --json "${P}_altscan.json" ${ALT_ARGS:-} > "$L/altscan.txt" 2>&1
s=$(grep '^ALTSCAN' "$L/altscan.txt" | tail -1)
if [ -z "$s" ]; then row strobe ERROR "$(tail -1 "$L/altscan.txt")"
else nw=$(echo "$s" | grep -o 'windows=[0-9]*' | cut -d= -f2)
  if [ "${nw:-0}" -gt 0 ]; then row strobe INFO "${s#ALTSCAN } at $(grep '^ALT ' "$L/altscan.txt" | head -3 | awk '{print $2}' | tr '\n' ' ')(open those frames)"
  else row strobe PASS "${s#ALTSCAN } (no block flips frame to frame: any flicker_scan window is motion)"; fi
fi

echo "== clip$2  ($P)"
printf '%-18s %-5s %s\n' check status summary
printf '%s\n' "${ROWS[@]}"
[ -n "$NOTRUN" ] && echo "CHECKS_NOT_RUN$NOTRUN: their clip logs are missing (ue-visual-quality scripts/checks/README.md, Input format)"
printf '%s\n' "${ROWS[@]}" | grep -qE '^\S+ +(FAIL|ERROR)' && exit 1 || exit 0
