# Human characters: movement component, root motion, custom modes and the drawn feet

Contents
1. What the movement component gives, and what it does not
2. Root motion sources for actions
3. Custom movement modes
4. The drawn-feet layer in detail
5. Shake and jitter: causes found, worst first
6. Pure scripting instead of the movement component

## 1. What the movement component gives, and what it does not

Each of these made a human character measurably more accurate in test builds:

| Need | What did it |
|---|---|
| Feet that don't skate | Max speed per pace = the clip's own measured ground speed (slide 100 → 26 cm/s on one walker; 60 → 18 on another with the full layer) |
| Actions that hand speed back to the run | A root motion source, `MaintainLastRootMotionVelocity` on finish |
| Arriving exactly on a spot | `FRootMotionSource_MoveToForce`, or a glide source onto the planned point and facing (0 cm off, against 24-25 cm when stopping by braking) |
| Rhythmic climbing and pushing | Custom modes |
| Riding planks and slabs | Movement bases (the component carries the body on a moving base) |
| Shoving loose props | The component's physics interaction, with a low push point (`PushForcePointZOffsetFactor` ≈ −0.5): at the default, the capsule met a standing drum at its rim and tipped it over |
| Not walking up walls | `MaxStepHeight` (~30 cm) and `SetWalkableFloorAngle` (~40°) |

What it does not give: play rate scaled with speed, foot locking, ground fitting, heel-to-toe. Without them the half-stick
walk got worse when speed caps were matched (16 → 48 cm/s slide), because nothing scaled the clip.

## 2. Root motion sources for actions

- Every authored action that moves the body (pass, shot, tackle, slide, fall, dive, catch, throw-in, cheer) moves the
  capsule through a root motion source that samples the clip's root track over each movement tick (Override mode).
  The component skips `CalcVelocity` while it runs.
- On finish, `MaintainLastRootMotionVelocity` hands the last root velocity back to walking; friction and braking slow it
  as they do any velocity. Zeroing the velocity instead gives a dead stop.
- The last metres of a run-up onto a planned point and facing: a glide source (position and yaw eased onto the plan).
- A step-up clip that also lifts the body: take the capsule's rise out of the clip, or the body rises twice.
- Reference: `scripts/reference/humans/FDRootMotion.h/.cpp` (a clip source and a glide source).

## 3. Custom movement modes

- `PhysCustom`: call `Super::PhysCustom` first, then switch on `CustomMovementMode`.
- Inside a mode: `CalcVelocity`, `SafeMoveUpdatedComponent`, `SlideAlongSurface`, then keep the floor after each move
  (`FindFloor`, `AdjustFloorHeight`). Enter and leave with `SetMovementMode`.
- Speed caps per mode in `GetMaxSpeed` (for example push 92 cm/s, roll 82, action 40, carrying 116, on a plank 106, up a
  ramp 92), each matched to the clip that plays in it.
- **Push by force, not by position:** each step apply the force that brings the pushed body to the walker's pace in
  ~0.25 s plus friction (μmg), capped at what legs give (a crate ~1400 N, a drum ~320 N). Keep square behind the body's
  middle; let the push line turn ≤14°/s toward the stick. A crate ended 0.6 cm off its mark.
- **Climb in pulls:** scale the climb velocity by a rhythm on the distance climbed (creep ~0.5× while reaching, drive ~1.7×
  as the leg straightens). A loose hold drops the climber ~13 cm and holds 0.3 s.
- **Base-velocity impart off** when standing on things that whip (a plank chain): otherwise leaving one throws the body
  metres.
- Clutter shoved by the component's physics interaction is refused as a step-up and recorded through `HandleImpact`.
- Reference: `scripts/reference/humans/UGCharMove.h` and `UGMove.cpp` (climb and push modes, mantles as `MoveToForce`, a
  full-body IK reach), `WYCharMove.h` (push, roll and action modes).

## 4. The drawn-feet layer in detail

