"""rigify_to_skeleton.py: Rigify's proxy weights (rigify_test.py) put onto the character's OWN game skeleton, so every clip
made for that skeleton (walk, sit, talk, eat...) keeps playing, with Rigify's clean skinning.

blender -b --factory-startup -P rigify_to_skeleton.py -- <character.glb|.blend> <out>/rigify_test.blend <out.glb|.fbx> [--twist]

  <character>        the same rigged character rigify_test.py was given (its armature is the game skeleton)
  rigify_test.blend  what rigify_test.py saved (RIG RESULT PASS): RigifyBody, SourceRig, rig
  --twist            add a forearm twist bone per arm (lowerarm_twist_01_<s>, the forearm's lower half) when the skeleton has
                     none: the game turns it with part of the hand's roll, so a turned-over hand does not wring the wrist

How: the metarig was fitted onto this skeleton's joints, so each Rigify deform (DEF-) bone lies along one game bone. Each DEF
bone is matched to the game bone its length lies on (by position, so any naming works; the match is printed); Rigify's 70+
DEF groups are summed into those bones. Each game mesh vertex then takes the weights of the nearest point on Rigify's bound
body (rest pose, barycentric), keeps its 6 largest influences and is renormalised. Parts whose weights are all on the
head/neck (hair, brows, lashes, eyes, teeth, tongue) keep their own. Every non-cut-out material is exported OPAQUE.
Prints RIG2SKEL lines and one `RIG2SKEL RESULT PASS|FAIL` (fails on unweighted vertices, a DEF bone far from every game
bone, or a game mesh far from Rigify's body)."""
import bpy, sys, os, json
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index("--") + 1:]
CHAR, RIGBLEND, OUT = a[0], a[1], a[2]
TWIST = "--twist" in a
TW = "lowerarm_twist_01_%s"
if CHAR.lower().endswith(".blend"):
    bpy.ops.wm.open_mainfile(filepath=CHAR)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=CHAR)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
meshes = [o for o in sc.objects if o.type == "MESH" and o.find_armature() == arm]
problems = []

# ---- Rigify's bound body, the source rig it was fitted to, and the Rigify rig
with bpy.data.libraries.load(RIGBLEND, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("RigifyBody", "SourceRig", "rig")]
for o in dst.objects:
    sc.collection.objects.link(o)
RB = bpy.data.objects["RigifyBody"]; SR = bpy.data.objects["SourceRig"]; RR = bpy.data.objects["rig"]
for o in (RB, SR, RR):
    for pb in getattr(o.pose, "bones", []):
        pb.matrix_basis.identity()
bpy.context.view_layer.update()
RIGINV = RR.matrix_world.inverted()     # rigify_test.py moves the rig (and its body) 1 m aside for its renders

# ---- similarity transform: rigify blend (source rig space) -> this character's world, from the shared joints (Umeyama)
P, Q = [], []
for b in arm.data.bones:
    sb = SR.data.bones.get(b.name)
    if sb is not None:
        P.append(SR.matrix_world @ sb.head_local); Q.append(arm.matrix_world @ b.head_local)
if len(P) < 10:
    raise SystemExit("RIG2SKEL ERROR only %d bone names shared with the rigify_test source rig: give the same character" % len(P))
P = np.array(P); Q = np.array(Q)
mp, mq = P.mean(0), Q.mean(0); X, Y = P - mp, Q - mq
U, Sv, Vt = np.linalg.svd(Y.T @ X)
D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(U @ Vt))
R = U @ D @ Vt; s = (Sv * np.diag(D)).sum() / (X ** 2).sum(); t = mq - s * R @ mp
res = np.linalg.norm((s * (R @ P.T)).T + t - Q, axis=1)
height = np.ptp(Q[:, 2]) or np.ptp(Q).max()
print("RIG2SKEL align: %d joints, scale %.4f, worst %.2f %% of the height" % (len(P), s, 100 * res.max() / height))
if res.max() > 0.01 * height:
    problems.append("joints do not match the rigify_test source (worst %.1f %% of the height)" % (100 * res.max() / height))
to_game = lambda v: s * (R @ np.array(v)) + t

# ---- each DEF bone -> the game deform bone its length lies on (mean distance of 3 points along it to the bone's segment)
gdef = [b for b in arm.data.bones if b.use_deform] or list(arm.data.bones)
# a bone's segment runs from its head to its children's heads (their mean: a hand ends at the knuckles), not to its tail: an
# imported bone's tail is a guess (glTF stores none)
def _end(b):
    kids = [c for c in b.children if c.use_deform and (c.head_local - b.head_local).length > 1e-4]
    if not kids:
        return np.array(arm.matrix_world @ b.tail_local)
    return np.mean([np.array(arm.matrix_world @ c.head_local) for c in kids], axis=0)


seg = {b.name: (np.array(arm.matrix_world @ b.head_local), _end(b)) for b in gdef}


