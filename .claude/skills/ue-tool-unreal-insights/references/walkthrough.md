# Walkthrough: one frame-cost trace, read properly

1. **Name your costs first.** Add `TRACE_CPUPROFILER_EVENT_SCOPE` to the game's simulation tick, AI, animation update,
   HUD paint and any custom render work. Add `TRACE_BOOKMARK` at title, play and ending.
2. **Record a representative run**, preferably a deterministic self-play of real gameplay, 30-60 s long:
   `<game> -trace=cpu,gpu,frame,animation,bookmark -tracefile=/abs/run.utrace`. Note what else is using the machine.
3. **Export:** `UE=<engine> bash scripts/insights_export.sh /abs/run.utrace /abs/out`. It prints `INSIGHTS ok GameThread
   N timers` and `INSIGHTS ok RenderThread N timers`.
4. **Find the frame count:** it is the `Count` of the `Scene` (or `FrameTime`) timer in the render-thread CSV.
5. **Convert to ms per frame:** `Excl / frames * 1000`. Sort by it.
6. **Read it:**
   - Drop the wait timers (`WaitForTasks`, `GameThreadWaitForTask`, `FTaskBase::WaitImpl_*`). The thread that is
     **not** waiting is the bound one.
   - Drop one-off start-up costs (RHI init, DLL loads, Python wrapper generation, mesh compilation).
   - Render-bound: the top timers are scene rendering, lighting, culling or upscaling. Cut lights, shadows, draw
     distance or effects.
   - Game-bound: your own scopes, ticks or physics are at the top. Optimise those.
   - Compare your systems' costs against the frame budget. They usually turn out much smaller than people expect.
7. **Chart it:** `python scripts/insights_chart.py /abs/out <frames>`. Edit the titles and the skip list in the script.
8. **Keep it:** save the CSVs, the chart and a one-line conclusion ("render-bound; top cost X ms in Y; our animation
   0.0Z ms") with the build.

## When the bug is a pose or a physics body

- **A pose pops:** first log the suspect bone's local rotation and the blend weights per frame. If that does not explain
  it, record with the `animation` channel and step through it in the Rewind Debugger.
- **A body tunnels or flies off:** record a few seconds with the Chaos Visual Debugger around the moment. In the viewer,
  read the body's velocity, its collision shapes and its contacts in the frames before the fault.
