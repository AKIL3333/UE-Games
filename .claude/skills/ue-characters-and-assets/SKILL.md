---
name: ue-characters-and-assets
description: >-
  How to make premium characters and assets for Unreal Engine 5.8 games, following this
  workflow: realistic humans from the preferred sources (MetaHuman where allowed, MakeHuman and Anny bodies; Microsoft
  Rocketbox scans as the fallback) re-dressed, repainted, rigged and animated by our own scripts; animals with procedural
  gaits; CC0 scans and Blender-built kits; materials from materials.json; Meshy or Tripo only
  where the user chose them. Covers casting, bodies, clothes, hair, faces, rigs, clips, hands and held props, creatures,
  props, buildings, vehicles, terrain, textures, materials, sourcing, licences and ledgers, the asset brief, GLB export
  and every check before import. Use it whenever you plan, brief, build, fix or review a character, creature, costume,
  prop, vehicle, set or kit for one of these games, and whenever the user says a character or asset looks fake,
  plastic, doll-like, like a mannequin, blobby, origami, low effort or "really bad", even if they never say "asset".
  For faults seen in a filmed take, use ue-visual-quality as well. For a new game, plan its assets with
  ue-game-asset-plan first.
---

# Characters and assets for our Unreal games

This is how we make the things a player looks at: people, creatures, props, buildings, vehicles, terrain and the
materials on them. Where the project's own CLAUDE.md, brief or build rules disagree with this skill, they win: a brief
that bans AI-generated models, or a build box that bans a source, overrides the catalogue below. Its partner skill,
`ue-visual-quality`, covers filming, scanning and fixing what a take shows.

Why it matters: every asset rule below came from a fault seen on screen: plastic dolls, origami sheets, a crowd of
plain mannequins, a lead that looks low-effort. Aim for premium on the first showing, built from sources whose
licences allow AI training.

## The bar

- **People are realistic humans with real faces and a face rig, from the preferred sources first**: MetaHuman where
  the project allows it, otherwise MakeHuman bodies (Anny for age and build) dressed from MakeHuman community assets.
  Microsoft Rocketbox scans (MIT) are the fallback: background people and crowds, or a part no preferred source can
  cast, always re-dressed and repainted. Never primitives, toy or SDF figures.
  AI-generated humans (Tripo, Meshy) are allowed after these: check the face in a lit close portrait first, since a
  generated face has fewer pixels and no face rig.
- **A face shown large must pass a beauty test beside the reference**, not merely "not uncanny".
- **Never reuse a hero's face from an earlier game: make every hero face new.** A MetaHuman is a blend of two presets
  or more (`ue-asset-modifier` `metahuman_variants.py`), never a preset as shipped; a MakeHuman or Anny face comes from
  its own settings; Rocketbox's fixed faces stay in crowds and the background. Write each face's recipe (presets and
  weights, or settings) in the asset plan's Notes. Child scans may be reused.
- **Never build the world from code-made boxes and ellipsoids**, even under a deadline. Use CC0 scans where they exist,
  and model the rest in Blender at real sizes with bevels, wear and baked AO.
- **Match the reference board.** A board the user shares is the target for shapes, palette and proportions; AI-made
  boards are reference only, and we never recreate an existing game's characters or look.
- **Licences must allow AI training** (CC0, MIT, Apache-2.0, OFL, CC BY 4.0, project-authored). No Fab, Quixel,
  Marketplace, Mixamo, Adobe, Sketchfab standard, "free for games" or NC, no engine assets, nothing carrying a
  do-not-train mark. Read the licence on the source page and ledger every file.
- **Budgets:** about 60k triangles per hero object, 5k per small prop, textures 2k at most. Static scans drawn as
  Nanite (heavy trees and plants) are exempt from the triangle cap; skinned and moving meshes keep it.

## The pipeline for any asset

1. **Spec it from the plan and the board.** `Tools/plan.py` holds every size, placement and the cast, and writes
   `plan.json` for the builders and a header for C++, so art and code cannot disagree. For each asset write down: real
   dimensions, the lens distance it is seen at (title close-up or 40 m chase), its triangle budget, its slots, and which
   board frame it must match.
2. **Source it.** Take the source and modification from the game's asset plan (`ue-game-asset-plan`,
   `Docs/asset_plan.md`), which chooses from the catalogue (table below) for this game's style, era, camera and cast;
   read the licence wording on the page, download into
   `RawAssets/<source>/<asset>/` untouched, and ledger it. Details: [sourcing-and-licences.md](references/sourcing-and-licences.md).
3. **Build it by script.** Blender Python for meshes, rigs and clips; numpy for textures painted in 3D; everything made
   by a script is also exported as a real file and ledgered as Project-Authored. Follow the asset brief (frames, units,
   GLB rules, `materials.json`). Details: [kits-and-export.md](references/kits-and-export.md).
