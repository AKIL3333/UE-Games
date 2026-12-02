# Setup: Physics Control

Contents
1. Plugin and modules
2. The physics asset
3. Collision on the skeletal mesh
4. Bone names per rig
5. Verify
6. Setup problems and their fixes

## 1. Plugin and modules

- `.uproject`: `{ "Name": "PhysicsControl", "Enabled": true }` (it lives under `Engine/Plugins/Animation`).
- `Build.cs`: `"PhysicsControl", "PhysicsCore"`.
- Includes: `PhysicsControlComponent.h`, `PhysicsControlData.h`, `PhysicsControlLimbData.h`.

## 2. The physics asset

The controls drive physics bodies, so every bone you name as a limb start needs bodies on its chain.

- Character from the engine's mannequin or a well-made rig: its physics asset usually has bodies on the spine, head, arms
  and legs.
- Imported characters (FBX, glTF): do not trust the importer's "create physics asset" flag. Some import paths make none.
  Create it after import with `scripts/physasset_create.cpp` (`CreateCharacterPhysicsAsset(Mesh, "/Game/Chars/Hero_PA")`):
  the engine's builder at a **6 cm** minimum bone size, jaw and thumb bodies dropped, every body logged. A stock-mocap
  human came out at 22 bodies. The editor's Python call (`SkeletalMeshEditorSubsystem.create_physics_asset`) uses the
  engine's 20 cm default and cannot change it or list bodies: it skipped the forearms of stock rigs, and the hands sat
  ~17 cm off the animation. Then open the asset, or read the `PHYSASSET` line. Auto-generated assets on some scanned-avatar rigs get bodies on the
  trunk and arms only, and **none on the legs**. Add them, or keep the legs out of the limbs (they are kinematic anyway).
- Bodies should be capsules roughly the limb's thickness. Very small or overlapping bodies jitter.

## 3. Collision on the skeletal mesh

```cpp
Mesh->SetCollisionProfileName(TEXT("Ragdoll"));
Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
// then ignore the channels you do not want bodies to hit (e.g. the character's own capsule channel)
```

If the bodies still do not exist (a mesh created with collision off), call `Mesh->RecreatePhysicsState()`.

## 4. Bone names per rig

The limb start bones in `scripts/physctl_setup.cpp` are UE mannequin / MPFB names. Map them for your rig:

| Limb | UE mannequin / MPFB | 3ds Max Bip01 style |
|---|---|---|
| Spine (include parent) | `spine_01` | `bip01-spine` (or `Bip01 Spine`) |
| Head | `neck_01` | `bip01-neck` |
| Arms | `clavicle_l`, `clavicle_r` | `bip01-l-clavicle`, `bip01-r-clavicle` |
| Legs | `thigh_l`, `thigh_r` | `bip01-l-thigh`, `bip01-r-thigh` |

Check the names on the actual skeleton. They are case- and separator-sensitive.

## 5. Verify

1. After `SetupPhysicsControl`, log the counts in the returned name maps (world-space controls, parent-space controls,
   body modifiers) and the body names. Every limb should appear.
2. Wait a few frames, then check `Mesh->IsSimulatingPhysics(<chest bone>)` is true.
3. Fire one impulse at the chest. The head's distance from an animation-only copy should rise a visible 5-10 cm and fall
   back within ~3 cm in under half a second (firm preset).

## 6. Setup problems and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| The create call succeeds but nothing reacts | No bodies on those bones | Create or fix the physics asset (§2) |
| Bodies flagged simulating, but velocity stays 0 | Collision set to `PhysicsOnly` with everything ignored | `Ragdoll` profile + `QueryAndPhysics`, then ignore channels one by one |
| "Set not found" warnings | Named sets differ by rig | Use the name maps returned by the create call |
| The first hit does nothing | The impulse landed while the body was still kinematic | Queue hits until the body simulates |
| Characters slide or sink | Legs simulated | Legs and pelvis kinematic |
| Arm limbs have 0 bodies; the spine has all of them | The spine listed first | List arms, head and legs before the spine |
| Drawn legs or paws drift off where the animation put them | Kinematic bodies left at physics blend weight 1 | `SetBodyModifiersPhysicsBlendWeight(legs and pelvis, 0)` |
| Hands far off the animation under Physics Control | No forearm bodies (20 cm minimum bone size) | `physasset_create.cpp` at 6 cm |
| An animal's front shakes all the time | Simulated chest and neck jointed to kinematic legs | Hit-only blending (`StepHitOnlyBlend`) |
