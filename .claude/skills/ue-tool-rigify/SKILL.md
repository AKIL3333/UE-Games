---
name: ue-tool-rigify
description: >-
  Rigging a generated, scanned or odd humanoid character with Blender's Rigify so it can be hand-animated and used in
  Unreal Engine 5: fitting the human metarig (with fingers) to measured joints, bone rolls that bend fingers toward the
  palm, elbow and knee pre-bends with pole vectors so IK limbs never flip, generating the control rig (IK/FK), binding
  with proxy weights (a voxel-remeshed watertight copy, weights copied back with Data Transfer), checks and posing tests,
  and exporting one deform skeleton, or putting Rigify's weights back onto the character's own game skeleton so every clip
  keeps playing. Setup, a walkthrough, traps and scripts included. Use it for every character whose hands are seen
  holding or doing things (before ue-tool-control-rig-grips), when a character has no working rig, its auto-rig tears in
  deep poses, or it must be keyed by hand, and whenever someone says a mesh tears, stretches or has spikes when it moves,
  fingers bend backward, fuse or will not curl, or an elbow or knee flips or pops.
---

# Rigify with proxy weights

## What it fixes

Generated and scanned characters are often many overlapping shells: clothes over a body, hair cards, separate eyes.
Blender's automatic (bone heat) weights fail on such meshes. Some vertices get no weight, and the mesh tears at hips,
knees and shoulders in deep poses. Rigify gives a full animator rig (IK/FK arms and legs, a spine, controls), and **proxy
weights** give clean skinning:
1. weight a watertight voxel-remeshed copy (open shells capped first);
2. copy those weights back onto the real mesh.

**Target:** under 0.5 % of vertices unweighted; arms-up, deep-bend and squat poses without tearing; one deform skeleton
for the engine.

## Use it, skip it

| Use | Skip |
|---|---|
| Every character whose hands are seen holding, eating, pouring or gesturing (then `ue-tool-control-rig-grips`) | Background people whose hands are a few dozen pixels; a MetaHuman, unless its hands fail the grips bench |
| A character to be hand-animated (keyed moves, an animation tool) with no working rig | Non-humanoid shapes the basic human metarig does not fit (use a custom metarig) |
| An auto-rig that tears or spikes in deep poses, a generated character that needs IK/FK controls | |

**A character that already has a game skeleton keeps it, with Rigify's weights.** MakeHuman/MPFB `game_engine`, UE
Manny/Quinn and Mixamo characters already play clips made for their skeleton; swapping the skeleton for Rigify's would cut
them off every clip. Run `rigify_test.py` on them anyway (the metarig is fitted onto their own joints), then
`rigify_to_skeleton.py` puts Rigify's proxy weights back onto their own bones: the same skeleton, the same clips, Rigify's
skinning. A game's five MakeHuman people went through it: every check passed on all five, walk, sit, eat and talk kept
playing, and the grips skill then measured their hands.

**A MetaHuman keeps its own skinning.** Its weights and finger bones are made for its body, and its face mesh has its
own rig. Put it on the grips bench as it is (`ue-tool-control-rig-grips`, `-char=<Name>`), and send it through Rigify
only if its hands fail there (fingers that fuse, tear or will not curl). Write which way it went in the notes.

## Quick start

```bash
blender -b --factory-startup -P scripts/rigify_test.py -- character.glb out/ proxy 0.012
#                                                         input        out  mode   voxel size (m)
```
The input **must** already carry a rig (one armature): its joint positions place the metarig. The script:
- joins every mesh that armature deforms (body, clothes, hair, eyes) into one, and leaves unrigged props out;
- fits the **human** metarig, fingers and palms included, to the source joints, and removes the metarig's face rig;
- keeps the metarig's roll convention on every bone: body bones turn with the character's facing, hand bones with the hand,
  so fingers bend toward the palm and limbs bend about the right axis;
