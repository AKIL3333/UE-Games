# Different people

Humans are where stock assets show most: a few scanned bodies and faces are easy to recognise. The project's casting rules come first
(`ue-characters-and-assets`: which sources are allowed, never reusing a face); within them, these tools make people who
differ in age, build, face and skin.

Contents
1. Anny: bodies of every age and build
2. MetaHuman: new faces from presets, by script
3. MakeHuman, CharMorph, 100Avatars
4. Proportions by bone scale
5. Mixing within one library

## 1. Anny: bodies of every age and build

Anny (NAVER LABS) is one parametric body model from newborn to old age, with phenotype sliders for gender, age,
weight, muscle, height and proportions. Code Apache-2.0, data from CC0 MakeHuman assets.

- Install: Python 3.10 (3.11 did not work with the available PyTorch build), `pip install torch numpy`, then the `anny`
  package from its GitHub repository.
- `python scripts/anny_bodies.py out/` writes one OBJ per person (metres, Z-up, feet at 0, UVs) and `anny_report.json`
  with each height and phenotype. Edit `SETS` in the script for the cast.
- Age anchors: -1/3 newborn, 0 baby, 1/3 child, 2/3 young adult, 1 old. Gender 0 male, 1 female; 0.5 reads
  androgynous. Heights come out right only with these anchors (a "young adult" at age 0.5 is a teenager).
- **Only the default `anny` topology.** The `smplx` topology downloads non-commercial data; the script replaces the
  download function with a refusal.
- The output is a bare base mesh: dress, paint, give it hair and rig it (`ue-characters-and-assets`,
  `ue-tool-rigify`, keeping a game skeleton it already has; hands that hold things on camera then take
  `ue-tool-control-rig-grips`). Best use: crowds and casts where body variety matters (children, elders, heavy and slight people)
  that a scanned library does not cover.
- **MakeHuman bodies in Blender come from MPFB**, installed with MakeHuman's CC0 system assets by `install_tools.sh`.
  Run MPFB scripts with `BLENDER_USER_RESOURCES=$TOOLS_DIR/blender_user` and without `--factory-startup` (it turns
  extensions off): `ue-game-setup`.

## 2. MetaHuman: new faces from presets, by script

Allowed only where the project's rules allow it. Epic's Unreal Engine EULA terms of 29 October 2026 removed the bans
on AI use of UE output and MetaHumans; some projects still ban all engine content. The Epic account must have accepted
the current EULA. Never reuse a face across games: every hero is a new blend, never a preset as shipped. Write its
presets and blend weights in the asset plan's Notes.

`scripts/metahuman_variants.py`, run by `scripts/run_metahuman_variants.sh <project.uproject>` in the full editor
(offscreen, no window), does:

1. Duplicates presets from `/MetaHumanCharacter/Optional/Presets/` (29 in UE 5.8) into `/Game/MH`.
2. Makes new people from one preset: blends its 1,397 face coefficients with another preset's
   (`get/set_face_model_coefficients`, `commit_face_state`), sets skin tone (`u`, `v`), freckles and texture indices
   (`commit_skin_settings`), and height through a body constraint (`set_body_constraints`, `commit_body_state`).
3. Adds hair, eyebrows, beard and a garment with a shirt colour from the plugin's wardrobe (38 hair, 16 beards,
   18 eyebrows, a default garment). The wardrobe has one modern garment: a period or genre costume needs clothes from
   elsewhere (a fitted mesh on the MetaHuman's body), so plan that before choosing MetaHuman for a period cast.
4. Spawns them in a lit line-up and captures full-body and head PNGs with a SceneCapture2D, then quits.

It never replaces an existing `/Game/MH/<name>`: it stops with a message. Set `MH_OVERWRITE=1` only to re-run over
its own earlier outputs.

Traps:
- The editor quits right after a startup script unless the script calls
  `unreal.EditorPythonScripting.set_keep_python_script_alive(True)`; the script does, and turns it off at the end.
- Spawning and capturing pump editor ticks themselves: the tick callback guards against re-entry.
- `unreal.Rotator(a, b, c)` positional order is roll, pitch, yaw: use keywords.
- In a headless preview, hair and garments may not show (the log says "Failed to find parameters for item"); check
  them in the MetaHuman Creator UI.
- The editor can hang after "Exiting"; kill only its own PID after checking the command line.
- The first run compiles shaders before anything happens: a quiet editor is not a hung one.

Variety per character: face blend partner and weight (0.3-0.6 gives a new person who still looks natural), skin u/v,
freckles, height (150-195 cm), hair and brows, beard, garment colour. Review every new face in a lit close portrait
before casting it.

- **Hands that hold things:** a MetaHuman keeps its own skinning (its weights and finger bones are made for its
  body; its face has its own rig). Put it on the grips bench as it is (`ue-tool-control-rig-grips`), and send it
  through `ue-tool-rigify` only if its hands fail there. Write which way it went in the notes.

## 3. MakeHuman, CharMorph, 100Avatars

- **MakeHuman** (CC0 core assets; community assets CC0 or CC BY per item): parametric bodies with clothes, hair and
  skins. Read each community item's licence: packs labelled "CC BY" also contain AGPL, non-commercial and
  unversioned items. Filter by each item's own licence line before installing into MPFB, and keep the list of what
  passed with the game's ledger.
- **CharMorph** (Blender add-on, GPL code): use the Antonia (CC BY 3.0) and Reom (CC BY) bases with credit; avoid the
  MB-Lab base (AGPL). A CC0 "Vitruvian" base exists only on a third-party mirror: skip it.
- **100Avatars** (Polygonal Mind): stylised low-poly avatars; read the repository's licence file.

## 4. Proportions by bone scale

One body can read as a different kind of character by scaling pose bones before export: heroic (longer legs, broader
chest, smaller head), chibi (head up to ~1.6x, short limbs), lanky, squat, caricature (big hands and head). Scale
bones, not the mesh, so the rig and clips still work. Then re-check everything that depends on lengths: foot lock
and stride (shorter legs need a shorter stride or the feet slide), hand reach to held props, and collisions with
furniture. Keep a game's cast to one proportion scheme so they read as one world.

## 5. Mixing within one library

When the project fixes the library (for example scanned Rocketbox people), variety still comes from: a face from one
avatar on another's body, repainting clothes in 3D, hair cards, height and build within the rig's limits, and per-
character skin materials. `ue-characters-and-assets` has the steps.
