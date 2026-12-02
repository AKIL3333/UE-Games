---
name: ue-tool-physics-control
description: >-
  Characters that react to hits, pushes and brushes in Unreal Engine 5 while still playing their animation, using the
  Physics Control plugin (UPhysicsControlComponent): limbs from start bones (arms, head and legs before the spine), world-
  and parent-space controls, measured presets, legs and pelvis kinematic and drawn from the animation, impulses timed to
  simulating bodies, carrying a simulated prop, physics assets that keep small limbs (a 6 cm C++ helper), hit-only
  blending for animals, and how to measure a reaction. Setup, a walkthrough, traps and C++ included. Use it whenever
  anything touches a character during play (balls, bullets, crowds, doors, wind, a player walking through people), or
  when someone says characters are statues, ignore hits, are stiff when hit, flop like ragdolls, or an animal's front
  shakes or its legs drift.
---

# Physics Control: hit and push reactions

## What it fixes

An animation-only character ignores what hits it: a ball bounces off a statue. A full ragdoll falls over. Physics Control
sits between the two: the upper body is simulated but pulled back toward the animation by spring controls. A hit knocks
the head and chest a few centimetres, and they come back within a fraction of a second while the feet stay planted.

**Target:** a hit knocks the head a visible 5-10 cm and it returns to within ~3 cm in under half a second; the feet do
not slide; no limb goes through the body.

## Use it, skip it

| Use | Skip |
|---|---|
| Anything touches the cast during play: projectiles, crowds, doors, props, wind | Nothing ever touches them |
| A player walks through or past people; tackles, shoves, a body pushing or carrying | Snappy canned hit reactions are the intended look |
| Hit reactions should differ by where and how hard the hit lands | Four-legged animals between hits: blend it in only for the hit (below) |

**Cost measured:** ~0.3 ms a frame for one character, ~6 ms for 23 (controls 3.7, blending 2.0, Chaos 1.0). Past a
dozen reacting at once, give the rest canned clips.

## Quick start

1. Enable the `PhysicsControl` plugin; add `"PhysicsControl", "PhysicsCore"` to `Build.cs`.
2. Make sure the skeletal mesh has a **physics asset with bodies on every limb you control**. For imported characters
   build it with `scripts/physasset_create.cpp` (6 cm minimum bone size; the editor's Python call uses 20 cm and skips
   forearms): [references/setup.md](references/setup.md) §2.
3. Call `SetupPhysicsControl(Mesh)` from `scripts/physctl_setup.cpp` after the mesh is spawned and playing its
   animation. Read its `PHYSCTL ... per_limb:` line: every limb needs bodies.
4. Apply hits once the chest body reports it is simulating.
5. Measure the head's offset from an animation-only copy (`references/walkthrough.md`), then look at a filmed knock.

## The recipe in one screen

- Limbs, described by their start bones, go to `CreateControlsAndBodyModifiersFromLimbBones`. **Order matters:** each
  limb takes every body below its start bone that an earlier limb has not taken. List each arm from its clavicle, the
  head from the neck, each leg from its thigh, **then** the spine from the first spine bone including its parent (the
  pelvis). Listed first, the spine takes every body and the arm limbs come out empty.
- It returns name maps for every world-space control, parent-space control and body modifier, per limb. Keep them: you
  address limbs through them.
- **Legs and pelvis kinematic, and their physics blend weight 0.** Kinematic alone leaves the blend at 1, so the drawn
  legs follow bodies that trail the pose by a frame (feet drawn up to 33 cm off).
- **Arms:** no world-space controls; parent-space angular strength ~32 (at the trunk's 8 they hang ~16 cm off the
  animation standing).
- **Presets** (measured on a stock-mocap footballer):

  | Preset | World-space linear / angular | Parent-space angular | Measured |
  |---|---|---|---|
  | **Firm** (start here) | 2 / 2 | 8 | head knocked ~8 cm (24 max), back within 3 cm in ~0.35 s |
  | Stiff | 4 / 4 | 12 | ~4 cm, back in ~0.18 s: barely reads at a distance |
  | Soft | 1.5 / 1.5 | 6 | knocked further and stays out of pose: drunk, exhausted, small animals tumbling |

- **Hands at work:** while the hands must stay on a hold (a grip, a ledge, a block), draw the trunk and arms from the
  animation (blend 0) so IK can place the hands. A held object's
  grip and arm come from `ue-tool-control-rig-grips`: keep both arms at blend 0 for the whole hold, so the simulation
  never pulls the hand off its measured grip. While they work loosely (pushing, carrying), let the simulation show
  through (blend ~0.55). A slipping hold hands the body to the simulation (~0.75) with a jolt down that arm.
- **Impulses:** queue them until the chest simulates; spread a push or bump over three frames; sweep balls against the
  character's real bodies, not one capsule, and give the flinch the momentum the ball lost.
- **Carrying:** a control from the pelvis to the carried prop, its target moved along the lift and carry paths, keeps
  the prop a simulated body that collides while carried. After letting go, let it meet the capsule again only once apart.
- **Animals:** on many quadruped rigs the shoulders hang from the neck, and a simulated chest on kinematic legs shakes
  the front. Blend the simulation in only for a hit (`StepHitOnlyBlend`: 0.07 s in, held to 0.55 s, 0.45 s out), switch
  off contacts between the driven bodies, and keep legs and pelvis at blend 0. Details: `ue-character-locomotion`
  `references/animals.md` §7.

## Done when

- The `PHYSCTL` line lists bodies on every limb (an arm limb with 0 bodies: the limb order is wrong).
- A hit knocks the head a visible 5-10 cm and it returns to within ~3 cm in under half a second.
- Feet stay planted; drawn legs match the animation to ~0.1 cm with Physics Control on.
- No limb goes through the body or a neighbour (check the overlap audit or stills).
- A filmed knock was looked at frame by frame.

## Traps

- **Limb order:** the spine listed first takes the head and arms.
- **Kinematic is not enough:** set the kinematic bodies' physics blend weight to 0.
- Some import paths create **no physics asset**, or one with no bodies on the legs. The editor's Python
  `create_physics_asset` uses the engine's 20 cm minimum bone size and cannot change it: on stock and scanned rigs it
  skips forearms (hands then sit ~17 cm off the animation). Use `scripts/physasset_create.cpp` and list its bodies.
- An impulse in the same frame the component is created hits a still-kinematic body and does nothing. Queue it.
- Bones read in the game tick are the pose from before that frame's physics blend: measure contacts (a foot reaching a
  ball) after the blend, or expect a frame's lag in the numbers.
- Named sets like `"LegLeft"` or `"WorldSpace_ArmLeft"` may not exist on every rig ("Set not found"). Use the name maps
  returned by the create call.
- A mesh spawned with collision off must get the `Ragdoll` profile and `QueryAndPhysics`. A `PhysicsOnly` setup with
  everything ignored can leave bodies flagged as simulating that never move.
- Use a full ragdoll only for falls. It is not a hit reaction.

## Scripts

| Script | What it does |
|---|---|
| `scripts/physctl_setup.cpp` | Sets Physics Control up on an animated skeletal mesh (firm, stiff or soft; limbs in the right order; legs and pelvis at blend 0; arms at 32); a hit helper that waits for simulation; an upper-body blend helper; the hit-only blend for animals. Compiles against UE 5.8 |
| `scripts/physasset_create.cpp` | Editor only: builds a physics asset at a 6 cm minimum bone size, drops jaw and thumb bodies, logs every body. Compiles against UE 5.8 |
