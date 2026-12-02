---
name: ue-tool-control-rig-grips
description: >-
  Use it BEFORE writing any code in which a character's hands hold, pick up, carry, pass, pour, stir, eat with or press
  something the camera sees (first-person hands included), and instead of a starter kit's one-pose grip (a SetHandGrip
  that closes a clip's fist round a handle) or a hand IK'd to a socket. Unreal Engine 5, any rig: hand and finger axes
  measured from the skeleton, fingers closed until their real skin touches the object (never inside it), every arm kept
  inside a person's joint ranges with the elbow and collarbone taking the turn, the arm out of the torso, the head looking
  at what the hand holds, two hands on one object, proved per frame on the game's own character. Also use it when fingers
  go through things, objects hover by the hand, the palm turns outward, the wrist twists, the elbow flips, the arm goes
  into the body, there is a gap between fingers and object, or the hand looks like a claw.
---

# Hands that hold things: Control Rig grips

## What it fixes

The default way is IK to a hand target, a library hand pose, and the object attached at a fixed offset. On camera the
fingers sink into the object or hover above it, the palm can face the wrong way, and the arm cuts through the body. This
skill places the hand from the object, closes each finger until it touches, and keeps the arm clear of the body.

**The default way is a fail, not a fallback.** IK with fixed finger curls, a library hand pose, or an object placed in
front of the camera instead of attached to the hand bone does not meet this skill. With no time for the full recipe, use
the first-person quick path below. If even that does not fit, write "grips not done" in the notes and the hand-off.

**Targets (measured with the fingers' REAL thickness):**
- 0 frames with a finger inside the object (worst under 0.25 cm);
- 3-5 fingers touching it, the thumb included; a pinch: both pads. **Touching is judged on the REAL SKIN** (the posed mesh,
  `scripts/contact_check.py`): every gripping finger's skin within 1 mm of the object (a visible gap is not a hold: the
  object looks like it hovers between the fingers) and never more than 1 mm inside it;
- **0 degrees past a person's joint range on the drawn arm, every frame** (forearm, wrist, elbow, shoulder: `ArmLimits`);
- 0 cm into the palm and into the table;
- the arm's skin outside the torso before, during and after the reach;
- **the hand and what it holds inside the game camera's view** while the hold is happening (a ladle poured off-screen
  reads as an invisible hand);
- **a character's two hands never through each other** (`contact_check.py`'s `HANDS_RESULT frames_through=0`).

## Proven in Unreal (a test bench: a CC0 mannequin, a ball picked off a table)