- pre-bends any elbow or knee that is nearly straight (6°, back for elbows, forward for knees), so the IK plane exists;
- generates the rig, turns the pole vectors on, and binds with proxy weights (`direct` for plain bone heat);
- runs the checks below, poses both rigs the same way, and renders a side-by-side comparison and a hand close-up (open,
  fist);
- prints `RIG` lines and one `RIG RESULT PASS|FAIL` line, and saves `rigify_test.blend` with the map of which source bone
  each part was fitted on.

For a character with its own game skeleton (clips made for it), then:
```bash
blender -b --factory-startup -P scripts/rigify_to_skeleton.py -- character.glb out/rigify_test.blend character_rigified.glb [--twist]
```
It matches every Rigify deform bone to the game bone it was fitted on (palms to the hand, each finger joint to its bone,
breasts and other off-skeleton bones to their parent's), gives each game mesh vertex the weights of the nearest point on
Rigify's bound body, leaves head-only parts (hair, brows, lashes, eyes, teeth) their own weights, exports every non-cut-out
material OPAQUE and prints `RIG2SKEL RESULT PASS|FAIL`. `--twist` adds a forearm twist bone per arm (the lower half of the
forearm, weighted from Rigify's twist half): turn it with ~60 % of the hand's roll about the forearm, so a turned-over
hand does not wring the wrist.

It finds the source bones by name in Meshy/Mixamo style (`Hips`, `LeftForeArm`, `LeftHandIndex1`), UE style (`pelvis`,
`lowerarm_l`, `index_01_l`, MPFB's `index_tip_l`) and 3ds Max Biped style (`Bip01 L Forearm`, `Bip01 L Finger1`), and orders the spine bones by
height. For any other rig it stops with `RIG ERROR` and lists the missing roles and the rig's own bone names: add those
names to `ROLES` and `FINGER_NAMES` in the script. A source with no finger bones gets mitten hands and a failed
`fingers_fitted` check.

| `RIG CHECK` | Passes when |
|---|---|
| `fingers_fitted` | all 30 finger joints sit on the source's joints |
| `weights` | under 0.5 % of vertices unweighted, and under 0.5 % more than 4 % of the height from the proxy (a proxy that lost a body part still weights everything, from the wrong part) |
| `poles` | each arm and leg pole target lies within 15° of the limb's bend direction |
| `ik_sweep` | hands and feet moved along a path by IK: halving the step size halves each elbow's and knee's worst swivel step (a flip does not shrink) |
| `finger_curl` | each finger's master control bends every joint toward the palm, and moves the thumb tip across it |
| `fingers_own_skin` | every finger DEF bone owns (weights most) at least 15 vertices: no two fingers fused in the proxy |

Each check was seen to fail on the old fit (`RIG_OLDFIT=1`): a dead-straight T-pose gave poles 180° off and every limb
flipping, and global rolls bent 8 of 10 fingers backward.

Setup: [references/setup.md](references/setup.md). Step by step: [references/walkthrough.md](references/walkthrough.md).

## Done when

- `RIG RESULT PASS`: every check above (`fingers_own_skin` included).
- With a game skeleton: `RIG2SKEL RESULT PASS`, and every clip the character plays seen playing on the result.
- Every body and garment material OPAQUE in what the engine draws (only hair, brows and lashes masked).
- Unweighted vertices under 0.5 %.
- One deform skeleton (a single root) in what the engine imports.
- Three test poses rendered and looked at: arms up, a deep elbow and knee bend, a squat.
- The hand close-ups looked at: an open hand with straight, separate fingers, and a fist with the fingers in the palm and
  the thumb across them.

## Traps

- **Rigify's deform (`DEF-`) bones are parented to ORG and MCH bones,** so on their own they form many separate trees.
  Re-parent the deform bones into one tree, or export a deform-only copy, before the engine sees the skeleton.
- Move the rig, never the bound mesh separately: the mesh would get its transform twice.
- Enable the add-on after `read_factory_settings`, because a factory reset turns it off.
- Pose through the FK controls with `IK_FK = 1.0` on the limb parents when posing by script.
- **A straight limb has no bend plane.** Rigify's limbs take their bend axis from the bend in the metarig. With an elbow or
  knee exactly on the line (a stiff T-pose from a generator), the pole lands on the wrong side and the limb flips 180°.
  Pre-bend it before generating.
- **`calculate_roll` with a global axis is undefined for vertical bones** (legs, spine) and wrong for fingers: they bent
  backward. Keep the metarig's own roll through the fit (`align_roll` to its old Z, turned with the body or hand).
- **Rigify generates with `pole_vector` off.** Turn it on (`upper_arm_parent.*`, `thigh_parent.*`) so the elbow and knee
  follow a control instead of the hand's twist, and animate with `IK_Stretch` 0 for a game skeleton.
- **The basic-human metarig has no fingers.** Use the human metarig and fit the fingers, or the hands can never grip.
- Rigify is GPL. Ship the rig and weights you made, never the add-on.
- **A voxel remesh fills only closed shells.** An open shell has no inside and vanishes from the proxy. Open shells are
  clothes, and a body whose parts under the clothes were deleted (MakeHuman/MPFB exports). A MakeHuman cook's proxy kept
  only the head, hands and feet. Merge the seam-split vertices and cap every open boundary loop before remeshing. Look at
  the proxy, or at the `weights` check's "far from the proxy" count.
- **One bad island fails bone heat for every bone** (`failed to find solution for one or more bones`, then 100 %
  unweighted). The bad island is a voxel crumb from hair cards or lashes, or an island that cannot see its nearest bone.
  Scale and unapplied transforms were not the cause (×10 failed the same). After a failed solve, drop crumbs under 1 % and
  blind islands, then bind again. Don't drop them up front: a fingertip crumb is a real fingertip, and dropping it leaves
  the tip behind in a fist.
- **Plain bone heat (`direct`) leaves inner parts unweighted** (teeth, tongue, eyes: 23 % of a MakeHuman cook), because
  it only weights vertices that can see a bone. The proxy transfer gives them the nearest surface's weights.
- **A voxel too coarse for the hand fuses fingers.** At 0.012 m a MakeHuman hand's ring and little fingers became one
  lump in the proxy: the little finger's last two bones got no skin and it rode along with the ring finger, while every
  other check passed. `fingers_own_skin` catches it; bind again at half the voxel (0.006 m passed on all five people of a
  game's cast).
- **An RGBA skin texture makes a see-through skin.** Blender's glTF export marks an alpha-linked material alpha BLEND; the
  hands render as a blocky patchwork with back faces showing through, in review stills and in the engine. Save skin
  textures RGB and export skin and clothes OPAQUE (`rigify_to_skeleton.py` does).
- **A body shorter than the clothes**: MakeHuman deletes the skin under clothes, and a sleeve cut back to the elbow leaves
  a hollow forearm. Keep the body's skin from the elbow down when the sleeves are short, and look at the forearms.
- **Don't test finger curl by where the tip goes.** A finger already curled at rest (MakeHuman) folds its tip back toward
  the knuckles in a fist, away from the palm's plane, so 8 of 10 correct fingers read as "backward". Measure each joint's
  bend about the hand's curl axis (wrist-to-knuckle × palm normal).
- The fingers follow the source's joints: a rig with clumsy finger joints gives clumsy fingers. Look at the hand
  close-ups before animating close-up hands.

## Scripts

| Script | What it does |
|---|---|
| `scripts/rigify_test.py` | Fits the metarig to the input's joints, generates the rig, binds (proxy or direct), poses the test set, renders a comparison, reports weighting and skeleton problems |
| `scripts/rigify_to_skeleton.py` | Rigify's proxy weights put back onto the character's own game skeleton (clips keep playing), optional forearm twist bones, materials opaque |