4. **Look at it yourself before reporting.** Review renders under the game's own key and fill colours: contact sheets,
   a lit close portrait for every face, a silhouette and a front-lit render for hooded or robed figures, all six sides
   of a vehicle, the dressed set from the play lens, every part shown. A builder never reports from numbers alone.
5. **Measure it.** Parse every GLB (UVs, colours, scale, pivots, joint names), run the geometry checks on every kit
   (overlapping faces, floating parts, face normals), and measure characters on the skinned mesh in every clip against
   their own body and the props they touch. Details per kind in the references.
6. **Import and judge it in engine light at the film's framings.** Materials are built in Python from basic masters,
   one instance per slot from `materials.json`; tune slots that look wrong through an overrides table, never by
   guessing on a still lit differently from play.
7. **Lead by the board.** Open the key render, list numbered faults against the reference, send a second pass. Builders
   keep `Docs/handoff/<package>.md` so a dropped session resumes from disk.

| Need | Source | Read |
|---|---|---|
| Humans | Preferred: MetaHuman (where allowed), MakeHuman + Anny bodies, 100STYLE motion. Fallback: Microsoft Rocketbox avatars and mocap clips (MIT) | [characters-humans.md](references/characters-humans.md), [characters-motion-and-fit.md](references/characters-motion-and-fit.md) |
| Animals | Preferred: Smithsonian and Sketchfab CC0 natural-history scans. Fallback: Rocketbox animals (MIT; no animations) | [creatures-and-stylised.md](references/creatures-and-stylised.md) |
| Surfaces | Preferred: Material Maker variants. Fallback: ambientCG, Poly Haven textures (CC0) | [environment-and-props.md](references/environment-and-props.md) |
| Models, skies | Preferred: the pools in `ue-asset-sources` (scans, museum and Smithsonian pieces, BlenderKit CC0; ESA/ESO skies). Fallback: Poly Haven models and HDRIs (CC0), decimated | [environment-and-props.md](references/environment-and-props.md) |
| Simple props, UI bits | Preferred: Google Scanned Objects, Khronos samples, BlenderKit CC0. Fallback: Kenney, CC0 items on OpenGameArt (read each item) | [sourcing-and-licences.md](references/sourcing-and-licences.md) |
| Anything else | Authored by script in Blender or numpy | [environment-and-props.md](references/environment-and-props.md) |
| Hero pieces or a cast the user chose to generate | Tripo or Meshy, paid, only with the user's yes per asset, and never where the brief or the build box bans AI-generated models | [creatures-and-stylised.md](references/creatures-and-stylised.md), [sourcing-and-licences.md](references/sourcing-and-licences.md) |

The full catalogue of open sources (museum and Smithsonian scans, Google Scanned Objects, Thingiverse prints, BlenderKit
CC0, Khronos samples, image archives, sound, music, voice), with fetch scripts and which to prefer, is
the `ue-asset-sources` skill. To give a fetched or library asset a new surface, colour, wear, shape or style, baked into
a game-ready GLB, use the `ue-asset-modifier` skill. This skill's licence rules and the project's casting rules still
apply to both.

## The pipeline for a human character

Each step has its rules in [characters-humans.md](references/characters-humans.md) and
[characters-motion-and-fit.md](references/characters-motion-and-fit.md).

**By source.** A MetaHuman is made, dressed and rigged in the editor (`ue-asset-modifier` people.md §2): steps 1, 6
(its hands), 7, 8 and 10 apply. MakeHuman and Anny bodies (people.md §1) and Rocketbox scans go through every step;
the Biped notes in step 6 are Rocketbox's.