| Measured | The old recipe (as this skill used to say) | This recipe |
|---|---|---|
| Hand frame | hard-coded MakeHuman axes: the palm faced sideways on another rig | measured: palm faces the object |
| Fingers inside the ball (real 1.1-1.9 cm fingers) | 2.7-3.5 cm, 161+ frames | **0.00 cm, 0 frames** |
| Fingers touching the ball | 1-4 | **5 of 5, thumb 100 %** |
| Per-finger IK landing on its targets | 1.3-7 cm off | (FK: exact) |
| Upper arm vs torso while holding | ~3 cm inside (PBIK has no pole) | touching at most (-0.7 cm at the shoulder bulk) |
| Hand before the reach | stuck in the belly, wrist broken | hangs as animated, 3.7 cm clear |
| Hand turn the grip ASKED of the arm (ball, box) | 108 deg past a forearm's and wrist's range (the twisted wrist) | **0 deg drawn**: the elbow takes the turn, the rest clamped |
| Fingers vs the box | stopped 2-4 mm short (visible gap) | **0.3 mm** from it, 0 inside |
| Real skin vs the object (posed mesh, `contact_check.py`) | bone capsules said "touching": ring thumb skin **3.1 mm off**, box thumb **1.3 cm off**, little finger 3.6 cm inside | fingers closed on their measured skin: ring pads **0.6-0.7 mm**, ball **0.3-0.5 mm**, box thumb/index/ring/little **0.2-0.3 mm** |
| Ring pinch from its box (first person) | palm-up, wrung-round forearm; fingers 5.6 cm into the box | **palm-down grab, forearm turns it to the face, elbow low; 0 cm into the box** |
| Card off a table edge | index on top, thumb under: needs the palm turned OUTWARD | **thumb on top, index under, thumb-up hand** (chosen by the arm) |
| Two hands on a bat | the left arm 17 cm inside the chest (no collarbone) | collarbones in the solve: 1.7 cm (being finished: `HANDS_RESULT` has one hand up to 3 cm under the other's skin) |

A second body, a MakeHuman (MPFB game_engine) cook from a game, on the same bench (`-char=Cook`), after the thumb test and `Touch`:

| Case | Fingers touching | Inside the object | Real skin (`contact_check.py`) | Joints past range |
|---|---|---|---|---|
| Ball | 5 of 5, thumb 100 % | 0 | 0.2-0.4 mm (middle 6 mm: it touches with its first segment) | 0 |
| Box | 5 of 5, thumb 100 % | 0 | 0.2-0.3 mm (thumb 7 mm in for 0.5 s while the wrist bends 53 deg back) | 0 |
| Ring pinch | thumb and index, 100 % | 0 | thumb 0.8 mm, index 0.3 mm | 0 |
| Card off a table | index only: the thumb under the card still misses (open) | 0 | - | 10 deg (shoulder) |

The same cook rigged with `ue-tool-rigify` (proxy weights put back on its own skeleton by `rigify_to_skeleton.py`, a twist
bone per forearm; `-char=CookR`), arms and torso measured on body and clothes:

| Case | Fingers touching | Inside the object | Real skin (`contact_check.py`) | Joints past range | Hands through each other |
|---|---|---|---|---|---|
| Ball | 5 of 5, thumb 100 % | 0.11 cm | inside 0, worst gripping finger 4.9 mm off | 0 | 0 frames |
| Box | 5 of 5, thumb 100 % | 0 | 0.3 mm, 0 inside | 0 | 0 frames |
| Ring pinch | thumb and index, 100 % | 0 | inside 0.9 mm | 0 | 0 frames |

Open on this body: during the ring's approach a finger dips 1.35 cm into the table for a moment (0 on the MakeHuman
weights; not from the torso size, tested), and the thumb's designed pad sits 5.8 mm off its target (5.0 on the MakeHuman
weights).

## Use it from the start, on your own character

- **A starter kit's grip is not a grip.** A kit function that IKs the hand onto a handle and closes one clip's fist (for
  example `SetHandGrip`) leaves fingers through the bowl, a claw on the chopsticks, the hand outside the camera and the
  wrist wrung round. A game built that way looked exactly like that. Replace it for every hold the camera sees.
- **Prove the grips on the game's own character before wiring them in**, in the game itself: record each kind of hold
  with `scripts/GripPoseDump.h`, rebuild it with `poses_to_glb.py`, check it with `contact_check.py` and look at
  `render_hold.py`'s stills. `GripScene.cpp` is the reference bench (a game mode with `-object=` and `-char=<Name>`,
  fed by `prep_char.py` and `import_char.py`); it needs its own `/Game/GripTest` assets (ball, ring, bat, table,
  materials), which are not shipped, so read it as code to adapt. This skill was first proven on one CC0
  mannequin only, and a MakeHuman cook then failed the pinches: its thumb's axes came out bending backward and the pads
  stopped 2.5 mm short of the ring. Both are fixed (steps 2 and 4), and the bench now runs both bodies.
- **Rig every character whose hands are seen with `ue-tool-rigify` first**, and keep its own skeleton with
  `rigify_to_skeleton.py` so every clip still plays. Then measure it here. A game's cast of five MakeHuman people was
  rigged this way: all five passed every Rigify check, and walk, sit, eat and talk kept playing. A MetaHuman is the
  exception: it keeps its own skinning and goes on the bench as it is; Rigify only if its hands fail there.
- **Use `GripHand`, `ArmLimits` and the measuring scripts as they are; do not re-write them for the game.** Write a thin
  wrapper that calls them (where the hand goes, which fingers grip, when it lets go). A game that re-implemented the
  solver from this page measured "touching within 0.3 mm" in game while the real skin was 1-2.7 cm off.

### Your rig

`contact_check.py` reads every rig below by its own bone names and prints the bones it used. `GripHand.cpp`, the bench
and the Control Rig builders use UE-style names (`<finger>_0<j>_<side>`, `<finger>_tip_<side>`, `hand_<side>`).

