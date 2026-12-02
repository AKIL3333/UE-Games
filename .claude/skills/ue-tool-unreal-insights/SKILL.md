---
name: ue-tool-unreal-insights
description: >-
  Finding what a UE 5 game's frame really costs with Unreal Insights, traced with light channels and exported to CSV
  headless (UnrealInsights -NoUI -ExecOnAnalysisCompleteCmd under xvfb-run), charted per frame; plus Animation Insights
  (Rewind Debugger) for pose and blend bugs, and the Chaos Visual Debugger for physics bugs. Setup, a walkthrough,
  traps and scripts included. Use it once per game before showing a build, for any frame-rate drop or hitch, when it is
  unclear whether rendering or game code is the cost, and when a pose pops or a physics body tunnels, jitters or flies
  off for no reason the logs explain.
---

# Unreal Insights, Animation Insights, Chaos Visual Debugger

## Index: read only what the task needs

| Task | Read |
|---|---|
| Decide whether a trace is needed | "Use it, skip it" |
| Trace a frame-time drop or hitch | "Quick start", then "Done when"; setup in references/setup.md |
| A trace that will not export or chart | "Traps", references/walkthrough.md |
| A pose pop (Animation Insights) or a physics fault (Chaos VD) | "Quick start" and the matching rows of "Traps" |

## What they fix

Guessing what costs frame time goes wrong. One Insights trace says whether the game is bound by the render thread, the
game thread or the GPU, and which timers cost the most, in ms per frame. Animation Insights shows pose and blend weights
over time, and the Chaos Visual Debugger shows every physics body, contact and velocity frame by frame.

**Target:** the trace's CSVs and a chart saved; nothing over the frame budget (16.7 ms at 60 fps) left unexplained; your
own systems named in the trace.

## Use it, skip it

| Use | Skip |
|---|---|
| Once per game before showing a build | Nothing changed since the last trace |
| Any frame-rate drop or hitch | |
| Animation Insights: a pose pops or blends wrongly and per-bone logs do not explain it | Everything else (a per-frame bone log is faster) |
| Chaos VD: tunnelling, jitter, bodies flying off, stacks that will not settle | Everything else; never leave it recording |

## Quick start

```bash
# 1. trace with LIGHT channels only (heavy ones slow the game so much it measures a different game)
<game> -trace=cpu,gpu,frame,animation,bookmark -tracefile=/abs/path/run.utrace
# 2. export the timers to CSV headless (needs a virtual display); "Trace file already exists": move the leftover
#    (often empty) .utrace aside first
UE=/path/to/UnrealEngine bash scripts/insights_export.sh /abs/path/run.utrace /abs/path/out
# 3. chart: costliest render-thread timers vs the game's animation update, ms per frame
$TOOLS_DIR/venv/py311/bin/python scripts/insights_chart.py /abs/path/out <rendered frames> [OWN_]   # optional: your scope prefix, drawn in blue
```
Setup: [references/setup.md](references/setup.md). Step by step, and reading the numbers:
[references/walkthrough.md](references/walkthrough.md).

## Done when

- `stats_gamethread.csv`, `stats_renderthread.csv` and the chart are saved with the build, along with a note of what
  else was running on the machine.
- The bound thread is named, and the top costs are explained.
- Your own systems (sim, AI, animation, HUD) show by name (`TRACE_CPUPROFILER_EVENT_SCOPE`), and each is under its share
  of the budget.

## Traps

- Heavy channels (`statnamedevents`, `memory`) change the game they measure. Use light channels only.
- The Insights CLI needs a display even with `-NoUI`. Run it under `xvfb-run -a` on a server.
- Use absolute paths in `-ExecOnAnalysisCompleteCmd`.
- Waits (`WaitForTasks`, `GameThreadWaitForTask`, `FTaskBase::WaitImpl_*`) are one thread waiting for another. The
  thread that is not waiting is the bottleneck.
- One-off start-up costs (RHI init, DLL loads, Python wrappers, mesh compilation) skew totals. Trace from a bookmark
  after loading, or skip those timers.
- `-threads=GameThread` exports every thread's timers (4,891, render scopes included) and `-threads=GPU` gives the
  render-thread list again (no GPU timers). Read the render thread from `stats_renderthread.csv` and the game thread by its
  own names (`GameThreadWaitForTask`, `UWorld_Tick`, your scopes); name the bound thread from GT wait ms / Frame ms.
- Unreal programs, Insights included, refuse to run as root: run the export as a normal user.
- An existing `-tracefile` makes the run trace nothing (a log warning only). Delete it first.
- Animation Insights and Chaos VD are readable headless from the editor's own trace analysis (no viewer, no screenshots):
  `scripts/headless_read/` and [references/setup.md](references/setup.md). Animation needs the GameplayInsights plugin on
  and the `object` channel; read each provider under its own `FProviderReadScopeLock`.
- An autoplay run with no film and no frame cap runs uncapped: the trace measures headroom (ms per frame), not a 60 fps run.
- A trace taken while other programs share the GPU overstates the GPU cost.

## Scripts

| Script | What it does |
|---|---|
| `scripts/insights_export.sh` | Trace -> game-thread and render-thread timer CSVs, headless |
| `scripts/headless_read/` | Animation Insights trace and Chaos VD recording -> CSV with no viewer (`UCRTraceRead::ReadAnim` / `ReadCvd`), foot slide and pose pops (`anim_metrics.py`), a body's drop and settle (`crate_metrics.py`); see its README |
| `scripts/insights_chart.py` | Bar chart of the costliest render-thread timers in ms per frame, with the animation update for scale; a 3rd argument (your `TRACE_CPUPROFILER_EVENT_SCOPE` prefix) adds your own scopes in blue |
