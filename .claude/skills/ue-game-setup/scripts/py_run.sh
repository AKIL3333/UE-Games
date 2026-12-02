#!/bin/bash
# py_run.sh <game dir> <script.py> [args...]: runs an editor Python script headless, without a GPU (imports, maps,
# materials, rigs built by script). Environment variables pass straight through to the script.
# Prints the script's LogPython lines; full log in <game>/Saved/Logs/py_<script>.log.
set -u
. "$(dirname "$0")/ue_env.sh"
need_engine
[ $# -ge 2 ] || { echo "usage: py_run.sh <game dir> <script.py> [args...]" >&2; exit 2; }
G=$(cd "$1" && pwd); S=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); shift 2
U=$(game_uproject "$G")
N=$(basename "$S" .py); L="$G/Saved/Logs/py_$N.log"; mkdir -p "$G/Saved/Logs"
UE_SKIP_UBT_SDK_SETUP=1 "$UE_CMD" "$U" -run=pythonscript -script="$S $*" -unattended -nosplash -nullrhi -stdout \
  "$UE_QUIET_INI" "-abslog=$L" </dev/null >/dev/null 2>&1
rc=$?
grep -a "LogPython" "$L" | grep -v LogInit | sed -e "s/^\[[^]]*\]\[[ 0-9]*\]//" | grep -v "LogPython: Display: $" | tail -${TAIL:-60}
echo "PY_RUN exit=$rc log=$L"
exit $rc