| Rig | Its hand bones | Before the recipe |
|---|---|---|
| UE mannequin, MakeHuman `game_engine` | `hand_r`, `index_02_r` | none |
| Mixamo, and generated rigs named like it | `mixamorig:RightHand`, `RightHandIndex2` | rename the hand and finger bones to UE style in Blender before import (the weights follow the bones), or map the names in your wrapper; then add tip bones |
| 3ds Max `Bip01`, Rocketbox | `Bip01 R Hand`, `Bip01 R Finger12` (finger 0 is the thumb, the second digit the segment) | fingers close about local -Z (`BEND_AXIS` in `hand_fk.py`, references/grip-design.md); rename or map as above |
| Rigify | `DEF-hand.R`, `DEF-f_index.02.R` | `ue-tool-rigify`'s `rigify_to_skeleton.py` puts the weights back on the character's own skeleton first |
| No finger bones (one generated rig's export stopped at `LeftHand` / `RightHand`) | the hand only | no grip can close it: re-rig with fingers (`ue-tool-rigify`) or keep its hands off close shots; `contact_check.py` prints `CONTACT_PROBLEM` |

Check the rig before planning holds round it: open it in Blender and look for three bones per finger.

## Use it, skip it

| Use | Skip |
|---|---|
| A hand over ~150 px tall on screen holds, picks up, turns or presents something | Wide shots where the hand is a few dozen pixels |
| The grip itself matters: a handle, a ring, a card, a ball | A fist is the right pose and the camera is not close |
| Customers handing things over, a first-person hand inspecting things | Crowds (it is cheap, but nobody sees it) |

## The recipe

1. **Measure the character once** (setup.md):
   - `scripts/measure_radii.py` (Blender) writes each finger segment's, the palm's, the arms' and the torso's real
     thickness (cm) from the skinned mesh. A mannequin's fingers were 1.1-1.9 cm, not the 0.55 cm a fixed constant assumed.
   - Fingertip bones (`<finger>_tip_<side>`): `scripts/add_fingertip_bones.py`, or rename the rig's leaf end bones.
2. **Measure the hand, never assume it** (`GripHand::Init`, from the skeleton's reference pose):
   - along the fingers = wrist to middle knuckle; toward the thumb = little-finger knuckle to index knuckle; the palm =
     along x thumb side (flip it so the thumb folds to the palm side);
   - each finger joint's closing axis = the local axis nearest (bone direction x palm); the thumb's toward the little
     finger and into the palm.
   On the CC0 mannequin the thumb side was +Y and the palm -X; the old hard-coded +X/+Y turned the hand 90 degrees.
   **The thumb's axes are then TESTED** (`GripHand::Init`): each local axis, both signs, turns the joint 25 degrees, and the
   one that brings the tip nearest where a thumb closes to (in front of the index and middle fingers' middle joints) wins;
   the base's swing is the remaining axis that helps most. From geometry alone a MakeHuman thumb's last joint came out
   bending backward, and every pinch missed by 7 mm with the thumb hyperextended. Log them (`GRIP_HAND`).
3. **Place the hand from the object**: the grip frame on the object (`L` toward the thumb, `P` palm to object, `F` along the
   fingers) mapped onto the MEASURED hand axes; the knuckles' skin clear of the object (gap = the thickest knuckle's
   measured thickness + 0.4 cm, not a constant).
4. **Close the fingers until they touch** (`GripHand::Close`): from a relaxed pose, base joint first (the joints after it
   following), each joint stopping when the finger's skin meets the object, the table or the palm, or reaches its natural
   limit. Fingers that miss the object stop at the palm instead of folding into it. **Test the held object against each
   finger's REAL SKIN**, not a capsule round its bone: `measure_radii.py` writes every finger segment's outer skin points
   ("skin" lines, in a frame built from joint positions), `GripHand::Init` puts them on the bones, and `Close`/`Free`/
   `Clearance` test the object against them (capsules only for the table and the palm). A capsule cannot reach millimetre
   contact: a thumb tapers to its tip and bulges at its base, so it read "touching" with the skin 3 mm off. Stop at **0.3 mm** (`Margin` 0.03) and
   halve the last degree down to 1/16 (`Close` and `Free` both do): a 1-degree step at a fingertip 8 cm out is 1.4 mm, a
   gap anyone sees. Count a finger as touching only within 1 mm.
   **A pinch ends with `GripHand::Touch`**: a designed pinch (the index pad set, the thumb solved to face it) can end a
   few millimetres short on a hand whose thumb cannot quite make it, which reads as no hold, and the object is left behind
   when the hand lifts. `Touch` moves each joint of the pad's finger on its own (a small coordinate search) until its skin
   is within 0.3-1 mm of the object: curling all joints together slid the thumb's nearest skin sideways and missed by
   1.4 mm either way. A design up to 9 mm short is still a pinch; `Touch` closes the rest.
5. **Apply the pose exactly: FK finger controls.** `GripHand::Locals` gives each finger bone's local transform; the rig
   (`build_grip_rigs.py`, `GRIP_FINGERS=fk`) sets the bones from one FK control each, after the arm solve. In a code anim
   instance (no rig asset) write the same locals into the pose. Do not send joint positions to a per-finger IK: measured,
   it landed 1.3-7 cm off reachable targets, back inside the object.
6. **The arm by Two Bone IK with a collision-aware pole** (`ArmPole` in `GripScene.cpp`): the elbow can only swing round
   the shoulder-to-wrist line, which never moves the hand; start from the natural direction (down, out, a little back, in
   the body's frame measured from the feet and shoulders) and swing by the smallest angle that keeps the upper arm and
   forearm (measured thickness) clear of the torso (an elliptic cylinder, measured depth and width), eased by a critically
   damped spring. The pole sits one upper arm beyond the elbow, never near the line. Full Body IK has no pole: it tucked
   the upper arm into the chest.
7. **A human arm, every frame** (`scripts/ArmLimits.h/.cpp`, `LimitHand` in `GripScene.cpp`). Two Bone IK gives the hand
   exactly the rotation asked for: a palm turned outward, a wrist wrung 180 degrees. So split every hand goal into what the
   joints would need and keep it inside a person's ranges (CDC normal joint range of motion; clinical tables):
   - **forearm rotation** about the forearm, from the natural neutral (the thumb on the side away from the elbow's bend,
     the palm toward the body): pronation (palm down) 80, supination (palm up) 85. Never palm-outward;
   - **wrist**, after that rotation (it cannot twist): flexion 70, extension 60, radial 20, ulnar 30;
   - **elbow** 0-145; **shoulder** at most 50 behind the body; the hand within 95 % of the arm's reach (a straight arm has
     no elbow and no forearm frame).
   In this order: (a) the **collarbone** (`ChooseClavicle`): how far the shoulder comes forward and up, (b) the **elbow**
   (`ArmPole`): every swing round the shoulder-wrist line scored by the torso (a HARD limit: never traded for comfort),
   the forearm's and wrist's comfort for this hand rotation (`ArmLimits::Comfort`), the effort of holding the upper arm up
   (free to ~45 deg, steeply more: "raise the elbow a little", not a chicken wing) and a small cost for leaving the natural
   elbow; (c) only then is what is still out of range taken out of the hand's turn (`ArmLimits::Clamp`, 3 deg inside the
   ranges, turned about the grip point so the fingers stay on the object), and the pole set again for where the wrist ends
   up. Measure the DRAWN arm every frame (`ArmLimits::Measure`): it must read 0.
8. **Every free choice of a grip is the arm's** (`ArmCost`: the best elbow for a goal, no state). A pinch can turn about its
   pinch line, a pinch has two sides (which pad on top, which side of a ring), a two-handed tool can roll and lean: choose
   each by the arm's cost over the WHOLE motion (the grab, the lift, the show), never by a rule like "thumb on top" or
   "fingers forward" (each of those forced a palm outward in a test). Present objects the way the world presents them
   (a ring box faces the person) and let a held thing turn WITH the hand as it is lifted toward the face; the small turn
   to look at it comes mostly from the elbow and shoulder.
9. **The body under the arms** (`BodyPose`; rig: body FK controls, `body_weight`): the head turns to look at what the hand
   reaches for or holds (neck 40 %, head 60 %, within turn 70 / up 40 / down 45; a first-person camera rides the head),
   the torso turns over the three spine bones for a swing, the collarbones as chosen in 7a. All applied BEFORE the arm IK,
   on top of the animation's own pose.
10. **Two hands on one object** (the bat in `TickBat`): one hand carries it, the other is placed on it from THIS frame's
   object; its roll and lean are chosen for both arms together (neither hand can turn alone without coming off), and both
   arms go through 7. Lay a swing out from the character's own shoulders, in its body frame, every key within reach and in
   front of the chest; a two-handed swing needs the collarbones and a side-on stance. A hand closed round a cylinder grips
   as well anywhere ROUND it: let each hand pick its place round the handle by its own arm (locking both to fixed sides
   crossed the forearms), and do not let it move once the tool is held. Solve the two hands as one closed chain (the bat
   follows where the second arm can hold it, then the first is checked again).
   - The elbow travels to a new angle the way round that stays clear of the torso (the shorter arc swept the arm through
     the body for a frame).
11. **Idle from the animation, and the rig eased in**: before the reach, the hand goal is the ANIMATED hand (the hidden source
   mesh), never the visible one (the rig's own output: a loop that kept the hand in the belly). Everything the rig does is
   scaled by a `rig_weight` control that is 0 by default and eased in once the targets are set.
12. **The timeline of a pick-up**: relaxed fingers during the reach (kept clear of the table and the object), opened a little
   ~0.4 s before contact, closed over ~0.3 s; the hand lifted by however much its fingers would go into the table (worked
   out fresh each frame from the planned hand, eased); the object attached WHERE IT IS at contact (no snap to a planned
   offset), and only once the hand has finished moving into the grip (grabbing mid-turn locks in a hand that is still
   turning); the fingers keep closing ~0.6 s after the lift, then the hold is fixed (no re-solve, no flicker).
13. **Measure every frame, then look** (below).

## First-person quick path

For a first-person hand that pinches small things (rings, keys, cards, coins): measure the hand (step 2), pose the pinch
with `scripts/keypinch.py` (offline, for each thickness) or with `GripHand::Close` on the object's box or sphere, apply it
as FK, solve the arm by Two Bone IK with the pole and arm limits of steps 6-7 (or PBIK per `references/pbik-direct.md`),
choose the pinch's side and turn by the arm's cost (step 8), turn the head to the object (step 9), attach the object
to the hand bone at the pinch point once, and take one magnified still from the game camera.

## Done when

- The measurements above (logged every frame on the drawn skeleton, with the measured thicknesses): 0 frames inside the
  object, 3-5 fingers touching (within 1 mm) including the thumb, 0 cm into the palm and table, **0 degrees past a joint's
  range** (`GRIP_JOINTS`, `joint_over_max_deg`), the arm outside the torso before, during and after the reach, and the
  **real skin** of every gripping finger within 1 mm of the object and not inside it (`contact_check.py` on the hold's GLB:
  `gap_max_cm` <= 0.1, `inside_max_cm` <= 0.1), no back-and-forth in the held object (`scripts/gripflick.py`), no one-frame hand jolts
  (`scripts/handjerk.py`).
- Each check seen to FAIL on the old way first (run the old mode once), so its zero means something.
- Looked at: the pick-up and the hold from the front, the side and the game camera. `scripts/poses_to_glb.py` turns a
  recorded run into an animated GLB anyone can orbit in a browser.
- **Seen from the game's own camera**: at every hold, frames from the camera the player has, with the hand and the object
  in frame. A pour, a ladle or a pass that happens below or beside the view is an invisible hand: move the camera, the
  character or the work surface (and let the body turn with the look) until it is in view, or have the camera follow the
  hands while a task plays.
- **The two hands apart**: `contact_check.py` prints `HANDS_RESULT` (the two hands' skin, every frame); `frames_through`
  must be 0 for every character, the ones that eat or gesture included.
- **Skin opaque**: every body and garment material OPAQUE (only hair, brows and lashes masked). An RGBA skin texture made
  the glTF material alpha BLEND, and the hands rendered as a blocky see-through patchwork in every review still.
- **The numbers are in the hand-off.** A grip with no numbers is not done.
- **In the game itself, not only on the bench:** record a pose dump of each kind of hold in the game (`scripts/GripPoseDump.h`), rebuild it with
  `poses_to_glb.py`, run `contact_check.py` on it and look at `render_hold.py`'s stills. Dump the held object **where it
  is drawn** (the actor's transform at measure time), never the plan you passed in: a game that dumped the plan saw the
  handle lying across the knuckles in the check while the game drew it in the hand.

## Traps

- **Hands solved before the feet.** A floor or foot IK layer that runs after the hand IK lifts the body and leaves the
  hand above the item (21 cm over a watch on a low table). Solve the hands LAST, after foot IK and the pelvis fit.
- **Closing a hand that has not arrived.** The recipe closes fingers round an object at the hand; it does not bring the
  hand there. Reach until touch first: lower and bend toward the item until the palm is within about 3 cm of it,
  measured in engine on the drawn hand, then close. For a small item (a watch, a locket) search for the pinch point
  between thumb and index, or slide the item into the fingers while they close, or they close beside it.
- **Keeping a starter kit's grip** because it "already holds things": one closed fist, no contact, no joint ranges.
- **A skinned character in several meshes** (body, clothes, hair, eyes, teeth): measuring or checking the first or the
  biggest one measures the hair or the shirt. `measure_radii.py` and `contact_check.py` take the mesh with the most
  vertices weighted to finger bones and print its name.
- **Thumb axes from geometry alone** (step 2) and **a pinch that stops short** (step 4): test them, close with `Touch`.
- **A grab planned from too far away**: guests planned a bowl grab 80 cm off, and the arm limits asked for 160-degree
  forearm turns: both hands knotted into each other. Start a grab only once the object is within ~0.9 of the arm's reach,
  and check `HANDS_RESULT`.
- **The torso measured on the body alone**: MakeHuman/MPFB deletes the skin under the clothes, and the cook's torso
  measured 4.4 x 3.2 cm (a stick). `measure_radii.py` measures the arms and the torso on every skinned mesh except hair and
  head parts (it prints them as "outer meshes").
- **A held object drawn wrong in the review GLB**: `poses_to_glb.py` used to turn the object by `GR q GR^-1` (a turn), not
  `GR q` (an orientation); whenever the fit `GR` was not identity a bowl lay upside down beside the hands. Fixed.
- **"Inside" from the nearest face's normal**: at a sharp edge (a bowl's rim) it is ambiguous, and a vertex 20 cm away
  read 22 cm inside. `contact_check.py` confirms inside by ray-crossing parity.
- **The eye above the hands**: a 158 cm cook under a 165 cm eye had its shoulders 18 cm below the camera and the pot handle
  above the shoulder. Make the character's eye height match the camera's (or the camera the character's).
- **Re-solving every frame for every person**: three gripping people cost 15 fps and a 100 ms hitch at each grab search
  (a take failed for it). Re-solve the fingers at most every ~0.15 s once a hold is set, and coarsen the elbow search.
- **A character shorter than the bench's**: the bench's object positions (a 100 cm table, the bat keys) are for a 180 cm
  mannequin. A 160 cm cook reaches 16 cm short at the bat's backlift. Place a game's work surfaces from the character's own
  shoulder height and reach.

- **Hard-coded bone axes.** Hand and finger axes differ by rig (MakeHuman, 3ds Max Biped, a glTF import). Measure them
  from the reference pose; log them.
- **A constant finger thickness.** Thick fingers sink by the difference. Measure it from the mesh.
- **Contact judged on bone capsules.** A capsule's thickness is a percentile of the whole segment; the skin that actually
  meets the object is thinner (a thumb tip, 1.7 mm) or thicker (a little finger's pad) than that. The numbers say
  "touching" while the picture shows the object hovering between the fingers. Close on the measured skin points and check
  the posed mesh with `contact_check.py`.
- **Per-finger IK to wrap targets.** Unreachable targets leave the fingertip inside the object; even reachable ones landed
  cm off. Compute the pose against the object and apply it as FK.
- **Feeding the rig's output back as its goal** (reading the visible mesh's hand as "where the animation has it"). Read idle
  poses from the source mesh.
- **A rig that solves before its controls are set** reaches for the world origin on frame one. Ease a weight control in.
- **A pole as a fixed world offset** breaks when the character turns; **a pole near the shoulder-wrist line** flips the elbow.
- **Full Body IK for an arm near the body**: no pole, so the elbow tucks into the chest.
- **Two Bone IK wrist and forearm**: no limits of their own. A "75 degrees from the forearm" bend limit is not enough: it
  lets the forearm wring round and the palm face outward. Use `ArmLimits` (rotation and bend, measured from the elbow's plane).
- **A grip rule that fixes the hand's turn** ("fingers forward", "thumb on top", "index on top, thumb under"): with a right
  hand several of these need the palm turned outward. Let the arm choose (step 8).
- **Comfort traded against the body**: a weighted sum let the elbow go 7 cm into the chest to save the wrist. The torso is
  a hard limit.
- **An elbow raised to shoulder height** to avoid a wrist turn: charge for holding the upper arm up.
- **A pinch whose line runs along the fingers** (a tip pinch) cannot go through a flat thing lying flat with the fingers
  level: on a card, take the side whose pinch line the hand can hold (thumb on top, index under).
- **A two-handed reach across the body with no collarbone**: the far arm goes through the chest whatever the elbow does.
- **Reading a GLB's frame as the dump's frame**: `poses_to_glb.py` keys each sample at its game time from the first sample, at
  the dump's own rate (it prints both); read seconds, never frame numbers (Blender opens the GLB at 24 fps: frame = t x 24 + 1).
- **Snapping a held object to a planned offset at the grab**: it jumps by however far the hand is off the plan.
- PBIK carries state between frames; a rig built on a skeletal mesh breaks when the mesh is re-imported (rebuild by script);
  bone names differ by rig (resolve and log every chain; a missing chain silently never runs).
- `GLOG`-style macros that expand to a block break `if (...) X; else ...`: brace them.

## Scripts

| Script | What it does |
|---|---|
| `scripts/ArmLimits.h`, `scripts/ArmLimits.cpp` | A person's arm: forearm rotation, wrist bend, elbow, shoulder measured for any hand goal (`Measure`), clamped inside the ranges (`Clamp`), scored (`Comfort`) |
| `scripts/GripSceneMembers.h` | The members `GripScene.cpp` uses (the bench's game mode), to copy onto yours |
| `scripts/GripHand.h`, `scripts/GripHand.cpp` | The measured hand: axes, closing axes (the thumb's tested), relaxed/open poses, `Close` (until touching), `Touch` (a pinch pad onto the object), `Free`, `Locals` (FK), `Clearance` |
| `scripts/GripScene.cpp` | Reference scenes (`-object=ball|box|slide|ring|bat`): measured hand frame, reach timeline, `ArmPole`/`ChooseClavicle`/`LimitHand`/`ArmCost`, `BodyPose` (head, spine, collarbones), pinch design and the arm's choice of its free turns, the card slid to an edge, the ring from its box (first person), two hands on a bat, table lift, attach at contact, all measurements |
| `scripts/build_grip_rigs.py` | Editor Python: `CR_GripB` (body FK controls on the spine, collarbones, neck and head with `body_weight`, applied first; Two Bone IK on both arms with `rig_weight`/`rig_weight_l`; 15 FK finger controls per hand; `GRIP_ARM=pbik`, `GRIP_FINGERS=ik` for the old way) and `CR_GripA` (the normal way, to measure against); bone axes measured |
| `scripts/measure_radii.py` | Blender: each finger segment's (all round and pad side), the palm's, the arms' and the torso's thickness (cm), and each finger segment's real skin points, from the skinned mesh |
| `scripts/contact_check.py` | Blender: on a run's GLB, every finger's real skin against the held object, per frame (gap and inside, cm), and the two hands against each other (`HANDS_RESULT`): the proof of contact |
| `scripts/poses_to_glb.py` | Blender: a recorded run (bone transforms per frame) rebuilt as an animated GLB for review; the object a ball, box, torus, bat, cylinder or frustum (a bowl, a cup) |
| `scripts/GripPoseDump.h` | A hold recorded in the game: the skeleton's reference pose, then per frame the held object as drawn and every bone, in the format `poses_to_glb.py` reads |
| `scripts/pbik_arm_direct.cpp` | Reference C++: `FPBIKSolver` from a code anim instance |
| `scripts/hand_fk.py`, `scripts/keypinch.py`, `scripts/ringclear.py` | Offline first-person pinch design (numpy + scipy) |
| `scripts/gripflick.py`, `scripts/handjerk.py` | Per-frame logs: flicker of the held object, one-frame hand jolts |
| `scripts/add_fingertip_bones.py` | Blender: fingertip end bones |
| `scripts/prep_char.py`, `scripts/import_char.py` | Put the game's own character on the bench: tip bones and a standing clip (Blender), then into `/Game/GripTest/<Name>` (editor Python); build its rigs with `GRIP_SKM=/Game/GripTest/<Name>/<Name> GRIP_RIG_DIR=/Game/GripTest/Rigs<Name>`, radii to `RawAssets/radii_<name>.txt`, run with `-char=<Name>` |
| `scripts/render_hold.py` | Blender: stills of a run's GLB at given times from three sides, framed on the hand and the object |

Setup: [references/setup.md](references/setup.md). Step by step: [references/walkthrough.md](references/walkthrough.md).
First-person design and measuring: [references/grip-design.md](references/grip-design.md).
