---
name: ue-asset-modifier
description: >-
  Make fetched or library assets look different and fit the game, by script: new colours, Material Maker surfaces on
  untextured or reused models, weathering (grime, moss, snow, dust, burnt, gilded), shape changes (squash, twist,
  taper), style passes (voxel, low-poly, toon outline), triangle budgets, real-world size, all baked into game-ready
  GLBs for Unreal Engine 5; plus whole families of variants from one model, preview pages to choose a look, AI
  retexturing (Meshy, paid), new people (Anny bodies, scripted MetaHuman variants) and in-engine variety. Use it
  whenever an asset is reused from a common library, arrives without colour (print models, scans), is the wrong size,
  style or budget for the game, when a game needs many variants of one prop, or when someone says games look the same,
  an asset looks generic, or a prop looks like a stock library piece. For a new game, plan its assets with
  ue-game-asset-plan first; it names the modification per asset.
---

# Asset modifier: one asset, many looks

Fetching a model is half the job. Stock libraries are easy to recognise: a chair, barrel or statue from a popular
pack reads as stock the moment a player sees it. This skill turns any fetched model into a different, game-ready
one: new surface, colour, wear, shape or style, at the right size and triangle budget, baked into plain textures that
import into Unreal with no special material.

## The tools

| Change | Tool |
|---|---|
| Recolour (hue, saturation, value, tint) | `scripts/restyle_asset.py --hue/--sat/--val/--tint` |
| A new surface on any model, UVs or not (stone, brick, wood, metal, tiles, skin, lava...) | Material Maker export + `restyle_asset.py --mm`; families of materials: `ue-tool-material-maker` |
| Wear and weather: grime in crevices, moss, snow or dust on top faces, burnt, gilded | `restyle_asset.py --weather` (+ `--ao`) |
| Shape: squat or tall, twisted, tapered | `restyle_asset.py --squash/--twist/--taper` |
| Style: voxel, faceted low-poly, toon outline | `restyle_asset.py --voxel/--lowpoly/--outline` |
| Size and budget: real height, millimetre prints, triangle cap | `restyle_asset.py --height/--scale/--max-tris` |
| A family of variants from one model + a comparison sheet | `scripts/make_variants.py recipes.json` |
| Look at many models or looks side by side before choosing | `scripts/look_preview.py` (Blender) |
| AI retexture: one model as jade, rusted iron, porcelain, folk toy... | `scripts/meshy_retexture.py` (**paid**, 10 credits a look; only with the user's yes) |
| Remesh a dense scan to clean quads before restyling | `ue-tool-instant-meshes` |
| Different people: ages and builds | `scripts/anny_bodies.py` (Anny) |
| Different faces, skin, height, hair | `scripts/metahuman_variants.py` (MetaHuman, if the project allows it) |
| Variety without new files: tint per instance, triplanar surfaces, decals, post-process looks | Unreal materials: [references/in-engine-variety.md](references/in-engine-variety.md) |

## restyle_asset.py at a glance

```bash
blender -b --factory-startup -P scripts/restyle_asset.py -- --in RawAssets/thingi/32962_95180.stl \
    --out Content-Source/props/castle_brick.glb --scale 0.001 --height 3 \
    --mm RawAssets/materialmaker/bricks__desert --max-tris 40000 --gpu
# RESTYLE_OK .../castle_brick.glb tris=40000 size=3.953m
```

It loads the model (GLB, glTF, OBJ, FBX, STL, PLY, .blend), joins it into one mesh at its real size, applies the shape
steps, unwraps one new UV set and bakes the look into three maps: albedo, metal-rough (glTF layout; R holds AO with
`--ao`) and a tangent-space normal map. When the topology changes (voxel, low-poly, a triangle cap) it bakes from the
untouched mesh onto the new one, so the original's colours and normal detail carry over. Output: one GLB with one
material and one UV set, plus the three PNGs beside it. All options are in the script's header;
recipes and traps are in [references/recipes-and-traps.md](references/recipes-and-traps.md).

## How to work

1. **Decide what the game needs to look different.** The game's `Docs/asset_plan.md` (`ue-game-asset-plan`) names
   the modification per asset and why. Write it per asset: "the market stalls: six colour families",
   "the statue: weathered bronze, not museum-clean", "the crates: 3 sizes, 2 woods, some burnt".
2. **Choose by preview.** Put the candidate looks on one page with `look_preview.py` (its styles show a look without
   baking), or bake a few with `make_variants.py --preview`. Judge them under the game's light colours, at the camera
   distance they will be seen from.
3. **Bake the chosen looks** with `restyle_asset.py` (or `make_variants.py` for many). Keep the recipe JSON in the
   game's `Tools/` so every variant can be rebuilt.
4. **Import** the GLBs (Interchange). Albedo is sRGB, the metal-rough and normal maps are linear; Unreal reads them from
   the GLB correctly. For the outline mesh, set `M_Outline` to Unlit and black.
5. **Ledger** each variant as derived from its source: same source URL, author and licence, plus the recipe. A variant
   of a CC BY model still needs the credit. A Meshy retexture is AI output: ledger it as such.
6. **Check in engine**, in game light, from the play camera, every variant beside its siblings: are they different
   enough to read as different things?

## Rules

1. **Never ship the library look for anything the camera dwells on.** A Poly Haven, Kenney or Quaternius piece seen
   close gets at least a recolour or a new surface; a hero prop gets a material, wear and a shape change.
2. **Variants must differ in silhouette or value, not only hue**: a crowd of props that only changes colour still reads
   as one prop. Combine a shape step with a look step.
3. **Size first.** Fix the real size (`--height`, `--scale 0.001` for print STLs) before judging anything.
4. **Keep the source untouched** in `RawAssets/`; variants go to the game's own folders with their recipe.
5. **Static props only.** The script refuses skinned meshes; restyle characters through their own pipeline
   (`ue-characters-and-assets`), MetaHuman's controls, or Meshy Retexture with the original UVs kept.
6. **Paid tools only with the user's yes**: state the looks and the credits first (`meshy_retexture.py --dry-run`
   prints both), then report what was spent.

