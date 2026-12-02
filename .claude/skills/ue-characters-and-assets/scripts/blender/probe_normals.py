"""Which way every material slot of a GLB faces, how thick it is, and whether its closed pieces are inside out: one run finds
face-down floors, inverted sculpts and a picture sitting behind its frame's glass.

    blender -b --factory-startup -P probe_normals.py -- <file.glb | dir> ... [--floor Floor,Ground,Deck] [--only SM_A,SM_B]

Per object and material slot it prints: the area, the area-weighted mean normal (in Blender's frame, z up), the share of the
area facing down (normal z < -0.5), and the slot's extent along its mean normal (its plane depth: two slots whose planes sit
0.6 mm apart in one frame will fight). Per object: how many connected pieces are closed, how many of those are inside out
(negative signed volume: lit from inside, a marching-cubes sculpt wound inward), and how many are open.
Slots whose names contain a --floor word are FAILED when more of their area faces down than up (an open flat patch whose
normals a builder recalculated can come out face down: culled from above, the floor is invisible; a closed slab, top and
bottom alike, passes). Exit 1 on a failure or an
inside-out closed piece. Give every hand-built patch an explicit facing in the builder; never let a merge recalculate it.
"""
import bpy, bmesh, os, sys
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(name, default):
    if name in ARGS: i = ARGS.index(name); v = ARGS[i + 1]; del ARGS[i:i + 2]; return v
    return default


FLOOR = [w.lower() for w in opt("--floor", "Floor,Ground,Deck,Road,Path,Terrain").split(",") if w]
ONLY = set(opt("--only", "").split(",")) - {""}
files = []
for a in ARGS: files += [os.path.join(a, f) for f in sorted(os.listdir(a)) if f.endswith(".glb")] if os.path.isdir(a) else [a]
files = [f for f in files if not ONLY or os.path.basename(f)[:-4] in ONLY]
if not files: raise SystemExit("give GLB files or folders after --")
fails = 0
for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(f))
    for ob in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        me = ob.data; M = ob.matrix_world; R = M.to_3x3()
        acc = {}
        for p in me.polygons:
            m = me.materials[p.material_index].name if me.materials and me.materials[p.material_index] else "-"
            nrm = (R @ p.normal).normalized(); area = p.area * abs(R.determinant()) ** (2 / 3)
            a = acc.setdefault(m, [Vector(), 0.0, 0.0, [], 0.0]); a[0] += nrm * area; a[1] += area
            if nrm.z < -0.5: a[2] += area
            if nrm.z > 0.5: a[4] += area
            a[3].append((M @ p.center, nrm))
        for m, (nsum, area, down, pts, up) in sorted(acc.items()):
            mn = nsum / max(area, 1e-12); axis = mn.normalized() if mn.length > 1e-6 else Vector((0, 0, 1))
            dots = [c.dot(axis) for c, _ in pts]; thick = max(dots) - min(dots)
            bad = any(w in m.lower() for w in FLOOR) and down > up
            fails += bad
            print(f"SLOT {os.path.basename(f)} {ob.name} [{m}] area {area:.3f} m2 mean_normal ({mn.x:+.2f},{mn.y:+.2f},{mn.z:+.2f}) "
                  f"down {100 * down / max(area, 1e-12):.0f}% depth {thick * 1000:.1f} mm" + ("  FLOOR_FACES_DOWN" if bad else ""), flush=True)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bm.faces.ensure_lookup_table()
        seen = set(); inv = opn = closed = 0
        for f0 in bm.faces:
            if f0.index in seen: continue
            stack = [f0]; comp = []
            while stack:
                x = stack.pop()
                if x.index in seen: continue
                seen.add(x.index); comp.append(x)
                for e in x.edges:
                    for y in e.link_faces:
                        if y.index not in seen: stack.append(y)
            if all(len(e.link_faces) == 2 for fc in comp for e in fc.edges):
                closed += 1
                if sum(fc.calc_center_median().dot(fc.normal) * fc.calc_area() for fc in comp) < 0: inv += 1
            else: opn += 1
        bm.free(); fails += inv
        print(f"PIECES {os.path.basename(f)} {ob.name} closed {closed} inside_out {inv} open {opn}" + ("  INSIDE_OUT" if inv else ""), flush=True)
print(f"PROBE_NORMALS files={len(files)} failures={fails}")
sys.exit(1 if fails else 0)
