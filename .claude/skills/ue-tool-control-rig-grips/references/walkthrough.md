# Walkthrough: a character picks an object off a table and holds it

This builds the two-stage grip for one character and one object, for example a ball on a table, step by step. Change the
shape functions for other objects. The complete C++ for this scene is `scripts/GripScene.cpp`.

Contents
1. Define the grip frame on the object
2. Build the rig
3. The hand target over time
4. The fingers: close until they touch
5. Reach, open, close, attach, hold
6. Measure
7. Look
8. Tune

## 1. Define the grip frame on the object

Describe the grip in the object's frame, not the hand's:
- `O`: the object's centre;
- `F`: along the fingers;
- `P`: from the palm to the object;
- `L`: across the hand toward the thumb.

The hand target follows from it. The middle knuckle sits behind the object, clear of the palm:

```cpp
const FVector Mcp = O - P * (Radius + PalmGap) - F * Back;      // PalmGap ~1.6 cm, Back ~0.8 cm
HandTarget = FTransform(FQuat(FMatrix(L, P, F, FVector::ZeroVector)), Mcp - HandRot.RotateVector(McpInHandFrame));
```

Measure `McpInHandFrame` (the middle knuckle in the hand bone's frame) once from the posed mesh. `HandRot` maps `L, P, F`
onto the hand bone's MEASURED axes (`GripScene.cpp`, `MeasureHandFrame`: `FrameQ(L, P, F) * HandLocal.Inverse()`), never
onto axes assumed for one rig: on another rig that turned the palm 90 degrees away from the object. `PalmGap` is the
thickest knuckle's measured thickness + 0.4 cm.

## 2. Build the rig

`GRIP_SKM=<mesh path> GRIP_RIG_DIR=<folder>`, then run `scripts/build_grip_rigs.py` in editor Python. This is setup.md §3.
Use the Two Bone IK rig (`CR_GripA`) as the baseline you measure against.

## 3. The hand target over time

| Time | Hand target |
|---|---|
| Before the reach | where the animation has it |
| Reach | eased along a path to a point ~7 cm back along `P` and ~4 cm above the grip, then in to the grip (smoothstep blends, never a constant-speed lerp) |
| Hold | the grip transform, which now moves with the object |

The rotation slerps from the start rotation to the grip rotation over the reach.

## 4. The fingers: close until they touch

Do not aim fingertips at spots on the object and hope an IK reaches them: unreachable targets leave fingertips inside it,
and in the test bench the per-finger IK landed 1.3-7 cm off even reachable ones. Instead (`GripHand.cpp`):
1. At start-up, measure the hand from the reference pose: its axes, each joint's closing axis, and (from `radii.txt`,
   `measure_radii.py`) each finger segment's real thickness.
2. Each frame, put the object's shape (a sphere or a box of its real size) in the hand bone's frame.
3. For each finger, from its relaxed pose, close the base joint 1 degree at a time with the joints after it following
   (0.8 and 0.6 of each step), until any part of the finger's skin would come within 0.3 cm of the object, the table or the
   palm, or the joint reaches its natural limit; then close the next joint the same way.
4. Send the result to the rig as each finger bone's LOCAL transform (`GripHand::Locals`) on its FK control. The drawn
   fingers are then exactly the pose that was checked.

## 5. Reach, open, close, attach, hold

| Time | Hand | Fingers |
|---|---|---|
| Before the reach | the ANIMATED hand (the hidden source mesh); `rig_weight` eases 0 -> 1 | relaxed (a cascade: more closed toward the little finger) |
| Reach | eased along a path to ~7 cm back and ~4 cm above the grip, then in; lifted by however much the fingers would go into the table | relaxed, opened clear of the table and the object (`GripHand::Free`) |
| ~0.4 s before contact | | opened a little more (about a third of the relaxed curl) |
| Contact (~0.3 s) | the grip | open -> closed until touching |
| Attach | the object attached to the hand bone WHERE IT IS (`KeepWorldTransform`, no snap) | still closing on it |
| Hold (from ~0.6 s after the lift) | the grip frame moves with the scene | the closed pose fixed: no re-solve, no flicker |

The arm throughout (`LimitHand`): the collarbone (`ChooseClavicle`), then the pole (`ArmPole`, scored by the torso as a hard
limit, the forearm's and wrist's comfort and the effort of raising the upper arm), then whatever is still past a person's
forearm and wrist ranges taken out of the hand goal (`ArmLimits::Clamp`) about the grip point. The head looks at the object
(`BodyPose`).

## 6. Measure

Every frame, on the DRAWN skeleton, with the measured thicknesses, log:
- each finger's skin inside the object (sampled along every segment), with the worst finger named;
- how many fingers touch it (skin within 1 mm: a visible gap is not a hold), and whether the thumb does;
- the drawn arm's joints against a person's ranges (`ArmLimits::Measure`: forearm rotation, wrist flexion and deviation,
  elbow, shoulder; `GRIP_JOINTS` per frame, `joint_over_max_deg` in the result): must be 0;
- fingers into the palm and into the table;
- the arm's clearance from the torso (and before the reach, too);
- each pad's gap to the surface;
- named fingers' distance from the object's feature;
- the lowest finger point against the table during the pickup;
- the object's jump in the frame it attaches.

Print one result line at the end: worst depth, frames over 2 mm, mean pad gap, table clearance, attach jump. Run the
baseline rig through the same scene and the same measurements, so the numbers have something to beat.

## 7. Look

Take stills from the front, side and top at the moment of contact, mid-lift and in the hold, plus one from the real game
camera. Then film it frame-exact (`ue-tool-frame-exact-filming` if installed, otherwise a normal take) and step
through the close and the lift.

## 8. Tune

| Seen | Change |
|---|---|
| A finger inside the object | Check its measured thickness and that the pose reaches the rig as FK, not IK targets |
| A knuckle touches before any finger moves | The knuckle gap (thickest knuckle + 0.4 cm) |
| The upper arm in the chest | The pole: is it collision-aware, in the body's frame, away from the shoulder-wrist line? |
| The hand in the body before the reach | The idle goal must come from the source mesh; ease `rig_weight` in |
| Fingertips touch the table during the reach | A longer pre-shape window, or a larger pre-shape offset |
| The object jumps at the attach | Attach exactly at contact, with `KeepWorldTransform` |
