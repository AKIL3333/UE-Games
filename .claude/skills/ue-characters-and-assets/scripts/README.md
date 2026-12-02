# Asset scripts

Checks and builders for kits, characters and their data. Each script's header has the full usage, what it reads and prints,
and the fault that made it necessary. Python 3.9+ with numpy and pillow (`pip install numpy pillow`); the `blender/` scripts
run inside Blender 4.5 or later (`blender -b --factory-startup -P <script> -- <args>`); the `unreal/` ones inside the Unreal
editor. Coordinates: the GLB tools work in Blender's frame (z up), as a kit authored in Blender comes back from its GLB.

## Before import

| Script | Finds or makes | Run |
|---|---|---|
| `glbcheck.py` | missing or constant TEXCOORD_0, a constant COLOR_0 beside COLOR_1, a body collapsed to a point, a mesh node off its pivot (stdlib only; Unreal's Python can import it and refuse an import) | `python3 glbcheck.py <glb or dir> ...` |
| `blender/check_overlap.py` | z-fighting: faces in one plane, facing one way, really overlapping (true clip, any orientation, inside one object too) | `blender -b --factory-startup -P check_overlap.py -- <glbs or dirs> [--tol 0.012] [--per-file] [--placed placed.json]` |
| `blender/check_floating.py` | groups of touching parts that reach neither the ground nor their wall | `... -P check_floating.py -- <glbs or dirs> [--together] [--wall SM_Sign]` |
| `blender/probe_normals.py` | facing, mean normal and plane depth per material slot; face-down floors; inside-out closed pieces | `... -P probe_normals.py -- <glbs or dirs> [--floor Floor,Deck]` |
| `blender/probe_box.py` | which file, object and slot has geometry inside a box | `... -P probe_box.py -- x0 y0 z0 x1 y1 z1 <glbs or dirs>` |
| `blender/render_portrait.py` | a lit three-quarter portrait of a character (face, bust or full); `--probe x,y` names the mesh, slot and UV under a pixel | `... -P render_portrait.py -- char.glb out.png [--view face] [--front -y] [--probe 400,300]` |

## Set and data

| Script | Does | Run |
|---|---|---|
| `make_ground_grid.py` | a height grid of the drawn ground from the ground GLBs, self-checked against the triangles; refuses face-down ground; `--check` refuses a stale grid | `python3 make_ground_grid.py <glbs or dirs> --out Content/Data/Ground.bin [--step 0.1]` |
| `check_path_clear.py` | every frame a body (sphere or upright box) on a logged path crosses a drawn triangle | `python3 check_path_clear.py path.txt <glbs or dirs> --box 0.21,0.21,0.7 --lift 0.75` |
| `check_footprints.py` | every placed footprint (circles, boxes, segments, polygons, with height ranges) against every other; `--draw` a top view | `python3 check_footprints.py shapes.json [--draw top.png]` |
| `kitdata.py` | each kit's anchors.json and clips.json as one constexpr C++ header; `--check` fails a build on a stale header | `python3 kitdata.py --out Source/<G>/Public/<P>KitData.h --ns <P>Kit [--check]` |
| `gltf_tris.py` | the GLB reader the numpy tools share: every triangle in world space, node hierarchy applied | `python3 gltf_tris.py file.glb` |

## Textures and records

| Script | Does | Run |
|---|---|---|
| `fix_hair_bleed.py` | bleeds hair, fur and leaf cards' colour into their empty texels, so mipmaps never give every card a white fringe | `python3 fix_hair_bleed.py "tex/T_*_Hair_BC.png"` |
| `make_portrait.py` | a HUD portrait texture cut from a character render: head found, cropped, set in a disc with a ring | `python3 make_portrait.py render.png T_Portrait.png [--ring 255,150,40]` |
| `check_ai_flags.py` | do-not-train flags in any form and store markers in every raw and shipped file; writes a report | `python3 check_ai_flags.py --root . [--scan RawAssets,Content,Config]` |

## Unreal

| File | Does |
|---|---|
| `unreal/check_materials.py` | compiles every material under `/Game/Materials` in the editor and prints MAT_OK / MAT_ERROR |
| `unreal/MaterialErrors.cpp` | the editor helper it calls (Python cannot read compile errors): add it to the game's editor function library |
| `unreal/reference/` | a shipped game's whole asset build: `build_assets.py` in stages, its material-graph library and its C++ helpers. A reference to adapt, not a drop-in: see its README |

Not shipped, because each game writes its own: `Tools/plan.py` (every number of the game, written out as `plan.json` for the
builders, a `<P>PlanData.h` for C++ and the shapes for `check_footprints.py`) and `Tools/ue.sh` (the Unreal wrapper).