## Done when

- [ ] Each variant is a GLB with one material, one UV set and three maps, at the size the plan says.
- [ ] The variants are reviewed side by side on a preview page and in engine light, and read as different things.
- [ ] Triangle counts are within the game's budget.
- [ ] Every variant has a ledger row (source, licence, recipe) and the recipe is saved in the game's `Tools/`.
- [ ] No logo, text or brand survived from the source onto any variant.

## Scripts

| Script | What it does |
|---|---|
| `scripts/restyle_asset.py` | Blender: one model to one baked, game-ready variant (size, shape, look, style, budget) |
| `scripts/make_variants.py` | A recipe JSON to a family of variants, plus a preview page of the original beside each |
| `scripts/look_preview.py` | Blender: a page of models spinning or still, each with a label, with optional preview looks (clay, toon, ink, holo, wire, low-poly, voxel, weathering, shape, Material Maker) |
| `scripts/meshy_retexture.py` | Meshy Retexture API: several AI looks for one model (paid; `--dry-run` shows prompts and credits) |
| `scripts/anny_bodies.py` | Anny: a cast of bodies across ages and builds, as OBJ with UVs |
| `scripts/metahuman_variants.py` + `run_metahuman_variants.sh` | Unreal editor, headless: new MetaHuman people from presets (face blends, skin, height, wardrobe) with line-up captures |

Setup: Blender 4.2+ (tested on 4.5) on the PATH; a GPU makes bakes faster (`--gpu`). Material Maker exports come from
`ue-tool-material-maker` (its `mm_variants.py` makes 8 looks of each of 18 example graphs; `mm_batch.sh` exports them
on a headless server). Anny needs Python 3.10 with PyTorch; MetaHuman needs Unreal 5.6+ with the MetaHumanCharacter
plugin.

## Reference files

- [references/recipes-and-traps.md](references/recipes-and-traps.md): ready recipes per kind of asset, every option,
  what goes wrong and how to fix it, importing into Unreal.
- [references/people.md](references/people.md): different people from Anny, MetaHuman, MakeHuman and CharMorph, and
  their licence limits.
- [references/in-engine-variety.md](references/in-engine-variety.md): variety inside Unreal without new files.
