#!/bin/bash
# run_game.sh <game dir> <max seconds> [game args...]: runs the uncooked game through the editor binary, hidden:
# offscreen (no display needed, but a Vulkan GPU), no sound, fixed time step. Pass the game's own quit flag too
# (the template's is -quitat=<s>); <max seconds> is only a safety cap.
# env: RX RY (1920 1080)  FPS (60)  GPU (default: the one with the most free memory)  TAG (run)  TAIL (40)
# Log: <game>/Saved/Logs/run_<TAG>.log. The game's own lines (LogTemp) and errors are printed at the end.
set -u
. "$(dirname "$0")/ue_env.sh"
need_engine
[ $# -ge 2 ] || { echo "usage: run_game.sh <game dir> <max seconds> [game args...]" >&2; exit 2; }
G=$(cd "$1" && pwd); SECS=$2; shift 2
U=$(game_uproject "$G")
ls "$G"/Binaries/Linux/libUnrealEditor-*.so >/dev/null 2>&1 || { echo "SETUP_PROBLEM no editor build: run compile.sh $G first" >&2; exit 2; }
RX=${RX:-1920}; RY=${RY:-1080}; FPS=${FPS:-60}; TAG=${TAG:-run}; GPUI=$(pick_gpu)
LOG="$G/Saved/Logs/run_$TAG.log"; mkdir -p "$G/Saved/Logs"; rm -f "$LOG"
UE_SKIP_UBT_SDK_SETUP=1 timeout --kill-after=15 "${SECS}s" "$UE_EDITOR" "$U" -game -RenderOffscreen -windowed -ForceRes \
  -ResX=$RX -ResY=$RY -unattended -nosplash -nosound -UseFixedTimeStep -FPS=$FPS -graphicsadapter=$GPUI "$UE_QUIET_INI" \
  "-abslog=$LOG" "$@" </dev/null >/dev/null 2>&1
rc=$?
{ [ $rc -eq 124 ] || [ $rc -eq 137 ]; } && echo "RUN TIMEOUT: killed after ${SECS}s"
grep -ah "LogTemp: \(Display\|Warning\|Error\)\|Error:\|Failed to compile Material" "$LOG" 2>/dev/null \
  | grep -v "UnifiedErrorTest" | sed -e 's/^\[[^]]*\]\[[ 0-9]*\]//' -e 's/LogTemp: Display: //' | tail -${TAIL:-40}
echo "RUN exit=$rc gpu=$GPUI log=$LOG"
exit $rc
