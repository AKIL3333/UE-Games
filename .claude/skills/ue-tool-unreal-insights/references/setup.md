# Setup: Unreal Insights, Animation Insights, Chaos Visual Debugger

## Unreal Insights

- **Binary:** it ships with the engine as `Engine/Binaries/<Platform>/UnrealInsights` (`.exe` on Windows). On a source
  build, build it once: `Build.sh UnrealInsights Linux Development` (Windows: `Build.bat UnrealInsights Win64
  Development`).
- **Headless Linux:** the CLI needs a display even with `-NoUI`. Install Xvfb (`xvfb-run`), then
  `UE=<engine root> bash scripts/insights_export.sh <trace> <out dir>`.
- **Python for the chart:** `pip install matplotlib` in the tools venv.
- **Game side:**
  - Nothing is required to record: `-trace=... -tracefile=...` on the command line works for any build with tracing
    enabled (Development builds have it).
  - For named costs, add `TRACE_CPUPROFILER_EVENT_SCOPE(MySystem_Tick);` at the top of your heavy functions.
  - Add `TRACE_BOOKMARK(TEXT("Play"));` at phase changes.

**Verify:** record 10 s of the game with `-trace=cpu,gpu,frame -tracefile=/tmp/t.utrace`, run the export, and check that
both CSVs have `Name,Count,Incl,Excl,...` rows.

## Animation Insights

- Record with `-trace=cpu,gpu,frame,animation,bookmark,object` (`object` gives the asset and instance names). Delete the
  `-tracefile` first: if the file exists the run traces nothing and only logs a warning.
- By hand: the editor's Rewind Debugger (Tools > Debug > Rewind Debugger) or the Animation Insights tab in Unreal Insights.
- **Headless (works, UE 5.8):** the Unreal Insights CLI has no animation export (only `TimingInsights.Export*`), but the
  editor can analyse the trace itself. Use a `UBlueprintFunctionLibrary` in the game module, called from a pythonscript
  commandlet run (`-run=pythonscript -nullrhi`). See `scripts/headless_read/` (`UCRTraceRead::ReadAnim`, about 40 lines):
  `ITraceServicesModule::GetAnalysisService()->Analyze(path)` (blocking), an `FAnalysisSessionReadScope`, then
  `ReadProvider<IAnimationProvider>("AnimationProvider")` and `<IGameplayProvider>("GameplayProvider")`, **each under its
  own `TraceServices::FProviderReadScopeLock`** (`Common/ProviderLock.h`; without it you get an assert). Read
  `EnumerateSkeletalMeshPoseTimelines` + `GetSkeletalMeshComponentSpacePose` (component-space bones and ComponentToWorld
  per frame), and `ReadTickRecordTimeline(animInstanceId)` (clip, blend weight, playback time per frame; find instance ids
  with `EnumerateObjects`; the instance's outer is the component). `RecordingTime` is world seconds.
  - Needs the **GameplayInsights** plugin enabled in the .uproject (off by default) and editor-only module deps
    `TraceServices, TraceAnalysis, GameplayInsights, RewindDebuggerInterface`.
  - The first traced pose has an identity transform (before placement): skip it.
  - Cost: about 20 s to read a 54 s, 120 MB trace; the CSV of 2 skinned meshes x 3,240 frames is 10 MB.
- `scripts/headless_read/anim_metrics.py` turns the CSV into foot-slide (planted-foot travel, cm) and pose-pop (largest
  per-frame bone move at each clip switch vs the run's 99th percentile) numbers, plus the blend weights per switch.
- A graph-free C++ `UAnimInstance` (crossfade + procedural bone edits in `FAnimInstanceProxy::Evaluate`) traces its
  blend weights too if each clip is a tick record (`CreateUninitializedTickRecord` + `MakeSequenceTickRecord`); set
  `TickRecord.DeltaTimeRecord` yourself or the sequence tick asserts.

## Chaos Visual Debugger

- The `ChaosVD` plugin is on by default in UE 5.4+.
- **Record headless** with console commands, from code or the command line:
  `p.Chaos.StartVDRecording` once the scene is up, and `p.Chaos.StopVDRecording` before quitting. From C++:
  `GEngine->Exec(GetWorld(), TEXT("p.Chaos.StartVDRecording"));`. Put it behind a switch like `-cvd`.
- The output goes to `Saved/Profiling/ChaosVD-<Project>-Game-<stamp>.utrace` (UE 5.8). A busy scene gives hundreds of MB
  in a few seconds; one falling crate over 2.5 s gave 0.7 MB. Record only the moment (start at the event, stop 2-3 s on).
- **View** in the editor: Tools > Debug > Chaos Visual Debugger. Open the file, scrub to the frame and select the body.
- **Headless (works, UE 5.8):** `scripts/headless_read/` `UCRTraceRead::ReadCvd`, from a pythonscript commandlet:
  `FChaosVDModule::Get().GetTraceSessionsManager()->LoadTraceFile(path)`, `GetSession(name)`, wait for
  `IsAnalysisComplete()` (it runs on its own thread), `ReadProvider<FChaosVDTraceProvider>(ProviderName)->GetRecordingForSession()`,
  then under `GetRecordingDataLock()` walk `GetAvailableSolvers_AssumesLocked()` -> solver frames -> `SolverSteps` (stages
  "Evolution Start/End") -> `RecordedParticlesData`: `ParticlePositionRotation.MX/MR`, `ParticleVelocities.MV/MW`,
  `ParticleDynamicsMisc.MObjectState` (4 dynamic, 1 sleeping, 2 kinematic), `GetDebugName()` (owner | component), and
  `RecordedMidPhasesByParticleID` (contact pairs). Module deps (editor only): `ChaosVD, ChaosVDData, ChaosVDRuntime,
  TraceBasedDebuggersAnalysis, TraceBasedDebuggers, TraceServices`.
  - Particles are recorded only when dirty: a body that falls asleep writes one last row with state 1 and then nothing.
  - The commandlet asserts at shutdown (`LazySingleton.h`) after the read; the CSV is already written. On Linux the crash
    hands the process to apport for minutes: anything waiting on that process (a run lock) waits too.
- No physics-thread timers show in `insights_export.sh`'s two CSVs; a small physics moment is below the noise there.
- Never leave it recording in normal runs.