def seg_d(p, A, B):
    u = np.clip(np.dot(p - A, B - A) / max(np.dot(B - A, B - A), 1e-12), 0.0, 1.0)
    return np.linalg.norm(A + u * (B - A) - p)


def ancestor_map(b):
    """the game bone of the nearest DEF ancestor (Rigify parents DEF bones through ORG/MCH ones: DEF-x <- ORG-x)"""
    p = b.parent
    while p is not None:
        n = "DEF-" + p.name.split("-", 1)[-1]
        if n in emap:
            return emap[n]
        p = p.parent
    return None


# rigify_test.py saved which game bone each metarig part was fitted on (rig["source_bones"]): a palm goes to the hand, a
# finger joint to its finger bone, whatever the bones are called. Spine parts (Rigify has its own count) and anything not
# listed go by position, among the spine bones for the spine.
SB = json.loads(RR["source_bones"]) if "source_bones" in RR else None
PART_ROLE = {"shoulder": "{S}Shoulder", "upper_arm": "{S}Arm", "forearm": "{S}ForeArm", "hand": "{S}Hand", "palm": "{S}Hand",
             "thigh": "{S}UpLeg", "shin": "{S}Leg", "foot": "{S}Foot", "toe": "{S}ToeBase", "pelvis": "Hips"}


def by_role(n):
    if SB is None:
        return None
    base = n[4:]; S = "Left" if (base.endswith(".L") or ".L." in base) else "Right" if (base.endswith(".R") or ".R." in base) else ""
    part = base.split(".")[0]; num = base.split(".")[1] if "." in base else ""
    if part == "thumb" or part.startswith("f_"):
        f = "thumb" if part == "thumb" else part[2:]
        names = SB["fingers"].get(S, {}).get(f)
        return names[int(num) - 1] if names and num.isdigit() and names[int(num) - 1] in seg else None
    if part == "spine":
        if num == "":
            return SB["roles"].get("Hips")
        if num in ("004", "005"):
            return SB["roles"].get("neck")
        if num == "006":
            return SB["roles"].get("Head")
        return "spine?"
    r = PART_ROLE.get(part)
    return SB["roles"].get(r.format(S=S)) if r else None


emap, twist_src = {}, {}
for b in RR.data.bones:                     # parents before children
    if not b.use_deform:
        continue
    h, tl = to_game(b.head_local), to_game(b.tail_local)
    pts = [h + f * (tl - h) for f in (0.25, 0.5, 0.75)]
    rb = by_role(b.name)
    cand = [n for n in SB["spines"] if n in seg] if rb == "spine?" else [rb] if rb in seg else list(seg)
    best = min(cand, key=lambda n: sum(seg_d(p, *seg[n]) for p in pts))
    d = sum(seg_d(p, *seg[best]) for p in pts) / 3
    if d > 0.04 * height and rb is None:    # off the skeleton (breasts, a tail, cloth bones): follow the Rigify parent's bone
        anc = ancestor_map(b)
        if anc is None:
            problems.append("%s lies %.1f %% of the height from every game bone" % (b.name, 100 * d / height))
        else:
            print("RIG2SKEL %s lies off the skeleton (%.1f %% of the height): weights go to its parent's bone %s" % (
                b.name, 100 * d / height, anc))
            best = anc
    emap[b.name] = best
    side = "l" if b.name.endswith(".L") or ".L." in b.name else "r" if b.name.endswith(".R") or ".R." in b.name else ""
    if TWIST and b.name.startswith("DEF-forearm.") and b.name.endswith(".001") and side:
        emap[b.name] = TW % side; twist_src[side] = best
if SB is None:
    print("RIG2SKEL note: this rigify_test.blend has no source_bones map (an older rigify_test.py): matched by position only")
print("RIG2SKEL map:", ", ".join("%s>%s" % (k[4:], v) for k, v in sorted(emap.items())))

groups = sorted(set(emap.values()))
gi = {g: i for i, g in enumerate(groups)}
rv = np.array([to_game(RIGINV @ RB.matrix_world @ v.co) for v in RB.data.vertices])
W = np.zeros((len(rv), len(groups)), np.float32)
vgn = {g.index: g.name for g in RB.vertex_groups}
for v in RB.data.vertices:
    for e in v.groups:
        n = vgn[e.group]
        if n in emap and e.weight > 0:
            W[v.index, gi[emap[n]]] += e.weight
sw = W.sum(1, keepdims=True)
print("RIG2SKEL Rigify body: %d verts, %d unweighted" % (len(rv), int((sw[:, 0] <= 0).sum())))
W /= np.maximum(sw, 1e-9)
RB.data.calc_loop_triangles()
tris = np.array([lt.vertices[:] for lt in RB.data.loop_triangles])
bvh = BVHTree.FromPolygons([Vector(p) for p in rv], [tuple(x) for x in tris])


