---
name: ue-tool-instant-meshes
description: >-
  Clean low-poly remeshing of heavy meshes for Unreal Engine 5 with Instant Meshes (field-aligned quad remesher, BSD-3),
  plus baking the original's colour (and normals) onto the new mesh in Blender. Setup, a walkthrough, settings, traps
  and a bake script included. Use it when a generated model (1 M+ triangles), a photogrammetry scan or a dense library
  asset is far over its triangle budget, especially if it is seen close or deforms, and whenever someone says a model
  is too heavy, kills the frame rate, or decimates into mush.
---

# Instant Meshes: remesh heavy models

## What it fixes

Generated and scanned models often arrive with millions of triangles. Decimating them leaves messy, uneven triangles
that shade badly, deform badly and keep detail where it is not needed. Instant Meshes rebuilds the surface as even,
flowing quads at the face count you ask for. A bake then puts the original's colour (and normal detail) back
onto the light mesh.

**Target:** the face count within budget; the baked result matches the original side by side under the game's light;
no holes or collapsed thin parts.

## Use it, skip it

| Use | Skip |
|---|---|
| 1 M+ generated models, scans (museum CC0 scans included), dense library assets over the budget | Meshes already under budget, or with good topology |
| Anything seen close, or that deforms (clean quads skin and shade better) | Props only ever seen far away (decimate is enough) |

## Quick start

```bash
"$INSTANT_MESHES" -o low.obj -f 11000 -d -S 2 high.obj   # pure quads, about 4x -f faces (~45 k); -d deterministic, -S 2 smoothing
blender -b --factory-startup -P scripts/bake_colour.py -- high.obj low.obj out/ 2048 0.05
#   writes out/low_baked.png (colour) and out/low_baked.obj (with UVs)
```
Setup: [references/setup.md](references/setup.md). Step by step: [references/walkthrough.md](references/walkthrough.md).

## Settings

| Setting | Effect | Start at |
|---|---|---|
| `-f <faces>` | target face count, before the pure-quad split | a quarter of the budget (the output has about 4x `-f` faces) |
| `-D` | quad-dominant output (mostly quads, a few triangles and pentagons); the count then lands near `-f` | off for anything that deforms or is seen close; on when an exact count matters more |
| `-d` | deterministic: the same output every run | always |
| `-S <n>` | smoothing iterations of the field | 2 |
| bake `ray` (m) | how far the bake searches for the high surface | 2-5 % of the object's size |
| bake size | texture resolution | 2048 for hero, 1024 for the rest |

## Done when

- Faces within budget.
- The baked colour matches the original side by side, in a lit still under the game's light.
- No holes or flipped areas where thin parts (straps, fingers, leaves) were.

## Traps

- **`-f` is not the output count.** In the default pure-quad mode each face is split into four, so the result has
  about 4x as many faces as `-f`. Pass a quarter of the budget, or use `-D` (quad-dominant: near `-f`, but with some
  triangles and pentagons). Always count the faces of the output. On scans made of many pieces the ratio varies
  more (asked for 20,000, got 69,473): test and adjust.
- **Scans made of separate patches tear** along the patch borders. Weld vertices within ~2 mm (Merge by Distance)
  before remeshing.
- **A texture that is not found bakes magenta, silently.** Blender's OBJ export can write a relative texture path even
  with the absolute option: keep the texture next to the OBJ. `bake_colour.py` stops when a texture is missing and
  when the bake comes out magenta. Look at the baked texture anyway.
- **Unreal keeps the old texture after a re-bake** when the import skips existing assets, and it refuses to delete
  one a material still uses. Import each bake under a name built from its file hash, so a new bake is a new asset.
- Very small UV islands can keep pale texels: raise the island margin or bake larger.
- Thin parts collapse at low face counts. Raise `-f`, or remesh those parts separately and join them.
- **Thin open shells tear** (a bell flare, a cloth, a leaf, a shell scan with no back). Give them thickness first
  (Solidify, a few cm) and voxel-remesh them closed, then run Instant Meshes.
- **Check the size before anything else.** Scans are often in millimetres, so they come in 100-1000x too small, and
  some OBJ importers apply their own unit scale. Measure the dimensions, scale to metres, and re-export (glb keeps the
  scale reliably) before remeshing and baking.
- Bake ray distance: too small leaves black islands; too large picks up the wrong surface across gaps.
- Keep scale and orientation identical between the remesh and the bake. Never rotate one of the two alone.
- The binary's name contains a space (`Instant Meshes`): quote it.
- **A visible wire from the quads** (Blender's Wireframe modifier on the remeshed mesh): keep `use_even_offset` off;
  on near-degenerate corners it throws spikes a metre long. Assert the longest wire edge after building it.

## Scripts

| Script | What it does |
|---|---|
| `scripts/bake_colour.py` | Blender: smart-UV the low mesh, bake the high mesh's diffuse colour onto it (Cycles, GPU when available), save the texture and the UV'd OBJ |