1. **Cast** by age, build and face for the part (a Rocketbox face can go on another avatar's body). Make the face new
   for this game (a MetaHuman blend, a MakeHuman or Anny face from its own settings), then render a lit portrait
   beside the board before going further.
2. **Prepare the body**: scale to the plan's height, quads plus one subdivision for round silhouettes, eyes back on
   their radius, slots `<tag>_Head`, `_Eyes`, `_Mouth`, `_Body`, `_Skin`.
3. **Dress it**: keep the scan's real clothes, or swap to a body already wearing the right garment, or author one
   garment and delete the clothed body under it. Never paint skin over clothes.
4. **Paint it in 3D**: start from the scan's own maps, give the character a story, paint out logos and prints in
   colour, normal and roughness, paint details per texel by position.
5. **Hair as cards** on a hair-coloured scalp; costume pieces as closed solids in layer order.
6. **Rig**: Rocketbox: keep the Biped whole with face bones, rename without spaces, re-link thighs and clavicles, re-pivot the lids.
   Every character whose hands are seen holding or gesturing gets Rigify's proxy weights on its own skeleton
   (`ue-tool-rigify` `rigify_to_skeleton.py`), then its grips are measured on it (`ue-tool-control-rig-grips`). A
   MetaHuman keeps its own skinning and goes straight to the grips; Rigify only if its hands fail there.
7. **Animate**: clips authored as targets through springs, or mocap retargeted for locomotion (100STYLE first, Rocketbox clips as the fallback), each pace capped at its clip's own speed, with the drawn-feet layer
   and root motion sources from `ue-character-locomotion`; hands that hold
   things by `ue-tool-control-rig-grips` after the springs; faces that blink, look and speak.
8. **Fit and contact checks** on the skinned mesh in every clip, against the real neighbouring kits.
9. **Export and validate** one skinned mesh per character; fail on any UV, slot, joint or clip fault.
10. **In Unreal**: skin material per character, a code-only anim instance, look-at, never a frozen pose, and review in
    Unreal close-ups at the film's framings.

## Before an asset is called done

- [ ] It matches the board: shape, proportion, palette, and it reads at the distance the lens sees it.
- [ ] Every file is ledgered with its real licence wording, and nothing carries a do-not-train mark.
- [ ] GLB parsed: TEXCOORD_0 varies and there is no TEXCOORD_1, COLOR_0 is the real layer, the scale and every node's
      pivot are right, joint names have no spaces, clips are all present with the right lengths.
- [ ] `scripts/blender/check_overlap.py` (no faces fighting in one plane), `check_floating.py` (nothing hangs in
      air), `probe_normals.py` (floors face up) and `scripts/glbcheck.py` are clean on the kit.
- [ ] Reviewed in Blender from every side the game shows (behind, below, from above for hair), with every part shown.
- [ ] Characters: lit portrait passes the beauty test; hands and held props read in close crops; every clip measured on
      the skinned mesh against the body and props; no frozen pose after a one-shot.
- [ ] In engine: materials compile, no `Default Material will be used in game` in the log, slots look right in game
      light at the film's framings, and it sits on, not in or above, what it stands on.
- [ ] Within budget: triangles, texture size, and LODs forced where code poses the mesh.

## Principles that keep coming back

- **Start from something real.** A scan, a photograph-based surface, real dimensions. Code-made approximations read as
  fake at once, however well lit.
- **Measure, then judge by eye from the lens that plays.** A check that tests a stand-in (a bone point, a bounding box,
  a rest pose, a hidden part) passes while the drawn mesh is wrong. Penetration nobody can see is not a fault; a pose
  or shape that does not read is.
- **Author a thing in the state it is seen in.** A prop in the pose it is carried, a hand closed round its prop, a
  garment fitted to the posed body, a vehicle built to depart, a waiting figure in a pose made for rest.
- **Paint, don't stack.** Vests, pads, badges and seams are painted per texel into the garment; shells pushed off a body
  fold into flaps and float off bent joints.
- **Everything placed is placed from what it belongs to**, never from hand-typed coordinates: a cup from its guest's
  chair, a lamp from its parapet's centre line, a post from its wall run's end.
- **One script, one source.** Every generated file has the script that made it, kit data is regenerated with the kit,
  and the build refuses stale headers.
- **Copied tools carry the old game.** Read every script you copy for the other game's names, folders, masters and
  import settings before running it.

## Scripts

[scripts/README.md](scripts/README.md) lists the tools this skill ships and how to run each: the GLB check before import,
the Blender kit checks (overlap, floating parts, facing, what is in a box), lit portraits with a pixel probe, the ground
height grid, the path and footprint audits, kit data to a C++ header, hair bleed, portrait textures, the do-not-train flag
scan, the editor material check, and a shipped game's whole `build_assets.py` as a reference.

## Reference files

- [references/sourcing-and-licences.md](references/sourcing-and-licences.md): the catalogue, licence rules, the
  ledger, do-not-train marks, and the rules for Meshy and Tripo.
- [references/kits-and-export.md](references/kits-and-export.md): the plan, the asset brief, kit contracts, Blender
  scripting traps, GLB export and validation, `materials.json`, review renders.
- [references/environment-and-props.md](references/environment-and-props.md): props, buildings, vehicles, terrain,
  skies, signs, generated textures and engine materials.
- [references/characters-humans.md](references/characters-humans.md): casting, body, clothes, painting, hair, faces,
  skin, rig.
- [references/characters-motion-and-fit.md](references/characters-motion-and-fit.md): clips, mocap, hands and held
  props, fit and contact checks, export, the anim instance.
- [references/creatures-and-stylised.md](references/creatures-and-stylised.md): animals, generated creatures and
  characters, non-human enemies from scans, toon, voxel and clay styles.

Tools that upgrade these assets (Control Rig hand grips, Rigify with proxy weights for generated characters,
CoACD collision for hollow props, Instant Meshes remeshing, Material Maker surfaces, Surge XT sounds) each have a
`ue-tool-*` skill, indexed by `ue-game-tools` where it is installed. Use the ones you have; not every install ships all
of them.
