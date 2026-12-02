# Variety inside Unreal, without new files

Baked variants (`restyle_asset.py`) suit hero props and anything seen close. For many copies of one prop, or a whole
level's look, Unreal can vary things at runtime. Build these materials in Python from basic masters (as
`ue-characters-and-assets` describes), never from engine content.

| Technique | What it varies | How |
|---|---|---|
| **Per-instance tint** | Colour of each copy of a mesh | Instanced static meshes with Per Instance Custom Data (`NumCustomDataFloats`), read in the material with `PerInstanceCustomData` to pick a hue or tint; or a `PerInstanceRandom` node driving a hue shift |
| **Material instances** | Colour, roughness, wear amount per placed prop | One master with scalar/vector parameters; one instance per look; `MaterialInstanceDynamic` for changes in play |
| **World-aligned (triplanar) surfaces** | Surfaces on meshes without good UVs; continuous across pieces | `WorldAlignedTexture` / `WorldAlignedNormal` material functions with Material Maker or scanned maps; scale in world units |
| **Height and slope blends** | Moss, snow, dust, sand by world position | Blend by `VertexNormalWS.z` (top faces) and by world Z, masked by a noise texture. Put the layer in the master materials so one surface covers terrain, props and foliage alike (`snow_layer()` in `ue-game-tools/scripts/reference/environment/ue_import.py`). Clamp its roughness (snow >= ~0.78): photo snow goes mirror-like at grazing angles |
| **Vertex paint** | Wear, dirt, wet patches painted per placement | Mesh paint mode or vertex colours written by script; the material lerps by vertex colour channels |
| **Decals** | Stains, cracks, posters, graffiti, numbers | Deferred decals with project textures (images from The Met, SMK, Wikimedia etc. via `ue-asset-sources`) |
| **Post-process look** | The whole game's style: toon steps, outlines, colour grade, paper or print grain | A post-process material on a volume: cel steps on scene colour, edge detection on depth and normals for outlines, a LUT for grade |
| **Mesh variation** | Silhouette | PCG with several restyled variants of one prop and random scale/rotation within limits (`ue-procedural-generation`) |
| **Lighting** | Mood per area | Light colour and fog per zone: the cheapest way to make reused props read differently |

Outline (ink) post-process, what has worked:
- Run it after tonemapping, so line colour is not graded or exposed.
- Detect edges on scene depth and world normal together (SceneTexture lookups of SceneDepth and WorldNormal in a
  Custom node); depth alone misses creases, normals alone draw lines across every bevel.
- Normal maps on large surfaces (wood grain, floor boards) make the normal test draw specks: drop those normal maps
  or raise the normal threshold (around 0.6 for a dot-product test).
- Fade the lines with distance, or far detail turns into grey mush.
- Judge it moving, not in stills: thin lines on fine detail flicker.

Rules:
- A runtime tint never removes a logo or a recognisable library look: bake a new surface for anything seen close.
- Keep tints within the palette of the game's board; random hues over the full wheel look like a bug.
- Check per-instance variety from the play camera: at distance, value (light/dark) differences read, hue differences
  mostly do not.
