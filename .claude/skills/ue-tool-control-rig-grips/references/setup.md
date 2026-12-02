# Setup: Control Rig grips

Contents
1. Engine plugins and modules
2. The character: skeleton, fingertip bones, mesh quality
3. Building rigs by script (editor Python)
4. Runtime wiring in C++
5. Verify the setup
6. Setup problems and their fixes

## 1. Engine plugins and modules

`.uproject`:
```json
{ "Name": "ControlRig", "Enabled": true },
{ "Name": "FullBodyIK", "Enabled": true },
{ "Name": "PythonScriptPlugin", "Enabled": true },
{ "Name": "EditorScriptingUtilities", "Enabled": true }
```
`Build.cs`: `PublicDependencyModuleNames.AddRange(new string[] { ..., "ControlRig", "RigVM" });`. For the direct solver
with no rig asset, add only `"PBIK"` ([pbik-direct.md](pbik-direct.md)).

Build once after enabling them.

## 2. The character

- **A skeleton with three bones per finger** (thumb and four fingers). MPFB/MakeHuman's `game_engine` skeleton, the UE
  mannequin and most scanned-avatar rigs qualify.
- **Fingertip bones.** Add one non-deforming end bone per finger at the distal bone's tail, 1 cm long, pointing the same
  way. The IK then aims the finger pad, not the last joint:
  ```bash
  blender -b character.blend -P scripts/add_fingertip_bones.py -- r 1.0 character_tips.blend
  ```
  Edit `FINGERS` and `NAME` in the script for other bone names. Export and re-import the character afterwards.
- **Measure the fingers' real thickness:** `blender -b -P scripts/measure_radii.py -- character.glb radii.txt` (each finger
  segment, the palm, the arms, the torso's depth and width, in cm). The game reads it at start-up.
- **Know the bend axes before anything else.** Fingers bend about different local axes on different rigs:
  - local X, negative, on MPFB `game_engine`;
  - local -Z on 3ds Max `Bip01` rigs.

  Measure them: [grip-design.md](grip-design.md) §1.
- **Close-up quality:**
  - Two subdivision levels on the body when hands fill the frame (one level leaves faceted finger outlines).
  - Import skin colour maps uncompressed (`TC_EDITOR_ICON`) and never streamed. BC1's 4×4 blocks show as squares on a
    palm that covers a few hundred pixels.
  - `r.MotionBlurQuality 0` for close-ups.

## 3. Building rigs by script (editor Python)

Run `scripts/build_grip_rigs.py` headless in the editor, either:
- `UnrealEditor-Cmd <Game>.uproject -run=pythonscript -script=<abs path>`; or
- your project's editor-Python runner.

Point it at the mesh with environment variables:
```bash
GRIP_SKM=/Game/Characters/Hero/Hero GRIP_RIG_DIR=/Game/Characters/Hero/Rigs <run the script>
```

What the script does, and why each step is there:
1. `unreal.ControlRigBlueprintFactory.create_control_rig_from_skeletal_mesh_or_skeleton(mesh)` makes the rig. Controls
   are added with the hierarchy controller (`EULER_TRANSFORM` controls).
2. **A rig made by script has an empty graph.** It adds `/Script/ControlRig.RigUnit_BeginExecution` itself.
3. PBIK nodes come from `add_unit_node_from_struct_path("/Script/PBIK.RigUnit_PBIK", "Execute", pos, name)`.
   - Their defaults are set from a filled struct with `set_unit_node_defaults(node, unit.export_text())`. Struct fields
     can only be set through `set_editor_property`.
   - **It sets the Root pin explicitly** with `set_pin_default_value("<node>.Root", "pelvis", True)`. Without that the
     node logs "root bone not set" and does nothing.
4. The exec pins are linked in order: begin, body, then each finger.
5. It finishes with `recompile_vm()`, then `unreal.BlueprintEditorLibrary.compile_blueprint(bp)`, then a save.

Edit in the script: the bone names (`pelvis`, `hand_r`, `spine_0x`, `<finger>_0x_r`), the limits per finger, and which
fingers get a solve.

## 4. Runtime wiring in C++

```cpp
// two copies of the character: a hidden one plays the animation (rig input), the visible one shows the rig output
Src->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
Src->GetOwner()->SetActorHiddenInGame(true);
Visible->Stop();                                  // the rig component installs its own anim instance on the output mesh

UControlRigComponent* CR = NewObject<UControlRigComponent>(Owner, TEXT("GripRig"));
CR->SetControlRigClass(LoadClass<UControlRig>(nullptr, TEXT("/Game/.../Rigs/CR_GripB.CR_GripB_C")));
CR->RegisterComponent(); Owner->AddInstanceComponent(CR);
CR->AddMappedCompleteSkeletalMesh(Src, EControlRigComponentMapDirection::Input);
CR->AddMappedCompleteSkeletalMesh(Visible, EControlRigComponentMapDirection::Output);
CR->Initialize();

// every frame, in this order: targets first, then the weight (0 by default in the rig) eased in
CR->SetControlTransform(TEXT("pole_ctl"), FTransform(ArmPole(HandTargetWorld.GetLocation(), Dt)), EControlRigComponentSpace::WorldSpace);
CR->SetControlTransform(TEXT("hand_ctl"), HandTargetWorld, EControlRigComponentSpace::WorldSpace);
FTransform Lc[3]; Hand.Locals(Finger, Angles, Lc);           // GripHand: the closed-until-touching pose, as local transforms
CR->SetControlTransform(TEXT("index_01_r_fk"), Lc[0], EControlRigComponentSpace::RigSpace);   // one FK control per finger bone
CR->SetControlFloat(TEXT("rig_weight"), FMath::SmoothStep(0.05f, 0.45f, T));
```

- One component cannot be both the input and the output.
- Keep the output mesh ticking, and add no manual tick prerequisites between the two meshes: that makes a loop.
- `scripts/GripScene.cpp` is a complete working scene: the reach path, the grip frame, wrap targets and measurements.

## 5. Verify the setup

1. The build script prints `GRIPRIG CR_GripB compiled and saved` and a `root=` line for each PBIK node, with no
   `root bone not set`.
2. In a test scene, log the solved hand position against its target every 20 frames. The first frame can be far off. After
   a second it should sit within a few millimetres.
3. Move one finger target 2 cm toward the palm and check, in a still, that the finger bends toward the palm and does not
   twist. If it twists, the bend axis in the limits is wrong.

## 6. Setup problems and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| "root bone not set"; the rig does nothing | Root pin not set explicitly | `set_pin_default_value("<node>.Root", ...)` |
| The rig compiles but no node runs | No begin-execution node in a script-made rig | Add `RigUnit_BeginExecution` and link the exec chain |
| The output mesh does not move | The output mesh plays its own animation after the rig writes | `Stop()` it; keep it ticking |
| Fingers aim where the hand was asked to be, not where it is | Controls parented to the hand bone | Hand-local controls × a Get of the hand bone inside the graph |
| The rig broke after a re-import | Rigs bind to the mesh asset | Rebuild by script after every re-import |
| Fingers twist instead of bending | Wrong bend axis in the limits | Measure the axis ([grip-design.md](grip-design.md) §1) |
