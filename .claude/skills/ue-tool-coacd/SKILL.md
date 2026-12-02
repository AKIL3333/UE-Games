---
name: ue-tool-coacd
description: >-
  Collision that matches concave props in Unreal Engine 5 using CoACD (approximate convex decomposition, MIT): a prop
  prepared in Blender (seams welded, nets given a skin), decomposed into convex hulls with a fixed seed, checked (every
  drawn vertex covered, every opening clear for the ball that goes through it), exported as UCX_ hull meshes inside one
  FBX that Unreal imports as the prop's simple collision. Setup, a walkthrough, settings, traps and scripts included. Use
  it for anything with a mouth, ring, hole or hollow: goals and nets, pails, hoops, tubs, tyres, slatted crates, tanks,
  forked sticks, logs, buckets, baskets, bins, boats, carts, chairs and benches; and whenever someone says balls or
  bodies stop on an invisible lid, bounce off an open hole, fall through a prop, float above it, or a container will not
  hold anything.
---

# CoACD: collision hulls for concave props

## What it fixes

The engine's automatic collision wraps a prop in one or a few convex hulls. A pail becomes a solid cylinder, a hoop a
disc, a goal a box: balls stop on an invisible lid, bounce off the air above a rim or off an open hole, and a body sits
on air above a seat. CoACD cuts the mesh into many convex pieces that follow its hollows and openings.

This was the clearest visible win of all the tools tested: with CoACD hulls on a
pail, a hoop, a hole board and a tank, the balls went where they were thrown; with the importer's hulls none did.

**Target:** each hull under 256 vertices; every drawn vertex within ~3 cm of a hull; every opening clear by at least the
radius of what passes through it (`check_hulls.py`); for hero props, a short drop or throw test.

## Use it, skip it

| Use | Skip |
|---|---|
| A mouth, ring, hole or hollow: goals and nets, pails, hoops, tubs, tyres, slatted crates, tanks, forked sticks, logs | Box-like debris: the importer's hull is fine |
| Deep containers: buckets, baskets, bins, boats | Static scenery: use the render mesh as complex collision (and audit it: `ue-game-tools` `references/physics-notes.md` §3) |
| Seats and benches a body or prop lands on; carts; barrels on their side | Props nothing physical ever touches |

## Quick start

```bash
# 1. one mesh at real size, base on the origin; seams welded at 1 mm for CoACD -> .blend, .obj (for CoACD), .fbx
blender -b --factory-startup -P scripts/prep_props.py -- prep Bucket bucket.glb out/ 35     # 35 = longest side in cm (0 = keep)
# 2. decompose, fixed seed
$TOOLS_DIR/venv/py311/bin/python scripts/run_coacd.py out/Bucket.obj out/Bucket_hulls.obj 0.05 --seed 0
# 3. check: cover, and a 4.8 cm-radius ball clear everywhere inside (box in metres: x0,y0,z0,x1,y1,z1)
$TOOLS_DIR/venv/py311/bin/python scripts/check_hulls.py out/Bucket.obj out/Bucket_hulls.obj --ball 0.048 --box=-0.05,-0.05,0.06,0.05,0.05,0.28
# 4. the mesh + its hulls as UCX_<name>_CoACD_NN in one FBX
blender -b --factory-startup -P scripts/prep_props.py -- ucx Bucket out/Bucket_hulls.obj out/
# 5. import out/Bucket_CoACD.fbx into Unreal: the UCX_ meshes become its simple collision
```

Open nets and thin sheets: `prep ... 0 skin=0.02` (a 2 cm solid), then `run_coacd.py ... --no-preprocess`. With
CoACD's voxel pass on, a net becomes a ~15 cm shell.

Setup: [references/setup.md](references/setup.md). Full first use, with checks: [references/walkthrough.md](references/walkthrough.md).

## Settings

| Setting | Effect | Start at |
|---|---|---|
| `threshold` (concavity) | lower = more, tighter hulls | 0.05; 0.03 for deep containers and slatted crates; 0.07-0.08 for drums, tyres, simple seats |
| Real size before decomposing | the hulls must stop real balls and bodies | always scale to real size first |
| `weld=` (prep) | merges vertices that UV seams split, so CoACD sees one watertight surface | 0.001 (1 mm); a tyre gave 144 hulls unwelded and 39 that follow the tread welded |
| `skin=` (prep) + `--no-preprocess` | open nets and sheets decomposed as a thin solid | 0.02 |
| `--seed` | the same mesh gives the same hulls | 0, and cache the hulls by the mesh's sha256 |
| `--max-verts` | vertices per hull | 256 (Unreal's limit) |

`run_coacd.py` prints the hull count, the seconds taken, and the hulls' total volume against the convex hull's. A deep
container's hulls hold much less volume than its convex hull, because the hollow is cut out.

Hull counts that worked: goal frames 11 and nets 8-10; a tub 45; a hoop 14; a pail 55; a hole board 83 round three
holes; a tank 53; slatted crates 59-60; a tyre 39; a drum 2-4; a magnet disc with hook eyes 20.

## Done when

- `check_hulls.py` prints `HULLS_OK`: every drawn vertex covered (within 3 cm), every ball centre in each opening at least
  the ball's radius from every hull, every hull under 256 vertices.
- For hero props: a 5-second drop or throw test (balls stay in, go through the hoop or the hole; a body sits on the
  seat, not above it).
- Nothing tunnels through in the game's own physics test. Log each body's hull count at spawn.

## Traps

- **Hulls reach Unreal only as `UCX_` meshes inside the same FBX**, named `UCX_<RenderMeshName>_NN`. A separate hull file
  is ignored. `prep_props.py` renames the render mesh to `<name>_CoACD` and the hulls to match.
- **Weld UV-seam splits first** (`prep_props.py` does, at 1 mm): a seam-split mesh is not watertight.
- **Open nets need a skin and no voxel pass**, or the net becomes a thick shell that stops balls short.
- **`check_hulls.py` needs `rtree`** (trimesh's nearest-point queries); `install_tools.sh` installs it.
- Remove materials from the hull objects, or they add material slots.
- The engine's own auto-convex (`StaticMeshEditorSubsystem.set_convex_decomposition_collisions`) refuses to run in a
  commandlet. If you want it, run the full editor with `-ExecutePythonScript` and `-nullrhi` (with a renderer it crashed
  at startup on a headless server). It can then crash on quit AFTER saving (exit 139): trust the script's own log line
  that the assets saved, not the exit code. A piece that is already convex needs neither: one hull is exact.
- Cache hulls by the input mesh's sha256. The same library prop in another game reuses them.

## Scripts

| Script | What it does |
|---|---|
| `scripts/prep_props.py` | Blender. `prep`: join the parts into one mesh at real size, base on the origin; weld seams and add a skin on the copy CoACD reads; write .blend/.obj/.fbx. `ucx`: add the hulls as UCX meshes and export the collision FBX |
| `scripts/run_coacd.py` | Run CoACD on an OBJ (seed, voxel pass, vertex cap), write one object per hull, print hull count, seconds, hull volume and max vertices per hull |
| `scripts/check_hulls.py` | Cover (every drawn vertex near a hull), clearance (ball centres in an opening clear of every hull) and the vertex limit; exit 1 on a fault. Tested: CoACD hulls on a pail pass; the importer-style single hull blocks every ball centre |
