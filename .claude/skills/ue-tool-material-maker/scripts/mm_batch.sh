#!/bin/bash
# mm_batch.sh <jobs.json> [chunk size] : export Material Maker graphs to Unreal 5 maps from inside the app (the
# command-line export crashes on some machines). jobs.json = [[".../graph.ptex", ".../out/prefix"], ...] (absolute paths).
# Runs the jobs a few at a time, one app launch per chunk with a time limit, so one stuck graph cannot block the rest;
# finished jobs (prefix_albedo.png exists) are skipped, so re-running resumes. Logs: <jobs dir>/mm_batch_logs/.
# It deletes each job graph's rescue file (<graph>.ptex.mmcr), which the app leaves when killed: never batch a graph
# that has unsaved work open in the app.
# Needs: MM_APP_DIR = a COPY of the Material Maker folder whose override.cfg autoloads mm_inapp_export.gd;
#        DISPLAY = a real X display on a GPU (Xvfb crashes it; see start_xorg.sh);
#        optional MM_VK_LIB = a folder holding libvulkan.so.1 if the system has none (Unreal ships one);
#        MM_TIMEOUT = seconds per chunk (default 240).
J=$(readlink -f "$1"); N=${2:-4}
[ -f "$J" ] || { echo "no jobs file $1"; exit 2; }
: "${MM_APP_DIR:?set MM_APP_DIR to the Material Maker copy with the autoload}"
: "${DISPLAY:?set DISPLAY to a real X display, e.g. :7}"
W=$(dirname "$J")/mm_batch_logs; mkdir -p "$W"; rm -f "$W"/c*.json   # chunk files and one log per app launch
python3 - "$J" "$N" "$W" <<"PY"
import json, os, sys
jobs = [j for j in json.load(open(sys.argv[1])) if not os.path.exists(j[1] + "_albedo.png")]
n = int(sys.argv[2])
for j in jobs:
    os.makedirs(os.path.dirname(j[1]), exist_ok=True)
    if os.path.exists(j[0] + ".mmcr"):     # rescue file the app wrote when a batch killed it: its restore prompt blocks the load
        os.remove(j[0] + ".mmcr")
for i in range(0, len(jobs), n):
    json.dump(jobs[i:i + n], open(os.path.join(sys.argv[3], "c%03d.json" % (i // n)), "w"))
print("CHUNKS", (len(jobs) + n - 1) // n, "jobs", len(jobs))
PY
for c in "$W"/c*.json; do
  [ -f "$c" ] || continue
  ( cd "$MM_APP_DIR" && LD_LIBRARY_PATH=${MM_VK_LIB:+$MM_VK_LIB:}$LD_LIBRARY_PATH MM_JOBS=$c \
      timeout ${MM_TIMEOUT:-240} ./material_maker.x86_64 > "$c.log" 2>&1 )
  grep -h "MMEXPORT exported\|load failed" "$c.log"
done
python3 - "$J" <<"PY"
import json, os, sys
jobs = json.load(open(sys.argv[1])); done = sum(os.path.exists(j[1] + "_albedo.png") for j in jobs)
print("MM_BATCH_DONE %d/%d exported" % (done, len(jobs)))
PY
echo "logs: $W"
