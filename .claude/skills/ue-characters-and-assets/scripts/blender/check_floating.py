"""Floating-part check: every group of parts that touch each other must reach the ground or, for a wall-mounted prop, its
wall. Finds what a render at one angle hides: canopy ribs ending in mid-air past a shell's rounded end, tea floating in its tank,
stacked towels with gaps, fruit over a bowl, glow strips off walls and ceilings, a ring hidden inside a cap.

    blender -b --factory-startup -P check_floating.py -- <file.glb | dir> ... [--together] [--wall SM_Sign,SM_Shelf]
                                                         [--ground 0.006] [--tol 0.015]

Each object is split into its loose parts; two parts are linked when their triangles intersect or a vertex of one lies within
--tol of the other. A linked group must reach the ground (z <= --ground, metres in Blender's frame) or, for a file named in
--wall, its mounting plane (local x <= --ground: wall props face +X with their back at x = 0). By default each GLB is checked
alone at its own origin (props); --together loads all files into one scene in their placed frame (a set exported in place).
Prints FLOATING lines (file, number of parts, their material slots, bounds) and exits 1 if anything floats.
"""
import bpy, bmesh, os, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(name, default, cast=float):
    if name in ARGS: i = ARGS.index(name); v = ARGS[i + 1]; del ARGS[i:i + 2]; return cast(v)
    return default


TOL = opt("--tol", 0.015); GROUND = opt("--ground", 0.006); WALL = set(opt("--wall", "", str).split(",")) - {""}
TOGETHER = "--together" in ARGS
if TOGETHER: ARGS.remove("--together")


def parts_of(ob):
    """loose parts of a mesh object in world space: (object name, slots, verts, tris)"""
    me = ob.data; M = ob.matrix_world
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    seen = set(); out = []
    slots = [s.material.name if s.material else "?" for s in ob.material_slots]
    for f0 in bm.faces:
        if f0.index in seen: continue
        stack = [f0]; comp = []; seen.add(f0.index)
        while stack:
            f = stack.pop(); comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); stack.append(g)
        vid = {}; verts = []; tris = []; mats = set()
        for f in comp:
            mats.add(slots[f.material_index] if f.material_index < len(slots) else "?")
            t = []
            for v in f.verts:
                if v.index not in vid: vid[v.index] = len(verts); verts.append(M @ v.co)
                t.append(vid[v.index])
            tris.append(t)
        out.append((ob.name, sorted(mats), verts, tris))
    bm.free()
    return out


def check(parts, wall=False):
    n = len(parts); bv = []; bb = []
    for _, _, vs, ts in parts:
        bv.append(BVHTree.FromPolygons(vs, ts, all_triangles=True))
        bb.append((Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs))), Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))))
    link = [set() for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            (la, ha), (lb, hb) = bb[i], bb[j]
            if any(la[k] > hb[k] + TOL or lb[k] > ha[k] + TOL for k in range(3)): continue
            hit = bool(bv[i].overlap(bv[j]))
            if not hit:
                for a, b in ((i, j), (j, i)):
                    vs = parts[a][2]; step = max(1, len(vs) // 400)
                    if any(bv[b].find_nearest(v, TOL)[0] is not None for v in vs[::step]): hit = True; break
            if hit: link[i].add(j); link[j].add(i)
    grounded = [bb[i][0].z <= GROUND or (wall and bb[i][0].x <= GROUND) for i in range(n)]
    seen = set(); bad = []
    for i in range(n):
        if i in seen: continue
        comp = []; stack = [i]; seen.add(i)
        while stack:
            k = stack.pop(); comp.append(k)
            for j in link[k]:
                if j not in seen: seen.add(j); stack.append(j)
        if not any(grounded[k] for k in comp): bad.append(comp)
    return bad, bb


def load(paths):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for p in paths: bpy.ops.import_scene.gltf(filepath=p)
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


files = []
for a in ARGS: files += [os.path.join(a, f) for f in sorted(os.listdir(a)) if f.endswith(".glb")] if os.path.isdir(a) else [a]
if not files: raise SystemExit("give GLB files or folders after --")
groups = [files] if TOGETHER else [[f] for f in files]
total = 0
for g in groups:
    parts = []
    for o in load(g): parts += parts_of(o)
    name = os.path.splitext(os.path.basename(g[0]))[0] if len(g) == 1 else "scene"
    bad, bb = check(parts, wall=name in WALL)
    for comp in bad:
        lo = Vector((min(bb[k][0].x for k in comp), min(bb[k][0].y for k in comp), min(bb[k][0].z for k in comp)))
        hi = Vector((max(bb[k][1].x for k in comp), max(bb[k][1].y for k in comp), max(bb[k][1].z for k in comp)))
        mats = sorted(set(sum([parts[k][1] for k in comp], [])))
        print(f"FLOATING {name}: {len(comp)} part(s) {mats} from ({lo.x:.2f}, {lo.y:.2f}, {lo.z:.2f}) to ({hi.x:.2f}, {hi.y:.2f}, {hi.z:.2f}) [{parts[comp[0]][0]}]", flush=True)
        total += 1
    print(f"CHECKED {name}: {len(parts)} parts, {len(bad)} floating group(s)", flush=True)
print(f"FLOATING_DONE files={len(files)} floating={total}", flush=True)
sys.exit(1 if total else 0)
