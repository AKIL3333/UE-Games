---
name: ue-tool-material-maker
description: >-
  Procedural and stylised PBR surfaces for Unreal Engine 5 made with Material Maker (MIT, node-based, Godot): editing a
  graph from its examples by script, exporting albedo / normal / ORM / height for Unreal 5 from the command line,
  getting real variety, rendering a lit tile sheet to judge, and importing with the right colour spaces. Setup, a walkthrough, traps
  and scripts included. Use it for painted, toon, sci-fi panel, tiled, patterned or fantasy surfaces no scan library
  has, for families of variants of one surface, and whenever someone says every game uses the same textures, or a
  surface looks generic or wrong for the style.
---

# Material Maker: procedural surfaces

## What it fixes

Scan libraries cover photoreal ground, walls, wood and metal well, and nothing else. Stylised games need painted, toon,
sci-fi and patterned surfaces. Using the same scans in every game makes every game look alike. Material Maker builds a
surface from a node graph and exports the full PBR set for Unreal, and the same graph gives a family of
variants.

**Target:** the four maps exported, the `.ptex` source kept, and the surface judged lit in the game's light, with no
visible tiling repeat at play distance.

## Use it, skip it

| Use | Skip |
|---|---|
| Painted, toon, sci-fi panel, tiled, patterned, fantasy surfaces | A scanned surface already fits (photoreal ground and walls) |
| A family of variants (four kinds of tile for four rooms) | One-off decals or text (paint those) |
| A surface whose colours must match a palette exactly | |

## Quick start

1. Start from the bundled example nearest the look. Change its colours to the palette, then its shapes, scale and wear.
   An agent does this by script: a `.ptex` is JSON, and `scripts/mm_edit.py` lists every node's parameters and sets
   numbers, colours and gradients by path, writing a new `.ptex`:
   ```bash
   python scripts/mm_edit.py <install>/examples/bricks.ptex --list
   python scripts/mm_edit.py <install>/examples/bricks.ptex -o work/ashlar.ptex \
     --set "colorize_1.gradient=#6b5a48@0,#a08a6e@0.5,#d2c0a0@1" --set graph/Bricks.columns=3 --set graph/Bricks.mortar=0.08
   ```
2. Export for Unreal 5:
   ```bat
   material_maker --export-material --target "Unreal/Unreal Engine 5" -o <out dir> <ABSOLUTE path to .ptex>
   ```
   This writes `<name>_albedo.png`, `_normal.png`, `_orm.png` (R occlusion, G roughness, B metallic) and `_height.png`.
   On some machines this command crashes every time (see Traps); the setup has the fallback.
3. Judge it on a lit tile: `blender -b --factory-startup -P scripts/mm_tiles.py -- <tex dir> sheet.png 4 brick,tiles,...`.
4. Import: albedo as sRGB, normal as a normal map, ORM linear (sRGB off).

Setup: [references/setup.md](references/setup.md). Step by step: [references/walkthrough.md](references/walkthrough.md).

## Done when

- The four maps are exported and the `.ptex` is kept beside them.
- One lit tile render and one in-game still under the game's light were looked at, and each tile reads as the
  material it is meant to be.
- No visible tiling repeat at play distance. Albedo stays within ~30-240 (never pure black or white); metallic is 0 or 1.

## Traps

- **It needs a GPU-backed display.** Under Xvfb on a server it crashes. Run it on a desktop machine and copy the maps
  over, or start a real X server on the server's GPU (setup).
- **The command-line export can crash** (an access violation or segfault right after it prints `Output dir:`). It has
  been seen on Windows and Linux, in versions 1.6 to 1.8, and on a machine where the same command had worked days
  before. Switching the renderer (`--rendering-driver vulkan|opengl3|d3d12`) or resetting its settings does not fix it.
  Try the command first; if it crashes, use the in-app export fallback in the setup.
- **A first pass often reads as a different material.** Rammed earth comes out looking like wood, glass panes like fish
  scales, brass as all verdigris, cloth as stripes. On the lit tile sheet, say what each tile looks like before using it,
  and re-author the ones that read wrong.
- **A batch export can lose a load race on its first file.** Put a throwaway file first in a batch, or export the first
  file twice.
- **Changing only the seed barely changes the result.** For real variety, edit colours, shapes and scale.
- The `.ptex` path on the command line must be absolute.
- **Normals:** the Unreal 5 export is right for Unreal as exported. Flip green only when baking it in Blender or into
  a glTF (`ue-asset-modifier`'s `restyle_asset.py` does). Check once on a lit still: a raised brick catches the light
  on the side facing the light.
- **Examples are not what their names say.** "marble" is a checkerboard of marble tiles; "dry_earth" keeps dark crack
  lines. Look at an example's tile before choosing it as a base: the ice in one game was rebuilt from "rock".
- **Look at the height and normal from the nearest camera.** A fresh-snow surface that read well on the tile sheet
  was faceted up close, and a wind-snow height kept ridges.
- **One export can cover every mesh:** a world-projected layer (snow, dust, moss) in the master materials, blended in
  by the up-facing normal. One Material Maker set then dresses the terrain, props and foliage alike (`snow_layer()` in
  `ue-game-tools/scripts/reference/environment/ue_import.py`).
- **Dark albedos land near 0.02 linear.** A dark sRGB colour picked by eye in the graph reads almost black in engine light:
  compare a lit still against the target and lift the base colour in the material (one game needed about 5x).
- **Meshes with no UVs** (kit pieces, generated shapes): a tri-planar world projection of the exported maps in the
  material dresses them without unwrapping.

## Scripts

| Script | What it does |
|---|---|
| `scripts/mm_edit.py` | Lists a `.ptex` graph's nodes and parameters (colours and gradients as hex) and sets numbers, colours, gradients and text by path, into a new `.ptex` |
| `scripts/mm_tiles.py` | Blender: a grid of lit sample tiles, one per exported material (a height-displaced plane under a low sun, with its name), to judge relief and roughness |
| `scripts/mm_variants.py` | 8 looks (hue families, saturation, value, pattern scale) of each of 18 example graphs, as new `.ptex` files plus a `jobs.json` |
| `scripts/mm_inapp_export.gd` | Autoload for a copy of the app: loads each job's graph and runs the app's own Unreal 5 export (when the command line crashes) |
| `scripts/mm_batch.sh` | Runs a `jobs.json` through the in-app export in time-limited chunks; resumes; clears rescue files; keeps logs |
| `scripts/start_xorg.sh` + `xorg_gpu.conf.example` | A private X display on one NVIDIA GPU for a headless server (Xvfb crashes the app) |

Using the exports on models (any mesh, no UVs needed), baked into game-ready GLBs: the `ue-asset-modifier` skill.
