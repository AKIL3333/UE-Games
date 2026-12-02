"""rigify_test.py (Blender -b --factory-startup -P rigify_test.py -- <rigged glb> <out dir> [proxy|direct] [voxel m])
Rigify (GPL, bundled with Blender) on a generated or scanned character that already has a (weak) auto-rig.
The same mesh is rigged again with Rigify: the human metarig (with fingers) is fitted to the joints the source rig has, every
bone keeps the metarig's roll convention, elbows and knees get a small pre-bend so the IK plane is defined, Rigify generates
its control rig with pole vectors on, and the mesh is bound with proxy weights (default: bone heat on a voxel-remeshed copy,
copied back) or, with `direct`, Blender's automatic (bone heat) weights on the mesh itself.
Checks (RIG CHECK lines, each PASS or FAIL): fingers fitted and curling toward the palm, pole targets in the bend plane, an IK
sweep of hands and feet with no elbow or knee flips, unweighted vertices, every finger bone owning its own skin (no fingers
fused in the proxy). Renders: the source rig and Rigify posed the same
way (arms up, deep elbow + knee bend, squat), and a hand close-up open and in a fist.

Input: a GLB with one armature. Every mesh it deforms (body, clothes, hair, eyes) is joined into one first; unrigged props
are ignored. Source bones are found by name in Meshy/Mixamo style (Hips, LeftForeArm, LeftHandIndex1), UE style (pelvis,
lowerarm_l, index_01_l) or 3ds Max Biped style (Bip01 L Forearm, Bip01 L Finger1); spine bones are ordered by height. Add
names to ROLES / FINGER_NAMES for other rigs. A source with no finger bones gets mitten hands (the basic metarig) and a
FAIL line: place finger joints first if the hands will ever be posed."""
import bpy, bmesh, sys, os, re, time, math, addon_utils
from mathutils import Vector, Matrix, geometry
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = a[0], a[1]
os.makedirs(OUT, exist_ok=True)
addon_utils.enable("rigify", default_set=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("rigify", default_set=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=SRC)
arms = [o for o in sc.objects if o.type == "ARMATURE"]
if not arms:
    raise SystemExit("RIG ERROR: %s has no armature. This script re-rigs a character that already has a (weak) rig; "
                     "rig it first (e.g. an auto-rigger), then run it again." % SRC)
marm = arms[0]
# the meshes this armature deforms: body, clothes, hair cards, eyes. Unrigged props (spheres, stands) are left out.
skinned = [o for o in sc.objects if o.type == "MESH" and (o.parent == marm or any(
    m.type == "ARMATURE" and m.object == marm for m in o.modifiers))]
if not skinned:
    raise SystemExit("RIG ERROR: no mesh in %s is parented to or deformed by the armature '%s'." % (SRC, marm.name))
mmesh = max(skinned, key=lambda o: len(o.data.vertices))
if len(skinned) > 1:
    joined = [o.name for o in skinned]
    bpy.ops.object.select_all(action="DESELECT")
    for o in skinned:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mmesh
    bpy.ops.object.join()
    print("RIG joined %d skinned meshes into one: %s" % (len(joined), ", ".join(joined)))
marm.name = "SourceRig"; mmesh.name = "SourceBody"
if marm.animation_data:
    marm.animation_data.action = None
for pb in marm.pose.bones:
    pb.matrix_basis = Matrix()
bpy.context.view_layer.update()
CHECKS = []


def check(name, ok, detail):
    CHECKS.append((name, ok))
    print("RIG CHECK %s %s: %s" % (name, "PASS" if ok else "FAIL", detail))


def norm(n):
    """'mixamorig:LeftForeArm' -> 'leftforearm', 'Bip01 L Forearm' -> 'bip01_l_forearm', 'lowerarm_l' -> 'lowerarm_l'."""
    return re.sub(r"[ .\-]+", "_", n.split(":")[-1].strip().lower())


# role -> accepted source names (normalized), Meshy/Mixamo, UE, Bip01. {S} = left/right, {s} = l/r.
ROLES = {
    "Hips": ["hips", "pelvis", "bip01_pelvis"],
    "neck": ["neck", "neck_01", "bip01_neck"],
    "Head": ["head", "bip01_head"],
    "head_end": ["head_end", "headtop_end", "bip01_headnub"],
    "{S}Shoulder": ["{S}shoulder", "clavicle_{s}", "bip01_{s}_clavicle"],
    "{S}Arm": ["{S}arm", "upperarm_{s}", "bip01_{s}_upperarm"],
    "{S}ForeArm": ["{S}forearm", "lowerarm_{s}", "bip01_{s}_forearm"],
    "{S}Hand": ["{S}hand", "hand_{s}", "bip01_{s}_hand"],
    "{S}UpLeg": ["{S}upleg", "thigh_{s}", "bip01_{s}_thigh"],
    "{S}Leg": ["{S}leg", "calf_{s}", "bip01_{s}_calf"],
    "{S}Foot": ["{S}foot", "foot_{s}", "bip01_{s}_foot"],
    "{S}ToeBase": ["{S}toebase", "ball_{s}", "bip01_{s}_toe0"],
}
# finger -> joint 1..4 name patterns (4 = the end bone, optional). {F} Mixamo name, {n} Biped finger number.
FINGERS = (("thumb", "Thumb", 0), ("index", "Index", 1), ("middle", "Middle", 2), ("ring", "Ring", 3), ("pinky", "Pinky", 4))
FINGER_NAMES = {
    1: ["{S}hand{F}1", "{f}_01_{s}", "bip01_{s}_finger{n}"],
    2: ["{S}hand{F}2", "{f}_02_{s}", "bip01_{s}_finger{n}1"],
    3: ["{S}hand{F}3", "{f}_03_{s}", "bip01_{s}_finger{n}2"],
    4: ["{S}hand{F}4", "{f}_04_leaf_{s}", "{f}_04_{s}", "{f}_tip_{s}", "bip01_{s}_finger{n}nub"],     # _tip_: MakeHuman/MPFB
}
BY_NORM = {norm(b.name): b.name for b in marm.data.bones}
SRCN = {}         # role ("LeftForeArm") -> the source bone's real name
missing = []
for role, names in ROLES.items():
    for S, s in ((("Left", "l"), ("Right", "r")) if "{S}" in role else (("", ""),)):
        key = role.format(S=S)
        hit = next((BY_NORM[c] for c in (x.format(S=S.lower(), s=s) for x in names) if c in BY_NORM), None)
        if hit:
            SRCN[key] = hit
        elif role != "head_end":
            missing.append("%s (tried %s)" % (key, ", ".join(x.format(S=S.lower(), s=s) for x in names)))
spines = sorted((b for b in marm.data.bones if re.fullmatch(r"(bip01_)?spine\d*(_\d+)?", norm(b.name))),
                key=lambda b: (marm.matrix_world @ b.head_local).z)
if not spines:
    missing.append("spine (any bone named spine, Spine01, spine_02, Bip01 Spine1...)")
if missing:
    raise SystemExit("RIG ERROR: the source rig lacks bones this script needs. Missing: %s. Source bones: %s. Add this rig's "
                     "names to ROLES in rigify_test.py." % ("; ".join(missing), ", ".join(b.name for b in marm.data.bones)[:900]))
W = lambda n: marm.matrix_world @ marm.data.bones[n].head_local
J = {k: (W(n), marm.matrix_world @ marm.data.bones[n].tail_local) for k, n in SRCN.items()}
# three spine joints, low to high, whatever the rig calls them (Meshy counts down, Mixamo and UE count up)
sp = [marm.matrix_world @ b.head_local for b in spines]
for k, f in (("SpineLow", 0.0), ("SpineMid", 0.5), ("SpineHigh", 1.0)):
    i = f * (len(sp) - 1); lo = int(math.floor(i)); hi = min(lo + 1, len(sp) - 1)
    p = sp[lo].lerp(sp[hi], i - lo)
    J[k] = (p, p)
if "head_end" not in J:        # no end bone: the head bone's tail is the top of the head
    J["head_end"] = (J["Head"][1], J["Head"][1])
# finger joints: FJ[side][finger] = [p1, p2, p3, tip] (world)
FJ = {}
FJN = {}          # side -> finger -> the source bones' names (joints 1-3): saved for rigify_to_skeleton.py
for S, s in (("Left", "l"), ("Right", "r")):
    for f, F, n in FINGERS:
        pts = []; pnames = []
        for j in (1, 2, 3, 4):
            c = [x.format(S=S.lower(), s=s, f=f, F=F.lower(), n=n) for x in FINGER_NAMES[j]]
            hit = next((BY_NORM[x] for x in c if x in BY_NORM), None)
            pts.append(W(hit) if hit else None); pnames.append(hit)
        if None in pts[:3]:
            continue
        if pts[3] is None:      # no end bone: extrapolate the last segment
            pts[3] = pts[2] + (pts[2] - pts[1]) * 0.85
        FJ.setdefault(S, {})[f] = pts
        FJN.setdefault(S, {})[f] = pnames[:3]
HAS_FINGERS = all(len(FJ.get(S, {})) == 5 for S in ("Left", "Right"))
print("RIG source joints: %s; spine %s; fingers %s" % (", ".join("%s=%s" % (k, v) for k, v in SRCN.items()),
      [b.name for b in spines], {S: sorted(FJ.get(S, {})) for S in ("Left", "Right")}))
H = max(v.co.z for v in mmesh.data.vertices) - min(v.co.z for v in mmesh.data.vertices)
print("RIG source bones", len(marm.data.bones), "mesh verts", len(mmesh.data.vertices), "height approx", round(H, 2))
h = lambda n: J[n][0]
mid = lambda p, q: (p + q) * 0.5

# the character's facing, from heel to toe (the metarig faces -Y)
fwd = ((h("LeftToeBase") - h("LeftFoot")) + (h("RightToeBase") - h("RightFoot")))
fwd.z = 0
fwd = fwd.normalized() if fwd.length > 1e-6 else Vector((0, -1, 0))
back = -fwd
YAW = Vector((0, -1, 0)).rotation_difference(fwd).to_matrix()
LAT = fwd.cross(Vector((0, 0, 1))).normalized()
# the source rig's "Left" is the character's left; which world side that is comes from the rest joints, not the name
SIDE = {"L": LAT, "R": -LAT} if (h("LeftArm") - h("Hips")).dot(LAT) > 0 else {"L": -LAT, "R": LAT}
print("RIG facing", tuple(round(v, 2) for v in fwd))


def prebend(root, joint, end, toward, deg=6.0):
    """Move the middle joint so the chain bends at least `deg` toward `toward`: a straight chain leaves the IK plane (and so
    the pole) undefined, and the limb flips. Returns the new joint and how far it moved (m)."""
    ax = (end - root).normalized()
    t = toward - ax * toward.dot(ax)
    if t.length < 1e-6:
        return joint, 0.0
    t.normalize()
    foot = root + ax * (joint - root).dot(ax)
    have = (joint - foot).dot(t)
    need = (joint - root).length * math.sin(math.radians(deg))
    if have >= need:
        return joint, 0.0
    return joint + t * (need - have), need - have


OLDFIT = os.environ.get("RIG_OLDFIT") == "1"     # proof only: the old fit (no pre-bend, global rolls) to show the checks fire
for S in (() if OLDFIT else ("Left", "Right")):
    for r, j, e, tw in (("Arm", "ForeArm", "Hand", back), ("UpLeg", "Leg", "Foot", fwd)):
        new, moved = prebend(h(S + r), h(S + j), h(S + e), tw)
        if moved > 0:
            J[S + j] = (new, new)
            print("RIG pre-bend: %s%s moved %.1f cm %s so the IK plane is defined" % (S, j, moved * 100, "back" if tw is back else "forward"))

# ---- the same mesh for Rigify: a copy without the source skin, 1.0 m to the right
body = mmesh.copy(); body.data = mmesh.data.copy(); body.name = "RigifyBody"; sc.collection.objects.link(body)
for m in list(body.modifiers):
    body.modifiers.remove(m)
body.parent = None
body.matrix_world = mmesh.matrix_world.copy()
body.vertex_groups.clear()
SHIFT = Vector((1.0, 0, 0))

t0 = time.time()
bpy.ops.object.select_all(action="DESELECT")
if HAS_FINGERS:
    bpy.ops.object.armature_human_metarig_add()           # with fingers and palms (and a face rig, removed below)
else:
    bpy.ops.object.armature_basic_human_metarig_add()     # no fingers
meta = bpy.context.active_object; meta.name = "metarig"
bpy.ops.object.mode_set(mode="EDIT")
E = meta.data.edit_bones
# a game body rig: the face rig needs its own fitting (and its own skill); drop it
if "face" in E:
    kids = [b for b in E if b.name == "face" or any(p.name == "face" for p in b.parent_recursive)]
    for b in kids:
        E.remove(b)
    print("RIG removed the metarig's face rig (%d bones)" % len(kids))
# the metarig's own roll convention (its Z axes), kept through the fit: body bones turn with the facing, hand bones with the hand
Z0 = {b.name: b.z_axis.copy() for b in E}
HEADS0 = {b.name: b.head.copy() for b in E}


def hand_frame(wrist, idx, mid_, pinky, thumb_tip):
    a_ = (mid_ - wrist).normalized()
    n_ = (idx - wrist).cross(pinky - wrist).normalized()
    if n_.dot(thumb_tip - wrist) < 0:      # the palm faces the thumb's side
        n_ = -n_
    n_ = (n_ - a_ * n_.dot(a_)).normalized()
    return Matrix((a_, n_, a_.cross(n_))).transposed()


HAND_R = {}
for s, S in (("L", "Left"), ("R", "Right")):
    if HAS_FINGERS:
        m0 = hand_frame(HEADS0["hand." + s], HEADS0["f_index.01." + s], HEADS0["f_middle.01." + s], HEADS0["f_pinky.01." + s],
                        E["thumb.03." + s].tail)
        fj = FJ[S]
        m1 = hand_frame(h(S + "Hand"), fj["index"][0], fj["middle"][0], fj["pinky"][0], fj["thumb"][3])
        HAND_R[s] = m1 @ m0.transposed()
        HAND_R[s + "n"] = m1.col[1].copy()     # palmar normal
        HAND_R[s + "a"] = m1.col[0].copy()     # wrist to middle knuckle
        HAND_R[s + "k"] = m1.col[2].copy()     # the curl axis: a positive turn about it closes a finger toward the palm


def put(n, head, tail):
    if n in E:
        E[n].head = head; E[n].tail = tail


put("spine", h("Hips"), h("SpineLow")); put("spine.001", h("SpineLow"), h("SpineMid")); put("spine.002", h("SpineMid"), h("SpineHigh"))
put("spine.003", h("SpineHigh"), h("neck")); put("spine.004", h("neck"), mid(h("neck"), h("Head"))); put("spine.005", mid(h("neck"), h("Head")), h("Head"))
put("spine.006", h("Head"), h("head_end"))
for s, S in (("L", "Left"), ("R", "Right")):
    put("shoulder." + s, h(S + "Shoulder"), h(S + "Arm"))
    put("upper_arm." + s, h(S + "Arm"), h(S + "ForeArm"))
    put("forearm." + s, h(S + "ForeArm"), h(S + "Hand"))
    if HAS_FINGERS:
        fj = FJ[S]
        knuckles = [fj[f][0] for f in ("index", "middle", "ring", "pinky")]
        put("hand." + s, h(S + "Hand"), h(S + "Hand").lerp(sum(knuckles, Vector()) / 4, 0.7))
        for k, f in enumerate(("index", "middle", "ring", "pinky")):
            put("palm.0%d.%s" % (k + 1, s), h(S + "Hand").lerp(fj[f][0], 0.4), fj[f][0])
        for f, mf in (("thumb", "thumb"), ("index", "f_index"), ("middle", "f_middle"), ("ring", "f_ring"), ("pinky", "f_pinky")):
            for j in range(3):
                put("%s.0%d.%s" % (mf, j + 1, s), fj[f][j], fj[f][j + 1])
    else:
        hand_dir = (h(S + "Hand") - h(S + "ForeArm")).normalized()
        put("hand." + s, h(S + "Hand"), h(S + "Hand") + hand_dir * 0.09)
    put("thigh." + s, h(S + "UpLeg"), h(S + "Leg"))
    put("shin." + s, h(S + "Leg"), h(S + "Foot"))
    put("foot." + s, h(S + "Foot"), h(S + "ToeBase"))
    put("toe." + s, h(S + "ToeBase"), h(S + "ToeBase") + (h(S + "ToeBase") - h(S + "Foot")).normalized() * 0.06)
    f = h(S + "Foot")
    lat = fwd.cross(Vector((0, 0, 1))).normalized()
    if "heel.02." + s in E:      # across the heel, at the ground, a little behind the ankle
        hc = Vector((f.x, f.y, 0.0)) + back * 0.05
        E["heel.02." + s].head = hc - lat * 0.04; E["heel.02." + s].tail = hc + lat * 0.04
    hip_side = 1 if (h(S + "UpLeg") - h("Hips")).dot(lat) > 0 else -1
    put("pelvis." + s, h("Hips"), h("Hips") + lat * 0.1 * hip_side + back * 0.05 + Vector((0, 0, 0.12)))
# rolls: the metarig's convention carried through the fit (calculate_roll(GLOBAL_POS_Z) is undefined for vertical bones,
# which is how knees and spines end up with a random twist and IK flips)
HAND_BONES = ("hand.", "palm.", "thumb.", "f_index.", "f_middle.", "f_ring.", "f_pinky.")
if OLDFIT:
    bpy.ops.armature.select_all(action="SELECT"); bpy.ops.armature.calculate_roll(type="GLOBAL_POS_Z")
    bpy.ops.armature.select_all(action="DESELECT")
    for n in ("upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"):
        E[n].select = True
    bpy.ops.armature.calculate_roll(type="GLOBAL_NEG_Y")
for b in ([] if OLDFIT else E):
    if b.name not in Z0:
        continue
    s = b.name[-1]
    if HAS_FINGERS and b.name.startswith(HAND_BONES) and s in "LR":
        b.align_roll(HAND_R[s] @ Z0[b.name])
    else:
        b.align_roll(YAW @ Z0[b.name])
bpy.ops.object.mode_set(mode="OBJECT")
t_fit = time.time() - t0

if HAS_FINGERS:
    # the fit is right when every finger's metarig chain sits on the source joints
    err = max((meta.matrix_world @ meta.data.bones["%s.0%d.%s" % (mf, j + 1, s)].head_local - FJ[S][f][j]).length
              for s, S in (("L", "Left"), ("R", "Right"))
              for f, mf in (("thumb", "thumb"), ("index", "f_index"), ("middle", "f_middle"), ("ring", "f_ring"), ("pinky", "f_pinky"))
              for j in range(3))
    check("fingers_fitted", err < 0.002, "30 finger joints on the source joints, worst %.2f mm" % (err * 1000))
else:
    check("fingers_fitted", False, "the source rig has no (complete) finger bones: mitten hands. Fingers cannot be posed or "
          "gripped; add finger joints to the source (or place the metarig's by hand) if the hands will be seen")

t1 = time.time()
bpy.ops.pose.rigify_generate()
rig = bpy.data.objects.get("rig") or next(o for o in sc.objects if o.type == "ARMATURE" and o.name.startswith("RIG"))
t_gen = time.time() - t1
nb = len(rig.data.bones); ndef = [b for b in rig.data.bones if b.name.startswith("DEF-")]
print("RIG rigify generated in %.1fs (fit %.1fs): %d bones, %d DEF (deform) bones, controls %d" % (t_gen, t_fit, nb, len(ndef), sum(1 for b in rig.data.bones if not b.name.startswith(("DEF-", "ORG-", "MCH-")))))
roots = [b.name for b in ndef if not (b.parent and b.parent.name.startswith("DEF-"))]
print("RIG DEF bones whose parent is not a DEF bone (a game export needs one DEF tree):", len(roots), roots[:12])
# bind. MODE=direct: Blender's automatic (bone heat) weights straight on the generated mesh. MODE=proxy (the usual fix for
# meshes made of many overlapping shells): bone heat on a watertight voxel-remeshed copy, then the weights copied onto the real
# mesh by nearest-surface interpolation (Data Transfer).
MODE = a[2] if len(a) > 2 else "proxy"
VOXEL = float(a[3]) if len(a) > 3 else 0.012
t2 = time.time()


def bind_auto(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")


def islands(bm):
    """Connected vertex sets of a bmesh (lists of vertex indices)."""
    bm.verts.ensure_lookup_table()
    seen = bytearray(len(bm.verts)); out = []
    for v0 in bm.verts:
        if seen[v0.index]:
            continue
        seen[v0.index] = 1; st = [v0]; comp = []
        while st:
            v = st.pop(); comp.append(v.index)
            for e in v.link_edges:
                w = e.other_vert(v)
                if not seen[w.index]:
                    seen[w.index] = 1; st.append(w)
        out.append(comp)
    return out


def islands_of(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); out = islands(bm); bm.free()
    return out


def cap_holes(bm):
    """Close every open boundary loop with a fan from its centre. A voxel remesh fills only closed shells: an open one (clothes,
    a body whose parts under the clothes were deleted, as MakeHuman/MPFB exports do) has no inside and vanishes from it."""
    bm.verts.ensure_lookup_table()
    bnd = [e for e in bm.edges if e.is_boundary]
    at = {}
    for e in bnd:
        for v in e.verts:
            at.setdefault(v.index, []).append(e)
    used = set(); loops = []
    for e0 in bnd:
        if e0.index in used:
            continue
        used.add(e0.index)
        start, v = e0.verts[0].index, e0.verts[1].index
        loop = [start]
        while v != start:
            loop.append(v)
            nxt = next((e for e in at[v] if e.index not in used), None)
            if nxt is None:
                break
            used.add(nxt.index)
            v = nxt.other_vert(bm.verts[v]).index
        if len(loop) >= 3:
            loops.append([bm.verts[i] for i in loop])
    for vs in loops:
        c = bm.verts.new(sum((x.co for x in vs), Vector()) / len(vs))
        for i in range(len(vs)):
            try:
                bm.faces.new((vs[i], vs[(i + 1) % len(vs)], c))
            except ValueError:      # the face exists already
                pass
    return len(loops)


def drop_bad_islands(ob):
    """Bone heat solves one system for the whole mesh. One bad island makes it fail for EVERY bone ("failed to find solution"):
    a voxel crumb (what is left of hair cards, lashes and open sheets) or an island where no vertex sees its nearest deform
    bone (bone heat only takes heat from a bone in sight). Used only after a failed solve: crumbs under 1 % of the proxy and
    blind islands are removed, and their real vertices get weights from the nearest kept surface by the transfer (a dropped
    fingertip crumb would leave that fingertip behind, so a solve that works keeps them). Returns (islands, dropped, verts)."""
    inv = ob.matrix_world.inverted()
    segs = [(inv @ (rig.matrix_world @ b.head_local), inv @ (rig.matrix_world @ b.tail_local)) for b in rig.data.bones if b.use_deform]
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    comps = islands(bm); eps = 0.25 * VOXEL; kill = []
    for comp in comps:
        if len(comp) < 0.01 * len(bm.verts):
            kill.append(comp)
            continue
        seen_ = False
        for i in comp[::max(1, len(comp) // 64)]:
            co = bm.verts[i].co
            best = None
            for a_, b_ in segs:
                q, t = geometry.intersect_point_line(co, a_, b_)
                q = a_ if t < 0 else b_ if t > 1 else q
                if best is None or (q - co).length < (best - co).length:
                    best = q
            d = best - co
            if d.length < 2 * eps or bvh.ray_cast(co + d.normalized() * eps, d.normalized(), d.length - eps)[0] is None:
                seen_ = True
                break
        if not seen_:
            kill.append(comp)
    if kill:
        bmesh.ops.delete(bm, geom=[bm.verts[i] for comp in kill for i in comp], context="VERTS")
        bm.to_mesh(ob.data)
    bm.free()
    return len(comps), len(kill), sum(len(c) for c in kill)


far = 0
if MODE == "direct":
    bind_auto(body)
else:
    proxy = body.copy(); proxy.data = body.data.copy(); proxy.name = "WeightProxy"; sc.collection.objects.link(proxy)
    bm = bmesh.new(); bm.from_mesh(proxy.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4 * H)     # importers split vertices at UV seams: false holes
    ncap = cap_holes(bm)
    bm.to_mesh(proxy.data); bm.free()
    rm = proxy.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = VOXEL
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier="remesh")
    print("RIG proxy: capped %d open boundary loops, voxel %.3f m -> %d verts in %d islands" % (
        ncap, VOXEL, len(proxy.data.vertices), len(islands_of(proxy))))
    bind_auto(proxy)
    pun = sum(1 for v in proxy.data.vertices if not any(g.weight > 0.001 for g in v.groups))
    print("RIG proxy bone heat: %d of %d proxy verts got no weight" % (pun, len(proxy.data.vertices)))
    if pun > 0.005 * len(proxy.data.vertices):      # the solve failed: unbind, drop the islands that break it, bind again
        mw = proxy.matrix_world.copy(); proxy.parent = None; proxy.matrix_world = mw
        for m in list(proxy.modifiers):
            proxy.modifiers.remove(m)
        proxy.vertex_groups.clear()
        nisl, ndrop, vdrop = drop_bad_islands(proxy)
        bind_auto(proxy)
        pun = sum(1 for v in proxy.data.vertices if not any(g.weight > 0.001 for g in v.groups))
        print("RIG proxy bone heat again after dropping %d of %d islands (%d verts: crumbs under 1 %% or blind to their nearest "
              "bone): %d of %d proxy verts got no weight" % (ndrop, nisl, vdrop, pun, len(proxy.data.vertices)))
    # a proxy that lost part of the body still weights every vertex (from the nearest surface it kept), so count the real
    # vertices far from it: they took their weights from the wrong part
    T = proxy.matrix_world.inverted() @ body.matrix_world
    pbvh = BVHTree.FromPolygons([v.co for v in proxy.data.vertices], [f.vertices[:] for f in proxy.data.polygons])
    far = sum(1 for v in body.data.vertices if pbvh.find_nearest(T @ v.co, 0.04 * H)[0] is None)
    # the real mesh: armature-parented with empty groups, then the proxy's weights transferred
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_NAME")
    dt = body.modifiers.new("wt", "DATA_TRANSFER"); dt.object = proxy
    dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}; dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_move_to_index(modifier="wt", index=0)
    bpy.ops.object.datalayout_transfer(modifier="wt")
    bpy.ops.object.modifier_apply(modifier="wt")
    proxy.hide_render = True; proxy.hide_viewport = True
t_bind = time.time() - t2
empty = [vg.name for vg in body.vertex_groups if vg.name.startswith("DEF-")]
unweighted = sum(1 for v in body.data.vertices if not any(g.weight > 0.001 for g in v.groups))
print("RIG %s bind %.1fs: %d DEF groups, %d of %d vertices got no weight" % (MODE, t_bind, len(empty), unweighted, len(body.data.vertices)))
nvb = len(body.data.vertices)
check("weights", unweighted <= 0.005 * nvb and far <= 0.005 * nvb, "%d of %d vertices unweighted, %d over %.0f cm from the proxy "
      "(target under 0.5 %% each)" % (unweighted, nvb, far, 4 * H))
# each finger bone must own its own skin: a voxel too coarse for the hand joins two fingers in the proxy, and the neighbour
# takes the whole skin (a MakeHuman cast at 0.012 m: DEF-f_pinky.02/.03 owned 0 vertices on all five, the little finger rode
# along with the ring finger). Count the vertices each finger DEF bone weights most.
_gn = {g.index: g.name for g in body.vertex_groups}
_own = {}
for v in body.data.vertices:
    if v.groups:
        _e = max(v.groups, key=lambda e: e.weight); _own[_gn[_e.group]] = _own.get(_gn[_e.group], 0) + 1
_fused = []
for s in "LR":
    for f in ("thumb", "f_index", "f_middle", "f_ring", "f_pinky"):
        for j in (1, 2, 3):
            n = "DEF-%s.0%d.%s" % (f, j, s)
            if n in body.vertex_groups and _own.get(n, 0) < 15:
                _fused.append("%s=%d" % (n[4:], _own.get(n, 0)))
check("fingers_own_skin", not _fused, ("every finger bone owns at least 15 vertices" if not _fused else
      "bones owning almost no skin (fingers fused in the proxy; bind again with a finer voxel, e.g. %.3f): %s" % (VOXEL / 2, ", ".join(_fused))))
meta.hide_render = True; meta.hide_viewport = True
rig.location += SHIFT          # the bound body is the rig's child: it moves with it
bpy.context.view_layer.update()
PB = rig.pose.bones
G = lambda n: rig.matrix_world @ PB[n].head        # posed world head
GT = lambda n: rig.matrix_world @ PB[n].tail


def reset(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()


LIMBS = (("upper_arm", "forearm", "hand", "upper_arm_ik_target", "hand_ik", back),
         ("thigh", "shin", "foot", "thigh_ik_target", "foot_ik", fwd))
# ---- pole vectors: on, and placed in the plane the limb bends in
for s in "LR":
    for p in ("upper_arm_parent.", "thigh_parent."):
        if p + s in PB:
            PB[p + s]["pole_vector"] = True
            PB[p + s]["IK_FK"] = 0.0                    # 0 = IK
bpy.context.view_layer.update()
worst = 0.0
for s in "LR":
    for r, j, e, pole, _ik, _tw in LIMBS:
        A, Bj, C = G("ORG-%s.%s" % (r, s)), G("ORG-%s.%s" % (j, s)), G("ORG-%s.%s" % (e, s))
        ax = (C - A).normalized(); bend = (Bj - A) - ax * (Bj - A).dot(ax)
        pv = (G("%s.%s" % (pole, s)) - Bj); pv = pv - ax * pv.dot(ax)
        ang = math.degrees(bend.angle(pv)) if bend.length > 1e-6 and pv.length > 1e-6 else 180.0
        worst = max(worst, ang)
        print("RIG pole %s.%s: %.1f deg off the bend plane, %.0f cm from the limb line" % (pole, s, ang, pv.length * 100))
check("poles", worst < 15.0, "pole targets within %.1f deg of each limb's bend direction (target under 15)" % worst)


# ---- IK sweep: move each hand and foot IK control along a path; the elbow / knee must never flip round the limb's line
def swivel(r, j, e, s, ref):
    A, Bj, C = G("ORG-%s.%s" % (r, s)), G("ORG-%s.%s" % (j, s)), G("ORG-%s.%s" % (e, s))
    ax = (C - A).normalized()
    b = (Bj - A) - ax * (Bj - A).dot(ax)
    rf = ref - ax * ref.dot(ax)
    if b.length < 1e-6 or rf.length < 1e-6:
        return 0.0, (C - A).length
    ang = math.degrees(rf.angle(b))
    if rf.cross(b).dot(ax) < 0:
        ang = -ang
    return ang, (C - A).length


def sweep(pole_on, sub):
    """Each hand and foot IK control is moved along a path, `sub` steps per leg of the path. Returns {limb: (worst swivel step
    in deg, worst elbow/knee step in cm)}. A smooth limb's worst step halves when the steps halve; a flip does not."""
    for s in "LR":
        for p in ("upper_arm_parent.", "thigh_parent."):
            PB[p + s]["pole_vector"] = pole_on
            PB[p + s]["IK_Stretch"] = 0.0      # game skeletons: no stretch (bone scale exports badly)
    bpy.context.view_layer.update()
    res = {}
    for s in "LR":
        out = SIDE[s]
        for r, j, e, _pole, ik, tw in LIMBS:
            L = (h("LeftArm") - h("LeftHand")).length if r == "upper_arm" else (h("LeftUpLeg") - h("LeftFoot")).length
            n = ik + "." + s
            if r == "upper_arm":     # reach forward low, forward high, across the chest, out to the side, overhead
                path = [fwd * 0.45 * L + Vector((0, 0, 0.35 * L)), fwd * 0.6 * L + Vector((0, 0, 0.75 * L)),
                        fwd * 0.4 * L - out * 0.5 * L + Vector((0, 0, 0.6 * L)), out * 0.45 * L + Vector((0, 0, 0.5 * L)),
                        out * 0.2 * L + Vector((0, 0, 1.0 * L)), Vector()]
            else:                    # step forward, lift the knee, step out, step back
                path = [fwd * 0.3 * L + Vector((0, 0, 0.05 * L)), fwd * 0.25 * L + Vector((0, 0, 0.35 * L)),
                        out * 0.25 * L + Vector((0, 0, 0.05 * L)), -fwd * 0.2 * L + Vector((0, 0, 0.1 * L)), Vector()]
            pts = []
            for k in range(len(path)):
                a0 = path[k - 1] if k else Vector(); a1 = path[k]
                pts += [a0.lerp(a1, (t + 1) / sub) for t in range(sub)]
            rest = PB[n].matrix.copy()
            base = (rig.matrix_world @ rest).translation
            prev = None; wr = 0.0; ws = 0.0
            for d in pts:
                m = (rig.matrix_world @ rest).copy(); m.translation = base + d
                PB[n].matrix = rig.matrix_world.inverted() @ m
                bpy.context.view_layer.update()
                ang, _ = swivel(r, j, e, s, tw)
                el, en = G("ORG-%s.%s" % (j, s)), G("ORG-%s.%s" % (e, s))
                if prev is not None:
                    wr = max(wr, (el - prev[0]).length * 100)
                    ws = max(ws, abs((ang - prev[2] + 180) % 360 - 180))
                prev = (el, en, ang)
            PB[n].matrix = rest
            bpy.context.view_layer.update()
            res["%s.%s" % (j, s)] = (ws, wr)
    return res


SW = {}
for pole_on, sub in ((False, 24), (True, 24), (True, 48)):
    SW[(pole_on, sub)] = sweep(pole_on, sub)
    print("RIG IK sweep, pole_vector %s, %d steps per leg: %s" % (pole_on, sub, "; ".join(
        "%s worst swivel step %.1f deg (elbow/knee %.1f cm)" % (k, v[0], v[1]) for k, v in SW[(pole_on, sub)].items())))
flips = [k for k in SW[(True, 24)] if not (SW[(True, 48)][k][0] < 3.0 or SW[(True, 48)][k][0] <= 0.7 * SW[(True, 24)][k][0])]
check("ik_sweep", not flips, "with poles on, every elbow and knee swivels smoothly: halving the steps shrinks the worst step "
      "(%s)%s" % (", ".join("%s %.1f->%.1f deg" % (k, SW[(True, 24)][k][0], SW[(True, 48)][k][0]) for k in SW[(True, 24)]),
                  "; FLIPS at " + ", ".join(flips) if flips else ""))
for s in "LR":
    for p in ("upper_arm_parent.", "thigh_parent."):
        PB[p + s]["pole_vector"] = True
bpy.context.view_layer.update()

# ---- fingers: every finger's master control curls it toward the palm (the roll is right), and a fist renders cleanly
FMS = [m for m in ("thumb.01_master", "f_index.01_master", "f_middle.01_master", "f_ring.01_master", "f_pinky.01_master")]


def fist(amount):
    for s in "LR":
        for m in FMS:
            if m + "." + s in PB:
                PB[m + "." + s].scale = (1.0, 1.0 - 0.6 * amount, 1.0)
                PB[m + "." + s].rotation_quaternion = Matrix.Rotation(math.radians(55 * amount), 4, "X").to_quaternion()
    bpy.context.view_layer.update()


def bends(s, f):
    """Each joint's bend (deg) about the hand's curl axis, the first against the hand: + closes toward the palm."""
    prev, out = HAND_R[s + "a"], []
    for j in (1, 2, 3):
        d = (GT("DEF-%s.0%d.%s" % (f, j, s)) - G("DEF-%s.0%d.%s" % (f, j, s))).normalized()
        out.append(math.degrees(math.atan2(prev.cross(d).dot(HAND_R[s + "k"]), prev.dot(d))))
        prev = d
    return out


if HAS_FINGERS:
    # Each joint must bend toward the palm. (Where the fingertip moves is no test: a finger already curled at rest, as
    # MakeHuman's are, folds its tip back toward the knuckles in a fist, away from the palm's plane.) The thumb: its tip
    # moves across the palm, toward the little finger.
    good, total, detail = 0, 0, []
    for s, S in (("L", "Left"), ("R", "Right")):
        for m, f in zip(FMS, ("thumb", "f_index", "f_middle", "f_ring", "f_pinky")):
            fist(0.0); t0_ = GT("DEF-%s.03.%s" % (f, s)) - G("DEF-hand.%s" % s); b0 = bends(s, f)
            fist(1.0); t1_ = GT("DEF-%s.03.%s" % (f, s)) - G("DEF-hand.%s" % s); b1 = bends(s, f)
            total += 1
            if f == "thumb":
                mv = (t1_ - t0_).dot((FJ[S]["pinky"][0] - FJ[S]["index"][0]).normalized())
                good += mv > 0.005
                detail.append("%s.%s tip %+.1f cm" % (f, s, mv * 100))
            else:
                db = [y - x for x, y in zip(b0, b1)]
                good += all(x > 5.0 for x in db)
                detail.append("%s.%s %s" % (f, s, "/".join("%+.0f" % x for x in db)))
    fist(0.0)
    check("finger_curl", good == total, "%d of %d fingers close toward the palm with the master control: every joint bends "
          "palmward (deg per joint) and the thumb tip moves across the palm (%s)" % (good, total, ", ".join(detail)))

# ---- poses: each limb bone aimed along a world direction, on both rigs
def aim(arm, pbname, d):
    pb = arm.pose.bones[pbname]
    bpy.context.view_layer.update()
    m = pb.matrix.copy()
    cur = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
    dl = (arm.matrix_world.to_3x3().inverted() @ d).normalized()
    r = cur.rotation_difference(dl).to_matrix().to_4x4()
    head = m.translation
    pb.matrix = Matrix.Translation(head) @ r @ Matrix.Translation(-head) @ m
    bpy.context.view_layer.update()


reset(marm); reset(rig)
for s in "LR":
    for p in ("upper_arm_parent.", "thigh_parent."):
        if p + s in PB:
            PB[p + s]["IK_FK"] = 1.0           # 1 = FK: the FK controls drive the limbs
            PB[p + s]["pole_vector"] = True
up, dn = Vector((0, 0, 1)), Vector((0, 0, -1))
fw = fwd
side = SIDE
POSES = {
    "arms_up": {"upper": lambda s: (side[s] * 0.35 + up).normalized(), "fore": lambda s: (side[s] * 0.2 + up).normalized(),
                "thigh": lambda s: dn, "shin": lambda s: dn},
    "deep_bend": {"upper": lambda s: (fw + dn * 0.3).normalized(), "fore": lambda s: (up * 0.9 - fw * 0.35).normalized(),
                  "thigh": lambda s: (fw + dn * 0.1).normalized(), "shin": lambda s: (dn - fw * 0.9).normalized()},
    "squat": {"upper": lambda s: (fw + side[s] * 0.2).normalized(), "fore": lambda s: fw,
              "thigh": lambda s: (fw * 0.9 + dn * 0.45 + side[s] * 0.25).normalized(), "shin": lambda s: (dn + fw * 0.15).normalized()},
}
MB = {"upper": "{S}Arm", "fore": "{S}ForeArm", "thigh": "{S}UpLeg", "shin": "{S}Leg"}
RB = {"upper": "upper_arm_fk.{s}", "fore": "forearm_fk.{s}", "thigh": "thigh_fk.{s}", "shin": "shin_fk.{s}"}

# stage
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 38
c = h("Hips") + SHIFT * 0.5
cam.location = c + fwd * 5.0 + Vector((0, 0, 0.1))
cam.rotation_euler = (-fwd).to_track_quat("-Z", "Y").to_euler()
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 3.5; sun.rotation_euler = (math.radians(55), 0, math.radians(-25))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.52, 0.56, 1)
fl = bpy.data.objects.new("floor", bpy.data.meshes.new("floor")); sc.collection.objects.link(fl)
fl.data.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
rig.data.display_type = "STICK"; marm.hide_render = True; rig.hide_render = True
for pname, P in [("rest", None)] + list(POSES.items()):
    reset(marm); reset(rig)
    for s in "LR":
        for p in ("upper_arm_parent.", "thigh_parent."):
            PB[p + s]["IK_FK"] = 1.0
    if P:
        for s, S in (("L", "Left"), ("R", "Right")):
            for part in ("upper", "fore", "thigh", "shin"):
                d = P[part](s)
                aim(marm, SRCN[MB[part].format(S=S)], d)
                aim(rig, RB[part].format(s=s), d)
    sc.render.filepath = os.path.join(OUT, "pose_%s.png" % pname)
    bpy.ops.render.render(write_still=True)
    print("RIG rendered", pname)
# hand close-up (the Rigify body's left hand, from the palm side): open, then a fist through the finger masters
if HAS_FINGERS:
    reset(rig)
    for s in "LR":
        for p in ("upper_arm_parent.", "thigh_parent."):
            PB[p + s]["IK_FK"] = 1.0
    hc = G("DEF-hand.L").lerp(GT("DEF-f_middle.03.L"), 0.5)
    nrm = HAND_R["Ln"]
    cam.location = hc + nrm * 0.45 + Vector((0, 0, 0.05)); cam.rotation_euler = (hc - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50
    sc.render.resolution_x, sc.render.resolution_y = 1000, 1000
    for nm, amt in (("hand_open", 0.0), ("hand_fist", 1.0)):
        fist(amt)
        sc.render.filepath = os.path.join(OUT, "%s.png" % nm)
        bpy.ops.render.render(write_still=True)
        print("RIG rendered", nm)
    fist(0.0)
# which source bone each part of the metarig was fitted on: rigify_to_skeleton.py puts the weights back onto those bones
import json
rig["source_bones"] = json.dumps({"roles": SRCN, "fingers": FJN, "spines": [b.name for b in spines]})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "rigify_test.blend"))
bad = [n for n, ok in CHECKS if not ok]
print("RIG RESULT %s: %d checks, failed: %s" % ("PASS" if not bad else "FAIL", len(CHECKS), ", ".join(bad) or "none"))
print("RIG done")
