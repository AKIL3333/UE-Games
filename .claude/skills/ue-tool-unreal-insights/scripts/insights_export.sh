#!/bin/bash
# insights_export.sh <trace.utrace> [out dir]: exports an Unreal Insights trace's timer statistics to CSV, headless.
#   game thread -> <out>/stats_gamethread.csv, render thread -> <out>/stats_renderthread.csv  (Name, Count, Incl, Excl, ... seconds)
# Record the trace with LIGHT channels only:  <game> -trace=cpu,gpu,frame,animation,bookmark -tracefile=/abs/path/run.utrace
# (statnamedevents / memory slow a game so much the trace measures a different game). UnrealInsights needs a display even with -NoUI: xvfb-run gives it one.
# Env: UE = the engine root (default /opt/UnrealEngine).  Then chart with insights_chart.py.
set -eu
TR=$(readlink -f "$1"); OUT=$(readlink -f "${2:-$(dirname "$TR")}"); mkdir -p "$OUT"
UE=${UE:-/opt/UnrealEngine}
INS="$UE/Engine/Binaries/Linux/UnrealInsights"
[ -x "$INS" ] || { echo "INSIGHTS_FAIL no UnrealInsights at $INS (build the UnrealInsights program target once)"; exit 1; }
for th in GameThread RenderThread; do
  f="$OUT/stats_$(echo $th | tr 'A-Z' 'a-z').csv"
  timeout -k 30 900 xvfb-run -a "$INS" -OpenTraceFile="$TR" -NoUI -AutoQuit \
    -ExecOnAnalysisCompleteCmd="TimingInsights.ExportTimerStatistics $f -threads=$th" > "$OUT/insights_$th.log" 2>&1 || true
  if [ -s "$f" ]; then echo "INSIGHTS ok $th $(($(wc -l < "$f") - 1)) timers -> $f"; else echo "INSIGHTS_FAIL $th (see $OUT/insights_$th.log)"; fi
done
