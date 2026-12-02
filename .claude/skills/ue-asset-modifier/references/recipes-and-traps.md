# Recipes and traps

Contents
1. Recipes by kind of asset
2. Every option of restyle_asset.py
3. Variant families with make_variants.py
4. Choosing looks with look_preview.py
5. Traps and fixes
6. Into Unreal

## 1. Recipes by kind of asset

All are `blender -b --factory-startup -P scripts/restyle_asset.py -- --in <model> --out <variant>.glb <options> --gpu`.
Material Maker names are exports made with `ue-tool-material-maker` (prefix of the `_albedo.png`, `_orm.png`,
`_normal.png` set).

| Asset | Goal | Options |
|---|---|---|
| Print model (Thingi10K STL), statue | Carved stone | `--scale 0.001 --height 1.8 --mm <tex>/stone_wall__orig --max-tris 30000` |
| Print model, statue | Gilded idol | `--scale 0.001 --height 1.2 --weather gilded --max-tris 30000` |
| Print model, building | Brick or plaster house | `--scale 0.001 --height 6 --mm <tex>/bricks__desert --max-tris 40000` |
| Museum scan (Sketchfab / Smithsonian) | Ruin in a jungle | `--weather moss --ao --max-tris 50000` |
| Museum scan | Burnt relic | `--weather burnt --ao` |
| Any library prop (Poly Haven, Kenney) | A family of colours | `--hue 0/60/120/200 --sat 1.2`, or `--tint #8a3b2a --tint-amount 0.6` |
| Any prop | Old and dirty | `--weather grime --weather-amount 1.5 --ao` |
| Outdoor prop | Winter | `--weather snow --weather-amount 1.5` |
| Desert prop | Dusty | `--weather dust` |
| Furniture, toys | Squat cartoon or tall thin | `--squash 0.7` / `--squash 1.3` |
| Tower, tree, crooked house | Uncanny | `--twist 25` or `--taper 0.3` |
| Any prop | Voxel game | `--voxel 32` (16 chunky to 64 fine) |
| Any prop | Faceted low-poly | `--lowpoly 0.08` |
| Toon game | Outline | `--outline 0.01` (metres) with a recolour |
| Unpainted print model | Flat paint first | `--clay 0.55,0.42,0.30` then other steps in a second run |
| Heavy scan (millions of triangles) | Budget | `--max-tris 50000` (bakes the detail into the normal map) |

Steps combine in one run: `--squash 0.8 --mm <tex>/wood__desert --weather grime --hue 20 --max-tris 20000`.
Order inside the script: size, shape (squash, twist, taper), topology (voxel, low-poly, cap), then look (Material Maker
or clay, weather, hue, tint), then bake.

## 2. Every option

| Option | Meaning |
|---|---|
| `--in`, `--out` | source model; output GLB (the PNG maps go beside it: `<out>_albedo.png`, `_orm.png`, `_normal.png`) |
| `--obj-up Y\|Z` | OBJ up axis (default Y; Google Scanned Objects are Z) |
| `--scale F` | multiply all lengths first (print STLs are millimetres: 0.001) |
| `--height M` | then scale uniformly to M metres tall |
| `--squash F` | height x F, width x 1/sqrt(F) |
| `--twist DEG` | twist about the vertical axis over the full height |
| `--taper F` | taper toward the top (-1 to 1) |
| `--voxel N` | block remesh, about N blocks across (depth rounded to a power of two) |
| `--lowpoly R` | decimate to ratio R, flat shaded |
| `--max-tris N` | cap the triangle count |
| `--mm PREFIX` | Material Maker set, box-projected in object space; `--mm-scale S` tiles per metre (default 1.5); `--mm-depth M` relief depth in metres from the set's height map (default 0.01) |
| `--clay R,G,B` | one flat colour (0-1), roughness 0.85 |
| `--weather KIND` | grime, moss, snow, dust, burnt, gilded; `--weather-amount` 0-2 (default 1) |
| `--hue DEG --sat F --val F` | rotate hue, scale saturation and value |
| `--tint #RRGGBB --tint-amount F` | multiply toward a colour |
| `--outline T` | add an inverted-hull outline mesh T metres thick, material `M_Outline` |
| `--size PX` | map size (default 1024; 2048 at most for games) |
| `--ao` | bake ambient occlusion into R of the metal-rough map |
| `--gpu` | bake on the GPU (OptiX or CUDA) |