def bary(p, a_, b_, c_):
    v0, v1, v2 = b_ - a_, c_ - a_, p - a_
    d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-12:
        return np.array([1.0, 0.0, 0.0])
    v_ = (d11 * d20 - d01 * d21) / den; w_ = (d00 * d21 - d01 * d20) / den
    return np.clip(np.array([1 - v_ - w_, v_, w_]), 0, 1)


# the head and neck bones: the game bones the DEF head/neck bones went to
HEADSET = {emap[n] for n in emap if n.startswith(("DEF-spine.004", "DEF-spine.005", "DEF-spine.006"))}
gnames = {b.name for b in arm.data.bones}
for o in meshes:
    names = {g.index: g.name for g in o.vertex_groups}
    tot = headw = 0.0
    for v in o.data.vertices:
        for e in v.groups:
            if names.get(e.group) in gnames:
                tot += e.weight; headw += e.weight if names[e.group] in HEADSET else 0.0
    if tot > 0 and headw / tot > 0.99:
        print("RIG2SKEL %s: head-only part (%.1f %% on head/neck), keeps its own weights" % (o.name, 100 * headw / tot)); continue
    mw = o.matrix_world
    NW = np.zeros((len(o.data.vertices), len(groups)), np.float32); far = []
    for v in o.data.vertices:
        loc, nrm, fi, d = bvh.find_nearest(mw @ v.co)
        tri = tris[fi]
        bw = bary(np.array(loc), rv[tri[0]], rv[tri[1]], rv[tri[2]]); bw /= max(bw.sum(), 1e-9)
        NW[v.index] = bw[0] * W[tri[0]] + bw[1] * W[tri[1]] + bw[2] * W[tri[2]]
        far.append(d)
    drop = np.argsort(-NW, axis=1)[:, 6:]
    np.put_along_axis(NW, drop, 0.0, axis=1)
    NW[NW < 0.01] = 0.0
    NW /= np.maximum(NW.sum(1, keepdims=True), 1e-9)
    for g in list(o.vertex_groups):
        if g.name in gi or g.name in gnames:
            o.vertex_groups.remove(g)
    for g, j in gi.items():
        nz = np.nonzero(NW[:, j])[0]
        if len(nz):
            vg = o.vertex_groups.new(name=g)
            for i_ in nz:
                vg.add([int(i_)], float(NW[i_, j]), "REPLACE")
    far = np.array(far); unw = int((NW.sum(1) <= 0).sum()); nfar = int((far > 0.04 * height).sum())
    print("RIG2SKEL %s: %d verts, nearest Rigify skin median %.2f %% max %.2f %% of the height, unweighted %d, far %d" % (
        o.name, len(NW), 100 * np.median(far) / height, 100 * far.max() / height, unw, nfar))
    if unw or nfar > 0.005 * len(NW):
        problems.append("%s: %d unweighted, %d vertices far from Rigify's body" % (o.name, unw, nfar))

if TWIST:
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for sd, parent in twist_src.items():
        la = eb[parent]
        tb = eb.get(TW % sd) or eb.new(TW % sd)
        tb.head = la.head.lerp(la.tail, 0.5); tb.tail = la.tail.copy(); tb.roll = la.roll
        tb.parent = la; tb.use_connect = False; tb.use_deform = True
        print("RIG2SKEL twist bone %s under %s" % (TW % sd, parent))
    bpy.ops.object.mode_set(mode="OBJECT")

# drop the Rigify objects; every material that is not a cut-out exported OPAQUE (an alpha-linked skin came out as glTF
# alphaMode BLEND: blocky see-through hands, back faces showing through in EEVEE and in a translucent engine material)
for o in list(sc.objects):
    if o not in meshes and o != arm:
        bpy.data.objects.remove(o, do_unlink=True)
CUT = ("hair", "bob", "ponytail", "braid", "brow", "lash", "cornea", "high-poly", "low-poly")
for m in bpy.data.materials:
    if any(k in m.name.lower() for k in CUT) or not m.use_nodes:
        continue
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED" and n.inputs["Alpha"].is_linked:
            for l in list(n.inputs["Alpha"].links):
                m.node_tree.links.remove(l)
            n.inputs["Alpha"].default_value = 1.0
    m.blend_method = "OPAQUE"
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "DITHERED"
for o in sc.objects:
    o.select_set(o.type in ("ARMATURE", "MESH"))
bpy.context.view_layer.objects.active = arm
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
if OUT.lower().endswith(".fbx"):
    bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             bake_anim=True, mesh_smooth_type="FACE")
else:
    bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_format="GLB", export_animations=True, export_skins=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(OUT)[0] + "_rig2skel.blend", compress=True)
print("RIG2SKEL wrote", OUT)
print("RIG2SKEL RESULT %s%s" % ("PASS" if not problems else "FAIL: ", "; ".join(problems)))
