#!/usr/bin/env python3
"""insights_chart.py [dir] [frames]: the Unreal Insights exports (insights_export.sh: stats_gamethread.csv, stats_renderthread.csv in
dir) as a picture: the costliest render-thread timers in ms per frame, with the game's own animation update for scale.
frames = rendered frames in the run (the Scene timer's Count). Edit the titles and the skip list for your game."""
import csv, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
FR = int(sys.argv[2]) if len(sys.argv) > 2 else 2403        # rendered frames in the run (Scene timer count)


def load(f):
    return {r["Name"]: r for r in csv.DictReader(open(os.path.join(D, f)))}


rt, gt = load("stats_renderthread.csv"), load("stats_gamethread.csv")
skip = ("WaitForTasks", "FTaskBase::WaitImpl_StateChangeEvent_WaitFor", "GameThreadWaitForTask", "FPlatformProcess_GetDllHandle",
        "FUnixFileMapper::MapFileRecursively", "RHIInit", "FPyWrapperTypeRegistry::GenerateWrappedTypes", "FStaticMeshCompilingManager::FinishCompilation")
rows = sorted((r for n, r in rt.items() if n not in skip), key=lambda r: -float(r["Excl"]))[:10]
names = [r["Name"].split("(")[0][:34] for r in rows][::-1]
ms = [float(r["Excl"]) / FR * 1000 for r in rows][::-1]
anim = sum(float(gt[n]["Incl"]) for n in ("USkeletalMeshComponent_TickAnimation", "USkeletalMeshComponent_CompleteParallelAnimationEvaluation") if n in gt) / FR * 1000
names.insert(0, "Animation update (game thread)"); ms.insert(0, anim)
PRE = sys.argv[3] if len(sys.argv) > 3 else None    # the game's own TRACE_CPUPROFILER_EVENT_SCOPE prefix (e.g. CR_): drawn above, in blue
if PRE:
    own = sorted((r for n, r in gt.items() if n.startswith(PRE)), key=lambda r: float(r["Incl"]))
    for r in own: names.insert(0, r["Name"] + " (own, incl)"); ms.insert(0, float(r["Incl"]) / FR * 1000)
fig, ax = plt.subplots(figsize=(12, 6.2), dpi=120)
cols = ["#2f6fd6" if i <= (len(own) if PRE else 0) else "#9aa0a8" for i in range(len(ms))]
ax.barh(names, ms, color=cols)
for i, v in enumerate(ms):
    ax.text(v + 0.01, i, "%.2f ms" % v, va="center", fontsize=10, color="#222")
ax.set_xlabel("milliseconds per frame (exclusive time, averaged over %d frames)" % FR)
ax.set_title("Unreal Insights: costliest render-thread steps vs. animation", fontsize=12, loc="left")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
out = os.path.join(D, "insights_frame_costs.png")
fig.savefig(out)
print("CHART", out, "anim ms/frame %.3f" % anim)
