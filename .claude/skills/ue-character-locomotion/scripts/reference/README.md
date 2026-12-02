# Reference code: locomotion (UE 5.8)

Working code from test builds that measured these rules, kept so the next game can read and adapt it. It is not a
library: it includes its game's own headers (plan constants, logging, small helpers) and will not compile on its own.
Each file keeps its build's prefix (FD, UG, WY, WP) so its `#include` lines still match; rename to your game's prefix
when you adapt it. Comments name the faults each part fixed and the switches the build used to prove them.

## Humans (`humans/`)

| File | What it shows | Rule |
|---|---|---|
| `FDRootMotion.h/.cpp` | `FRootMotionSource_FDClip`: a clip's root track drives the capsule over each movement tick (Override), with `MaintainLastRootMotionVelocity` on finish; `FRootMotionSource_FDGlide`: eases onto a planned point and facing | humans.md §2 |
| `UGCharMove.h`, `UGMove.cpp` | A movement component with Climb (in pulls, loose holds) and Push (force-driven block) custom modes; mantles as `FRootMotionSource_MoveToForce`; impacts recorded in `HandleImpact`; a full-body IK reach after the clips (legs by two-bone reaches first, knees out; then hands with feet held) | humans.md §3 |
| `WYCharMove.h` | Push, Roll and Action modes; speed caps per mode; the plank as a movement base | humans.md §3 |
| `WYAnim.h/.cpp` | A code-only anim instance: gaits by speed on the clips' measured speeds, phase-synced on heel strike; foot lock with arc steps; ground fit with the pelvis spring; heel to toe; hands by full-body IK; head look; springs on facing, speed and weights | humans.md §4, §5 |

## Animals (`animals/`)

| File | What it shows | Rule |
|---|---|---|
| `WPCharMove.h/.cpp` | A movement component for quadrupeds: the `CalcVelocity` steering limit; Push, Tug, Hold, Beam and Paddle modes | animals.md §2, §6 |
| `WPAnimal.h/.cpp` | The gait engine: skeleton measured for reach windows (`MeasureSkeleton`), strides on the stride clock (`StepGait`), the drawn yaw carried by the body's turn (`StepPose`), crouch callbacks re-seating the mesh, per-frame checks and the result line (`CheckDrawn`, `ResultLine`) | animals.md §2-§5, §8 |
| `WPGaitImpl.h` | The gait engine's private state | |
| `WPQuadAnim.h/.cpp` | A code-only quadruped anim instance: body turned about its middle, pose layers, each leg solved onto its paw's world target | animals.md §4 |
| `WPPhys.cpp` | Physics Control on animals: limbs before the spine, legs and pelvis kinematic at blend 0, no contacts between driven bodies, hit-only blending, ragdoll for a fall | animals.md §7 |

Scripted rigid bodies without engine physics (a deterministic integrator): `ue-game-tools`
`scripts/reference/physics/`.