## 3. Variant families

`make_variants.py` runs one recipe file into many GLBs and an optional preview page:

```json
{"in": "RawAssets/khronos/Lantern.glb",
 "common": ["--height", "2.6", "--size", "1024"],
 "variants": {"snowy": ["--weather", "snow", "--weather-amount", "1.5"],
              "teal": ["--hue", "160", "--sat", "1.3"],
              "voxel": ["--voxel", "40"]}}
```

`python scripts/make_variants.py lantern.json Content-Source/props/lantern --preview --gpu` prints one `RESTYLE_OK` line
per variant and `VARIANTS_DONE 3/3`, and writes `preview/f_0001.jpg` with the original beside each variant. A failed
variant leaves `<name>.log`.

## 4. Choosing looks

`look_preview.py` renders a page from a spec (see its header): many sources on one page to compare, or one model in
many looks to choose from. Its styles (clay, toon, ink, holo, wire, lowpoly, voxel, grime, moss, snow, burnt, gilded,
squash, twist, taper, `mm:<name>` with `MM_TEX_DIR` set) are preview-only render looks; bake the chosen one with
`restyle_asset.py`. Use `"frames": 1` for a still, 96 for a turntable (then
`ffmpeg -framerate 24 -i f_%04d.jpg -c:v libx264 -pix_fmt yuv420p page.mp4`).

## 5. Traps and fixes

| Symptom | Cause | Fix |
|---|---|---|
| A print model comes out tens of metres wide | STL units are millimetres | `--scale 0.001`, then `--height` |
| A scan lies on its side | Z-up OBJ read as Y-up | `--obj-up Z` |
| A glTF sample is 25 m tall | Its file units | `--height` |
| Voxel or low-poly output has black patches | Bake rays missed a very thin part | Raise `--voxel` or the `--lowpoly` ratio; check the source has no loose inner shells |
| Glowing parts (lamp glass, screens) go dark | Only albedo, metal-rough and normal are baked; emission is not | Re-add emission in Unreal on a material instance, masked by the albedo or a hand-painted mask |
| Moss or snow barely shows | The model has few upward faces (posts, walls) | `--weather-amount 2`, or use grime |
| Material Maker surface is too big or small | Projection scale | `--mm-scale` (tiles per metre) |
| Material Maker relief too flat or too deep | Relief comes from the height map | `--mm-depth` (metres) |
| Material Maker relief lit from the side on some faces | The export has no `_height.png`, so the normal map is used, and a box-projected tangent normal map is read in the unwrap's frame, which the unwrap turns per island | Give the graph a depth output and export again (the Unreal 5 export then writes `_height.png`), or accept it on props seen from afar |
| Material Maker seams on curved scans | Box projection blends at 45 degrees | Fine at game distance; for close-ups remesh with Instant Meshes first or pick a less directional material |
| `REFUSED: skinned model` | An armature in the file | Characters go through their own pipeline (rule 5) |
| A logo or label survives a recolour | The texture carries it | Paint it out in the source texture first, or use `--mm`/`--clay` to replace the surface |
| The outline is a black blob in a Blender preview | Cycles draws back faces | It is right in Unreal (back faces culled): set `M_Outline` Unlit |
| A bake is slow | CPU bake, large map | `--gpu`, `--size 1024` |
| `More than one shader node tex image` warning on export | glTF exporter note about the baked image nodes | Harmless |

## 6. Into Unreal

- Import the GLB with Interchange (drag in, or `unreal.InterchangeManager` by script). It creates the mesh, one
  material and three textures; colour spaces come from the GLB.
- For a family of variants, a cheaper route at runtime: import one variant's mesh, and make the others material
  instances with their own textures.
- Collision: auto convex for boxes; CoACD (`ue-tool-coacd`) for hollow or seated props.
- **Prefer GLB to FBX.** Unreal's FBX import mirrors Y (it matters for world-placed geometry such as terrain), and
  Blender FBX in metres comes in 100x too small unless the import scale is 100.
- **Import regenerated textures under a content-hash name** (`T_<name>_<sha8>`). An import that skips existing assets
  otherwise keeps the old texture, and Unreal will not delete one a material still uses.
- Check every variant in the level under the game's light; adjust only through material instance parameters.
