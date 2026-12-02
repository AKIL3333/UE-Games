# Headless Animation Insights and Chaos VD readers (UE 5.8)

Written for one game (prefix `CR`); rename the prefix and module when you copy them. Tested on a 54 s run: 6,486 traced poses and 146 Chaos VD solver frames read to CSV, three runs compared.

| File | Does |
|---|---|
| `CRTechAnim.h/.cpp` | `UCRTraceRead::ReadAnim(trace, csv)`: analyses an Animation Insights trace with the editor's TraceServices and the GameplayInsights animation provider; writes per-frame bone positions (P rows) and tick records: clip, blend weight, time (T rows). `ReadCvd(file, csv)`: loads a Chaos VD recording and writes per solver frame each particle's position, velocity, object state and contacts. Also a graph-free anim instance (crossfade over `BlendSecs`, upper-body twist instead of turning the whole component) that traces its blend weights. |
| `read_trace.py` | The pythonscript commandlet entry: `-run=pythonscript -script=read_trace.py` with `CR_TRACE`, `CR_OUT`, `CR_MODE=anim|cvd` set. |
| `anim_metrics.py` | From the anim CSV: foot slide (planted-foot travel, cm), pose pops at each clip switch, blend weights. Found 189.8 cm of slide and a 66.5 cm pop; after the fix 3.9 cm and 7.2 cm. |
| `crate_metrics.py` | From a per-frame body log (`CR_CRATE` lines): drop, impact speed, bounce, penetration, sleep time, jitter after sleep, run-to-run spread. |

Module deps (editor only): `TraceServices, TraceAnalysis, GameplayInsights, RewindDebuggerInterface` for animation;
`ChaosVD, ChaosVDData, ChaosVDRuntime, TraceBasedDebuggersAnalysis, TraceBasedDebuggers` for Chaos VD. The
GameplayInsights plugin must be enabled. Traps: [../../references/setup.md](../../references/setup.md).