Reference: `scripts/reference/humans/WYAnim.h/.cpp` (a code-only anim instance: gaits by speed, foot lock, ground
fit, heel-to-toe, hands by full-body IK, head look). Its full-body IK hands suit loose placement (a rail, a crate side, a
ledge). A hand that holds something on camera takes `ue-tool-control-rig-grips` instead: Two Bone IK with a
collision-aware pole inside a person's joint ranges, fingers closed onto their real skin. Full-body IK has no pole and
tucked the elbow into the chest there. Per frame: the clips, then this layer's feet and pelvis, then the grip's body pose
(head, spine, collarbones), the arm IK and the finger FK.

- **Gaits.** Measure each mocap clip's ground speed (root travel ÷ length). Typical stock mocap: slow walk 0.82 m/s, walk
  1.01, brisk walk 1.50, run 2.88, sprint 5.84. Move the game's paces onto those speeds. Blend the two gaits that bracket
  the body's speed, each near rate 1, phase-synced.
- **Foot lock.** Hold a planted foot's world position, carried through the component's move each frame (a moving base
  carries it too). Step on a ~0.16 s arc when the clip's foot is ~22 cm away, or when holding would stretch the leg past
  both 99.5 % of the leg and the clip's own stretch + 3 % (at 99 % alone, feet stepped in place while standing). Knee
  forward. Fade the lock out at a run: well-matched mocap barely slides there, and catch-up steps read as stumbles.
- **Ground fit.** Trace each foot onto the surface under it (ramp, crate top, dock). Pelvis down on a critically damped
  spring for the lower foot, capped ~18 cm and never past what the clip's leg reaches. Foot turned to the surface normal.
  Before hand IK, so the hands' solve keeps the fitted feet. On a narrow board, use the board's top plane: a trace past
  its edge finds the ground below (a 30 cm knee pop).
- **Heel to toe.** Hold the ankle from heel strike; from heel-off hold the ball and roll the ankle round it; release when
  the toe lifts. Holding the ankle until it rose 3.5 cm let the hip outrun it at toe-off.
- **Measured on one hero (planted-foot slip, cm/s), before → after the layer:** walk 60 → 18, carry 57 → 6, idle 7 → 0.6,
  lever 15 → 0.2, lift 22 → 0.1, set down 15 → 0.7, push 23 → 11, roll 38 → 12.

## 5. Shake and jitter: causes found, worst first

Found by logging pelvis, chest, head and knees in the body's own frame every frame and switching suspects off one at a
time (feet layer, Physics Control, lean, foot lock). Physics Control and the lean changed nothing here; these did:

| Cause | Fix |
|---|---|
| A stick-to-speed mapping with a step exactly at the bot's pace: speed flipped 150/270/150/210 cm/s and clips swapped every frame | Continuous mapping |
| Noisy input velocity (a bot's steering zigzags frame to frame): jog/idle and the stride direction flipped every frame | Drive the legs from a smoothed velocity, with a start threshold above the stop threshold (hysteresis) |
| Pelvis drop recomputed each frame (8 cm jumps) | Critically damped spring |
| Facing turned at a fixed 400°/s, starting and stopping within a frame (26° reversals) | Facing spring, capped 420°/s; turn-on-the-spot as an input |
| Gait weights following instant speed (two walks 19 cm/s apart) | Speed through a spring; weights cross-faded ≥0.22 s |
| Gaits phase-aligned on "lowest ankle", anywhere in a flat stance | Align on each clip's left heel strike |
| A foot trace past a plank's edge | Feet on the plank's top plane |
| Lock stepping at 99 % stretch | 99.5 % and the clip's stretch + 3 % |
| Ankle held too long at toe-off | Heel to toe |

Pelvis second difference fell from mean 1.09 / max 16.1 cm to 0.30 / 3.7 cm; zig-zag frames from 253 to 19.
`scripts/motion_checks.py` reports the same measures. Gentler starts can break gameplay beats (a hero reaching a crate
running and knocking it): fix those in the bot or the beat, not by stiffening the motion again.

## 6. Pure scripting instead of the movement component

A kinematic controller on the drawn ground's height grid, with mocap gaits and two-bone IK, also delivered a complete
physics puzzle. Traps it hit:

- Hold every clip in a `UPROPERTY`. In a plain struct, garbage collection freed them after about a minute.
- Possession re-enables the movement component: disable it again in setup and check it every step.
- Check every authored lens position against the solids.

Our own rigid bodies in that mode: `ue-game-tools` `references/physics-notes.md`.
