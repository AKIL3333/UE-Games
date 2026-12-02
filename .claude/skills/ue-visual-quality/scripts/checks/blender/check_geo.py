"""Kit geometry checks before import (ue-visual-quality world-and-contacts §2): overlap (coplanar z-fight pairs between
separate parts), floating parts (islands that touch nothing and sit above the piece's base), face normals (mean normal per
material slot; flat floor/roof tiles must face up).
  blender -b -P check_geo.py -- out.tsv file1.gltf file2.gltf ...      prints GEO lines, writes out.tsv"""
import bpy, bmesh, sys, os
from mathutils.bvhtree import BVHTree
from mathutils.geometry import intersect_point_tri
a = sys.argv[sys.argv.index("--") + 1:]; out, files = a[0], a[1:]
rows = []
for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    bm = bmesh.new(); mats = []
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.transform(o.matrix_world)
        off = len(mats); mats += [m.name if m else "none" for m in o.data.materials] or ["none"]
        for p in me.polygons: p.material_index += off
        bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)  # glTF splits verts at UV seams: weld so islands are real parts
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    zmin = min(v.co.z for v in bm.verts)
    # islands by shared vertices
    isl = {}; seen = set(); islands = []
    for f0 in bm.faces:
        if f0 in seen: continue
        st = [f0]; cur = []; seen.add(f0)
        while st:
            x = st.pop(); cur.append(x)
            for v in x.verts:
                for y in v.link_faces:
                    if y not in seen: seen.add(y); st.append(y)
        islands.append(cur)
    def box(fs):
        vs = [v.co for x in fs for v in x.verts]; return [min(c[i] for c in vs) for i in range(3)], [max(c[i] for c in vs) for i in range(3)]
    boxes = [box(i) for i in islands]
    def touch(a, b, e=.01): return all(a[0][k] - e <= b[1][k] and b[0][k] - e <= a[1][k] for k in range(3))
    floating = sum(1 for i, b in enumerate(boxes) if b[0][2] > zmin + .02 and not any(touch(b, c) for j, c in enumerate(boxes) if j != i))
    # coplanar overlaps between islands (z-fighting)
    zf = 0
    trees = []
    for fs in islands:
        vs = []; ps = []
        for x in fs:
            b0 = len(vs); vs += [v.co.copy() for v in x.verts]; ps.append(list(range(b0, len(vs))))
        trees.append((BVHTree.FromPolygons(vs, ps), fs))
    for i in range(len(trees)):
        for j in range(i + 1, len(trees)):
            if not touch(boxes[i], boxes[j]): continue
            for a_, b_ in trees[i][0].overlap(trees[j][0]):
                fa, fb = trees[i][1][a_], trees[j][1][b_]
                if abs(fa.normal.dot(fb.normal)) > .999 and abs((fb.calc_center_median() - fa.calc_center_median()).dot(fa.normal)) < .001:
                    # shortcut: area overlap = one centroid inside the other's first triangle; edge-only touches don't count
                    ins = lambda p, g: intersect_point_tri(p, *[v.co for v in g.verts[:3]]) is not None
                    if ins(fb.calc_center_median(), fa) or ins(fa.calc_center_median(), fb): zf += 1
    # normals per slot
    slot = {}
    for x in bm.faces:
        s = slot.setdefault(mats[x.material_index] if x.material_index < len(mats) else "none", [0, 0, 0, 0.0])
        a_ = x.calc_area(); s[0] += x.normal.x * a_; s[1] += x.normal.y * a_; s[2] += x.normal.z * a_; s[3] += a_
    flat = max(b[1][2] for b in boxes) - zmin < .01
    down = flat and sum(x.calc_area() for x in bm.faces if x.normal.z < 0) > .5 * sum(x.calc_area() for x in bm.faces)
    nrm = ";".join(f"{k}:{s[2]/max(s[3],1e-9):+.2f}" for k, s in slot.items())
    name = os.path.basename(f); ok = floating == 0 and zf == 0 and not down
    print("GEO", "OK " if ok else "BAD", name, "islands", len(islands), "floating", floating, "zfight_pairs", zf, "flat_face_down", down, "nz", nrm)
    rows.append("\t".join(map(str, (name, len(islands), floating, zf, down, nrm, "OK" if ok else "BAD"))))
    bm.free()
open(out, "w").write("piece\tislands\tfloating\tzfight_pairs\tflat_face_down\tmean_nz_per_slot\tverdict\n" + "\n".join(rows) + "\n")
