# Grip design: finger axes, fixed poses designed offline, visible thumbs, holds that never flicker

Contents
1. Find the finger bend axes
2. Dump the hand and rebuild it offline
3. Design a fixed grip pose by optimisation
4. First-person pinches the camera can read
5. Holds that never flicker
6. Measuring a hand on screen

## 1. Find the finger bend axes

Rigs disagree on the bend axis, and a wrong one twists the finger along its length instead of bending it. Grips then
never close, and the thumb points anywhere.

| Rig family | Fingers bend toward the palm about | Hand: thumb side / palm |
|---|---|---|
| MPFB / MakeHuman `game_engine` | local X, negative (thumb: local Y) | +X / +Y |
| 3ds Max `Bip01` (common on scanned avatars) | local -Z (+Z bends backward) | measure |
| UE-named CC0 mannequin (Quaternius UAL, glTF import) | local -X | +Y / -X |
| Anything else | measure it | measure it |

**Measure, never assume.** `GripHand::Init` does it from the reference pose at start-up and logs it: along the fingers =
wrist to middle knuckle, toward the thumb = little-finger knuckle to index knuckle, palm = along x thumb side (flipped so the
thumb folds to that side), each joint's closing axis = the local axis nearest (bone direction x palm). The offline tools take
the closing axis as `BEND_AXIS` (`-z` by default, for Bip01): set it from that log for any other rig.

## 2. Dump the hand and rebuild it offline

1. In the game, log one line per hand bone once: the bone key, its index, its parent, then its local translation and
   rotation and its component-space translation and rotation. The format `scripts/hand_fk.py` reads is:
   `<key> <idx> <parent> lt x y z lq x y z w ct x y z cq x y z w cs s`
   - keys `hand`, then `f<finger><joint>`, with finger 0 = thumb to 4 = little and joint 0-2;
   - `scripts/handdump_example.txt` is a sample.
2. `HANDDUMP=dump.txt python scripts/hand_fk.py` rebuilds forward kinematics:
   - child rotation = parent rotation × local rotation;
   - position = parent position + parent rotation × local translation.

   Check that the rebuilt positions match the dumped component space. Then the offline hand is the game's hand.
3. Fingertip = the last joint + (last joint - previous joint) × 0.85, if the rig has no tip bones.

## 3. Design a fixed grip pose by optimisation

For a hand closing on an object in the game, use `GripHand::Close` (closes each finger until its measured skin touches the
object, the table or the palm) and apply the result as FK; this section is for poses designed offline once, such as the
first-person lateral pinch.

When a hand always holds things the same way (a first-person pinch, a gun grip, a cup), a pose solved once offline is
better than a runtime finger solve. A runtime solve that also places the held object makes a feedback loop: the
placement moves the fingers, which move the placement, frame after frame.

1. Write the grip as a cost over joint angles:
   - the thumb base as a small rotation vector, the thumb hinges, the forefinger bends;
   - the contact spots where you want them, at the object's thickness;
   - pads square to each other;
   - joint limits as penalties;
   - fingers kept clear of each other.
2. Solve it with `scipy.optimize.minimize` (Nelder-Mead with many random starts, or L-BFGS-B with bounds) for each
   thickness you need. `scripts/keypinch.py GAP` does this for a lateral pinch. It prints C++ constants (a thumb-base
   quaternion, the thumb hinges, the forefinger bends) and the pinch point and line in the hand's frame.
3. Check the other fingers' clearance from the object's real shape offline. `scripts/ringclear.py` does it for a ring
   with a hole and for a flat card.
4. Hard-code the constants. At run time, interpolate between the solutions by the object's thickness, and apply them
   joint by joint about the measured axes.
5. Place the object from the **designed** pinch point and line in the hand's frame. Do not re-derive it from fingertips
   every frame (§5).

## 4. First-person pinches the camera can read

A grip can touch the object to the millimetre and still look wrong from the player's eye.
- **A tip-to-pad pinch hides the thumb.** The thumb tip meets the forefinger pad under the hand, along the fingers.
  From the eye the thumb is never seen, and the object seems to hang off a knuckle.
- **Curled fingers read as a fist.** Three fingers tucked into the palm look like a punch, not a careful pickup.

What reads well:
- **Check what the object really is first.** A ring is a hole with a band, not a disc. A card has edges and a face.
  Design for the real shape.
- **A lateral (key) pinch.** The forefinger is hooked. The thumb lies nearly straight along the side of the hand, its pad
  pressing the object onto the thumb side of the forefinger's last segment. The pinch line runs across the hand, so the
  thumb is on top, toward the eye.
- **The other fingers nearly straight (an OK sign)** when the object has a hole, or when curled fingers would read as a
  fist.
- **Choose the grip point per pickup by what the camera sees.** Score candidate grip points (e.g. 16 directions round
  the rim) and the object's two flips:
  - reward: the hand's thumb side toward the eye; the wrist above the pinch;
  - penalise: fingers pointing away from the camera or back across the body; the palm turned up.

  Pick once per pickup, log the choice, and turn the hand into that grip during the approach, not at the grab.
- **Holding the object up to look at it:** score the turns of the hand so the palm, knuckles and fingers do not lie
  between the eye and the object.
- **Flat objects by an edge midpoint,** about 1.2 cm in. At a corner the thumb runs over the edge.

Judge it with magnified stills from the game camera: the camera at the eye looking at the hand, a narrow FOV (16-24°),
every ~0.15 s of a pickup, plus a side view from a second dev camera.

## 5. Holds that never flicker

- **Fix the hold at the grab.** Compute the object's place in the hand bone's frame once, at the moment it is taken, or
  from the designed pinch, and keep it. Rebuilding it from fingertip positions every frame makes the object swing back
  and forth, which reads as flicker.
- **Spring every phase change; never switch:**
  - this covers aim, pinch weight, finger curl, reach weight, shoulder lean and the camera's lean-in;
  - on a phase change, keep the old place **and velocity** as an offset that a critically damped spring eases away over
    ~0.2-0.6 s;
  - a first-order lag sets off at full speed and jolts.
- **Keep the object in the hand while it is lowered,** and put it away once it is off screen. It must never vanish in
  view.
- **Keep a held object out of walls** by pulling it back with bisection, not in fixed steps, which jitter.
- **Tick order:** skeletal meshes tick after whatever sets the IK targets, and on `TG_PostPhysics`. Otherwise the hand
  trails a carried object by one frame (walk speed / 60, several cm).

## 6. Measuring a hand on screen

Log every frame:
- the drawn camera (the camera manager's view, not the one you set);
- the wrist;
- the thumb and forefinger tips;
- the held object's transform and its transform relative to the hand bone.

Then:
- `scripts/gripflick.py <log>` lists frames where the held object turns one way and then back (flicker), and its slide
  against the hand.
- `scripts/handjerk.py <log> [cm]` puts the wrist, tips and object in the drawn camera's frame and lists one-frame jolts
  far above the motion around them. It also lists frames where the drawn camera differs from the one the game set.

Both read tagged log lines (`GRIPF`, `HANDF`, `POVF`, `CAMF`). Their field layout is in each script's parser: log the
same fields from your game. Aim for no back-and-forth frames, and on-screen jolts under ~3°/frame².
