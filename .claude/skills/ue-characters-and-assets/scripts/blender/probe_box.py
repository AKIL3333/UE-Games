"""Which GLBs (and which objects and material slots) have geometry inside a box: finds the piece behind a mystery object in a
still (four obelisk shafts built at the origin instead of at their anchors stood stacked on the start spot for five takes).

    blender -b --factory-startup -P probe_box.py -- <x0> <y0> <z0> <x1> <y1> <z1> <file.glb | dir> ...

The box is in Blender's frame after import (z up, metres). A face counts when its centre lies in the box. Prints one PROBE line
per object with faces there (face count per material slot), then PROBE_DONE. Hide a candidate in the game's stills to confirm.
"""
import bpy, os, sys

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(ARGS) < 7: raise SystemExit("usage: -- x0 y0 z0 x1 y1 z1 <file.glb | dir> ...")
a = [float(v) for v in ARGS[:6]]; lo = [min(a[i], a[i + 3]) for i in range(3)]; hi = [max(a[i], a[i + 3]) for i in range(3)]
files = []
for p in ARGS[6:]: files += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.endswith(".glb")] if os.path.isdir(p) else [p]
found = 0
for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(f))
    for o in bpy.context.scene.objects:
        if o.type != "MESH": continue
        M = o.matrix_world; hits = {}
        for p in o.data.polygons:
            c = M @ p.center
            if all(lo[k] <= c[k] <= hi[k] for k in range(3)):
                m = o.data.materials[p.material_index].name if o.data.materials and o.data.materials[p.material_index] else "?"
                hits[m] = hits.get(m, 0) + 1
        if hits: found += 1; print("PROBE", os.path.basename(f), o.name, hits, flush=True)
print("PROBE_DONE objects_with_faces_in_box", found)
