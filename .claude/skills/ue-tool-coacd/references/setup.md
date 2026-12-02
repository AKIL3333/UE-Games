# Setup: CoACD

## Install

CoACD is a pip package with prebuilt wheels for Linux, Windows and macOS (Python 3.9-3.12):
```bash
python3.11 -m venv $TOOLS_DIR/venv/py311
$TOOLS_DIR/venv/py311/bin/pip install coacd trimesh numpy scipy rtree     # scipy and rtree: check_hulls.py
```
The shared install script (`ue-game-tools/scripts/install_tools.sh`) does this along with the other tools' packages.

Blender (4.x) runs the prep and export steps. Its own Python needs nothing extra.

## Verify

```bash
$TOOLS_DIR/venv/py311/bin/python -c "import coacd, trimesh; print('ok', coacd.__version__ if hasattr(coacd, '__version__') else '')"
$TOOLS_DIR/venv/py311/bin/python scripts/run_coacd.py any_prop.obj /tmp/hulls.obj 0.05
```
The second line prints `COACD <file> threshold=0.050 hulls=N seconds=... hull_volume=... convex_hull_volume=...
verts_per_hull_max=...`. A bucket-like prop gives a few dozen hulls.

## Unreal side

Nothing to install. FBX import (Interchange in UE 5.x) treats meshes named `UCX_<RenderMeshName>_NN` as simple
collision. In the import options, keep "import collision" (or the equivalent combine-meshes option) as the defaults, and
do not let the importer generate its own collision on top.

## Setup problems and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| `pip install coacd` builds from source and fails | No wheel for that Python version | Use Python 3.10-3.12 |
| The import shows no custom collision | Hull names do not match the render mesh | `UCX_<exact render mesh name>_NN`; the render mesh named before export |
| Extra material slots on the prop | Hull objects carry materials | Clear the hull materials (`prep_props.py` does this) |
| CoACD runs for minutes | A very dense mesh | Decimate a copy for decomposition; the render mesh stays as is |
| `check_hulls.py` stops on a missing module | `rtree` (or `scipy`) not installed | `pip install rtree scipy` in the venv |
| A net becomes a thick shell that stops balls short | CoACD's voxel pass on an open sheet | `prep ... skin=0.02`, then `run_coacd.py --no-preprocess` |
