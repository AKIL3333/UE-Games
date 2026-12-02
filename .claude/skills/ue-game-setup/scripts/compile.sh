#!/bin/bash
# compile.sh <game dir> [Target]: builds the game's editor target (default <Name>Editor, Development, Linux).
# Prints errors, warnings and the result line; full log in <game>/Saved/Logs/build_<Target>.log.
# Then prove it really rebuilt: ue-visual-quality scripts/checks/build_fresh.py <game dir> --since <time before>.
# Never two compiles of the same game at once; different games may compile together.
set -u
. "$(dirname "$0")/ue_env.sh"
need_engine
[ $# -ge 1 ] || { echo "usage: compile.sh <game dir> [Target]" >&2; exit 2; }
G=$(cd "$1" && pwd); U=$(game_uproject "$G")
T=${2:-$(basename "$U" .uproject)Editor}
L="$G/Saved/Logs"; mkdir -p "$L"
UE_SKIP_UBT_SDK_SETUP=1 "$UE_BUILD" "$T" Linux Development -Project="$U" -waitmutex > "$L/build_$T.log" 2>&1
rc=$?
grep -a -E "error|Error:|warning:|Result:" "$L/build_$T.log" | grep -v " 0 error" | head -60
[ $rc -eq 0 ] && echo "COMPILE ok $T" || echo "COMPILE FAIL $T (exit $rc; log $L/build_$T.log)"
exit $rc
