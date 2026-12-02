#!/bin/bash
# run_metahuman_variants.sh <project.uproject> : runs metahuman_variants.py in the full editor, offscreen, then quits.
# UE_ROOT is the engine folder (default /opt/UnrealEngine). The project must enable the MetaHumanCharacter plugin.
# The first run compiles shaders before anything happens. Results: <project>/Saved/MHShots/*.png, log Saved/mh_variants.txt.
# If the editor hangs after "Exiting", kill only its own PID (check the command line first).
# Existing /Game/MH assets of the same names stop the run; MH_OVERWRITE=1 replaces them (only for this script's own outputs).
P=$(readlink -f "$1"); D=$(dirname "$P"); HERE=$(dirname "$(readlink -f "$0")")
UE_ROOT=${UE_ROOT:-/opt/UnrealEngine}
mkdir -p "$D/Saved/Logs"; rm -f "$D/Saved/mh_variants.txt"
UE_SKIP_UBT_SDK_SETUP=1 timeout --kill-after=30 10800 "$UE_ROOT/Engine/Binaries/Linux/UnrealEditor" "$P" \
  -RenderOffscreen -unattended -nosplash -nosound -ResX=1280 -ResY=720 \
  -ExecutePythonScript="$HERE/metahuman_variants.py" "-abslog=$D/Saved/Logs/mh_variants.log" </dev/null >/dev/null 2>&1
echo "MH_RUN_EXIT $?" >> "$D/Saved/mh_variants.txt"
tail -3 "$D/Saved/mh_variants.txt"
