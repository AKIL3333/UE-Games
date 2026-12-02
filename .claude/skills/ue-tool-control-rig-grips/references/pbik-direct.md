# Epic's PBIK solver called directly from a code anim instance

When a game animates in C++ (a custom `FAnimInstanceProxy` that blends clips and runs its own IK), the cheapest Full Body
IK is the solver itself.

**For an arm that reaches in front of the body, prefer Two Bone IK with a pole** (section 6): PBIK has no pole, so nothing
decides where the elbow goes. In the test bench it tucked the upper arm ~3 cm into the chest. Keep PBIK for reaches that
need the spine and clavicle to share the work, and seed it as in section 6 so its elbow starts on the right side. You need no Control Rig asset, no rig to rebuild after re-imports, and no second mesh. Reference
code: `scripts/pbik_arm_direct.cpp`.

Contents
1. Setup
2. Building the solver once
3. Joint limits that make an arm look right
4. Solving every frame
5. Traps
6. The elbow: Two Bone IK with a collision-aware pole, or a seeded PBIK

## 1. Setup

- `Build.cs`: `"PBIK"` (the `FullBodyIK` plugin enabled in the `.uproject`).
- `#include "Core/PBIKSolver.h"` (it declares `FPBIKSolver`; `PBIKBody.h` holds only the bone and body types).
- Members: one `FPBIKSolver`, the solver's bone indices, the pose's compact indices, and the bone count they were built
  for (rebuild when the bone container changes).

## 2. Building the solver once

```cpp
ArmSolver = FPBIKSolver();
for (int32 k = 0; k < 4; ++k)      // clavicle (root), upper arm, forearm, hand
{
    const FTransform X = CS.GetComponentSpaceTransform(FCompactPoseBoneIndex(ArmIdx[k]));
    SolverIdx[k] = ArmSolver.AddBone(BoneName[k], k == 0 ? -1 : SolverIdx[k - 1], X.GetLocation(), X.GetRotation(), k == 0);
}
ArmSolver.AddEffector(BoneName[3]);
ArmSolver.Initialize();
```

Root the solve at the clavicle so the shoulder stays put. Root it at the pelvis instead to let the spine lean into the
reach.

## 3. Joint limits that make an arm look right

Set them through `ArmSolver.GetBoneSettings(SolverIdx[k])`:

| Bone | Setting | Why |
|---|---|---|
| Upper arm | `RotationStiffness` ~0.15 | free, but not floppy |
| Forearm | a hinge on its bend axis, **one way only**, from straight to ~145°; the other bend axis locked; the twist axis ±90°; `PreferredAngles` ~35° in the bend sense | never bends backward; the hand's roll comes from the forearm, not a broken wrist |
| Hand | bend ±70°, tilt ±25°, twist locked | wrists do not twist |

**Read the elbow's bend sense from the first pose,** comparing the forearm's local rotation now with its reference pose.
Then the one-way hinge opens the right way on any rig.

## 4. Solving every frame

```cpp
for (int32 k = 0; k < 4; ++k) ArmSolver.SetBoneTransform(SolverIdx[k], CS.GetComponentSpaceTransform(FCompactPoseBoneIndex(ArmIdx[k])));
PBIK::FEffectorSettings E; E.PositionAlpha = W; E.RotationAlpha = W; E.StrengthAlpha = 1.f; E.PullChainAlpha = 1.f; E.PinRotation = 1.f;
ArmSolver.SetEffectorGoal(0, GoalPosComponentSpace, GoalRotComponentSpace, E);
FPBIKSolverSettings St; St.Iterations = 30; St.RootBehavior = EPBIKRootBehavior::PinToInput; St.bAllowStretch = false; St.MaxAngle = 30.f;
ArmSolver.Solve(St);
// read each bone back with GetBoneGlobalTransform, write it with LocalBlendCSBoneTransforms, convert to local poses
```

- `W` is the reach weight (0 at rest, eased up to 1). Ease it with a spring, never switch it.
- Goals are in component space: convert the world goal with the component transform.

## 5. Traps

- **No elbow effector.** A second effector on the elbow, even at zero pull, pins it where it hangs, and the hand falls
  short of its goal.
- If you give no goal rotation, set `RotationAlpha` 0. Otherwise the wrist is pinned to an identity rotation in
  component space.
- The first solved frame can be far off. Log the solved hand against the goal, and judge it after it settles.
- Exclude the finger, leg and toe bones when the root is the pelvis, so the solve does not move them.
- **Re-seeding the solve from the reference (A- or T-) pose every frame** lets the elbow start on whatever side that pose
  has and jump when the goal moves. Seed it from last frame's solved arm, or from the Two Bone solution of section 6.
- **The goal must never come from this solve's own output** (reading the drawn hand as "where the animation has it"): that
  loop kept a hand stuck in the belly. Read idle goals from the animation pose, before the IK.

## 6. The elbow: Two Bone IK with a collision-aware pole, or a seeded PBIK

In a code anim instance, `AnimationCore::SolveTwoBoneIK` (`#include "TwoBoneIK.h"`, module `AnimationCore`; check the
signature in your engine's header) takes the upper arm, forearm and hand transforms, the elbow's joint target (the pole) and
the hand goal. Choose the pole as `ArmPole` in `scripts/GripScene.cpp` does:
1. The elbow can only lie on a circle round the shoulder-to-wrist line (radius and centre from the two bone lengths), and
   swinging it round that line never moves the hand.
2. Start from the natural direction in the body's frame (down, out to the side, a little back; forward from the feet,
   the side from the shoulders), made square to the shoulder-wrist line.
3. Swing it by the smallest angle (5 degree steps, either way) that keeps the upper arm (from 40 % down) and the forearm,
   with their measured thickness, at least 1 cm outside the torso (an elliptic cylinder with the measured half depth and half
   width, `measure_radii.py`).
4. Ease the angle with a critically damped spring (~1.5 Hz), so the elbow never jumps. Put the pole one upper arm beyond the
   elbow, never near the shoulder-wrist line (on the line the elbow's plane is undefined and it flips).
5. Keep the hand goal inside a person's arm (`scripts/ArmLimits.h`, SKILL.md step 7): forearm rotation (pronation 80,
   supination 85, measured from the elbow's plane), wrist bend after it (70/60/20/30), elbow 0-145. Score the pole's
   candidates with `ArmLimits::Comfort` so the elbow takes a turn before the wrist; clamp only what is left. Two Bone IK has
   no limits of its own, and a bend-only wrist limit lets the forearm wring round with the palm outward.

To keep PBIK instead, set its input arm to that Two Bone solution before `Solve`, so it starts with the elbow on the chosen
side; its own limits then refine the wrist and forearm twist.
