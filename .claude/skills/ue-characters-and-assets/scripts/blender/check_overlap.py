"""Z-fighting check by true polygon overlap: every pair of faces that lie in one plane, face the same way and really overlap,
in any orientation, any material, inside one object too. Run it on every kit before filming (shell, props, buildings, dressing,
the small pieces the game places), and again after every kit or dressing change.

    blender -b --factory-startup -P check_overlap.py -- <file.glb | dir> ... [--placed placed.json] [--tol 0.0006]
                                                        [--min 0.0004] [--per-file] [--list 200]

  --tol      metres along the normal within which two faces count as one plane (default 0.6 mm). Also run once with a
             near-coplanar tolerance (--tol 0.012): gold caps 1 cm off stone blocks and plates 5 mm proud flickered too.
  --min      smallest overlap area to report, m^2.
  --per-file count only pairs inside one file: for kits whose files are each exported at their own origin (pieces from
             different files would overlap only because they all sit at 0,0,0).
  --placed   a JSON list of pieces placed as the game places them: [{"glb": "SM_Post.glb", "x": 1, "y": 2, "z": 0, "yaw": 90,
             "scale": 1}], paths relative to the JSON file; their triangles are checked with the files above.
Prints OVERLAP lines (objects, materials, plane normal, area, world location) sorted by area, then OVERLAP_TOTAL n; exit 1 if
any. Faces of one connected surface share edges, so their clipped area is zero and they never count.
Why a true clip: a checker that compared bounding rectangles of axis-aligned faces, and skipped faces of one object sharing a
material, could not see a ring of eight bolted plates fighting at every mitred corner. Fixes: keep backing boxes 5-10 mm behind
the faces they back, recess trims 2-3 cm inside the face they meet, give each layered decal its own depth (one felt thickness
plus 3 mm per layer), never let a slab's top lie in a floor's plane, and push apart faces of different parts in the builder.
Growing every part a little instead closes deliberate gaps and makes it worse.
"""
import bpy, os, sys, json, math
import numpy as np
from mathutils import Matrix

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(name, default, cast=float):
    if name in ARGS: i = ARGS.index(name); v = ARGS[i + 1]; del ARGS[i:i + 2]; return cast(v)
    return default


TOL = opt("--tol", 0.0006); MIN_AREA = opt("--min", 0.0004); NLIST = opt("--list", 200, int); PLACED = opt("--placed", None, str)
PER_FILE = "--per-file" in ARGS
if PER_FILE: ARGS.remove("--per-file")
NQ = 400.0                                         # normal quantisation (1/NQ per component, ~0.15 deg)
bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path, mat=Matrix.Identity(4)):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    obs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in obs: o.matrix_world = mat @ o.matrix_world
    return obs


objs = []                                          # (label, file id, object)
for a in ARGS:
    files = [os.path.join(a, f) for f in sorted(os.listdir(a)) if f.endswith(".glb")] if os.path.isdir(a) else [a]
    for f in files:
        for o in load(os.path.abspath(f)): objs.append((os.path.basename(f)[:-4], f, o))
if PLACED:
    base = os.path.dirname(os.path.abspath(PLACED))
    for q in json.load(open(PLACED)):
        path = q["glb"] if os.path.isabs(q["glb"]) else os.path.join(base, q["glb"])
        s = q.get("scale", 1.0); s = (s, s, s) if isinstance(s, (int, float)) else s
        m = Matrix.Translation((q.get("x", 0), q.get("y", 0), q.get("z", 0))) @ Matrix.Rotation(math.radians(q.get("yaw", 0.0)), 4, "Z") @ \
            Matrix.Diagonal((s[0], s[1], s[2], 1.0))
        for o in load(path, m): objs.append((f"{os.path.basename(path)[:-4]}@{q.get('x', 0):.1f},{q.get('y', 0):.1f}", "placed", o))
if not objs: raise SystemExit("no meshes loaded: give GLB files or folders after --")

tri_v = []; tri_o = []; tri_m = []
for oi, (name, fid, o) in enumerate(objs):
    me = o.data; me.calc_loop_triangles()
    mw = np.array(o.matrix_world)
    co = np.array([v.co for v in me.vertices], dtype=np.float64)
    co = np.einsum("ij,kj->ik", co, mw[:3, :3]) + mw[:3, 3]
    mats = [m.name if m else "-" for m in me.materials] or ["-"]
    for t in me.loop_triangles:
        tri_v.append(co[list(t.vertices)]); tri_o.append(oi); tri_m.append(mats[min(t.material_index, len(mats) - 1)])
