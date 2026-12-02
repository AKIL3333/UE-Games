# Walkthrough: a character that takes a hit and recovers

Contents
1. A test scene that compares
2. Set it up
3. Throw something
4. Measure
5. Tune
6. Into the game

## 1. A test scene that compares

Spawn the same character three times, side by side, playing the same idle in the same phase:
1. animation only (the baseline);
2. Physics Control, firm;
3. Physics Control, soft.

Run the scene with a fixed step (`-UseFixedTimeStep -FPS=60`) and a fixed seed, so every run is the same.

## 2. Set it up

For columns 2 and 3, after the mesh is playing its animation:
```cpp
UPhysicsControlComponent* PCC = SetupPhysicsControl(Mesh, Column == 2 ? EPhysCtlPreset::Firm : EPhysCtlPreset::Soft);
```
`scripts/physctl_setup.cpp` holds the function. It:
- creates the component;
- builds the limbs;
- applies the preset's strengths;
- makes the legs and pelvis kinematic;
- turns off the arms' world-space controls.

## 3. Throw something

Fire the same throw at every column: a ball of a few kg on an arc that lands at the chest, then the head, a shoulder and a
hip, one every ~1.5 s. Compute the launch velocity from the flight time:
`V = (End - Start) / T - 0.5 * Gravity * T`.

Hit with the projectile's real collision, or with `ApplyHitImpulse` from the script (queued until the body simulates).

## 4. Measure

Every frame, for each column, log the head bone's distance from the baseline column's head (with the same offset
removed). Report:
- the peak offset per hit;
- the mean offset over the last 1.5 s of the run;
- the number of contacts per character (many contacts at very stiff settings mean jitter).

Sample at every frame. A peak lasts well under a quarter of a second and is easy to miss.

## 5. Tune

| Seen | Change |
|---|---|
| Barely moves; looks like plain animation | Lower the world-space strengths (toward soft) |
| Stays knocked out of pose | Raise them (toward firm); raise the parent-space angular strength |
| Jitters on contact | Lower the strengths; check that bodies do not overlap |
| Arms flail | Raise the arms' parent-space angular strength; keep their world-space controls off (or create the arm limbs with `bCreateWorldSpaceControls = false`) |
| Feet slide | Legs and pelvis kinematic |

## 6. Into the game

- Put the setup in the character's spawn code, and the hit helper in whatever applies damage or pushes.
- Pushes (a door, a crowd) work the same way as impulses, but smaller and spread over a few frames.
- Film one knock frame-exact (`ue-tool-frame-exact-filming`) and step through it. A reaction's shape is a judgement about
  motion that numbers alone do not settle.