T = np.array(tri_v); O = np.array(tri_o)
n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ar = np.linalg.norm(n, axis=1) / 2
keep = ar > 1e-7; T, O, n = T[keep], O[keep], n[keep]; M = [m for m, k in zip(tri_m, keep) if k]
n = n / np.linalg.norm(n, axis=1)[:, None]
d = np.einsum("ij,ij->i", n, T[:, 0])
print("triangles", len(T), "objects", len(objs))
qn = np.round(n * NQ).astype(np.int64)
order = np.lexsort((d, qn[:, 2], qn[:, 1], qn[:, 0]))


def inter(s, e, a, b):
    dx1, dy1 = e[0] - s[0], e[1] - s[1]; dx2, dy2 = b[0] - a[0], b[1] - a[1]
    den = dx1 * dy2 - dy1 * dx2
    if abs(den) < 1e-15: return e
    t = ((a[0] - s[0]) * dy2 - (a[1] - s[1]) * dx2) / den
    return (s[0] + t * dx1, s[1] + t * dy1)


def clip_area(P, Q):
    """area of the intersection of two convex 2D polygons (Sutherland-Hodgman)"""
    def side(a, b, p): return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    if side(Q[0], Q[1], Q[2]) < 0: Q = Q[::-1]
    out = list(P)
    for i in range(len(Q)):
        a, b = Q[i], Q[(i + 1) % len(Q)]; inp = out; out = []
        if not inp: break
        s = inp[-1]
        for e in inp:
            if side(a, b, e) >= 0:
                if side(a, b, s) < 0: out.append(inter(s, e, a, b))
                out.append(e)
            elif side(a, b, s) >= 0: out.append(inter(s, e, a, b))
            s = e
    if len(out) < 3: return 0.0
    x = np.array([p[0] for p in out]); y = np.array([p[1] for p in out])
    return 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))


hits = {}; i = 0; N = len(order)
while i < N:
    j = i; k0 = tuple(qn[order[i]])
    while j < N and tuple(qn[order[j]]) == k0: j += 1
    grp = order[i:j]; i = j
    if len(grp) < 2: continue
    nn = n[grp[0]]; u = np.cross(nn, [0, 0, 1.0] if abs(nn[2]) < 0.9 else [1.0, 0, 0]); u /= np.linalg.norm(u); v = np.cross(nn, u)
    P2 = np.stack([T[grp] @ u, T[grp] @ v], axis=2)
    lo = P2.min(1); hi = P2.max(1); dg = d[grp]; s0 = 0
    for a in range(len(grp)):
        while dg[a] - dg[s0] > TOL: s0 += 1
        if s0 >= a: continue
        b = np.arange(s0, a)
        ox = np.minimum(hi[b, 0], hi[a, 0]) - np.maximum(lo[b, 0], lo[a, 0]); oy = np.minimum(hi[b, 1], hi[a, 1]) - np.maximum(lo[b, 1], lo[a, 1])
        for c in b[(ox > 0) & (oy > 0) & (ox * oy > MIN_AREA * 0.25)]:
            ta, tc = grp[a], grp[c]
            if PER_FILE and objs[O[ta]][1] != objs[O[tc]][1]: continue
            A_ = clip_area([tuple(p) for p in P2[a]], [tuple(p) for p in P2[c]])
            if A_ <= 1e-6: continue
            key = (min(O[ta], O[tc]), max(O[ta], O[tc]), tuple(np.round(nn, 2)), round(float(dg[a]), 2), "|".join(sorted((M[ta], M[tc]))))
            h = hits.setdefault(key, [0.0, T[ta].mean(0)]); h[0] += A_

rows = sorted(((v[0], k, v[1]) for k, v in hits.items() if v[0] > MIN_AREA), key=lambda r: -r[0])
for area, (a, b, nn, dd, mats), loc in rows[:NLIST]:
    print(f"OVERLAP {objs[a][0]} | {objs[b][0]}  mats {mats}  n=({nn[0]:+.2f},{nn[1]:+.2f},{nn[2]:+.2f})  area {area:.4f} m2  "
          f"at ({loc[0]:.2f}, {loc[1]:.2f}, {loc[2]:.2f})")
print("OVERLAP_TOTAL", len(rows), "area %.3f m2" % sum(r[0] for r in rows))
sys.exit(1 if rows else 0)
