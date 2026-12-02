"""measure_radii.py: how thick each finger segment, the palm, the arms and the torso really are, measured from the skinned
mesh (the grip code needs them for contact and collision; a constant finger thickness lets thick fingers sink into objects).
For each bone: the 80th percentile distance from the bone's segment of the vertices weighted >= 0.5 to it. The palm: the
80th percentile distance of the hand bone's vertices from the plane through the knuckles. Written in cm as "<bone> <radius>".
blender -b --factory-startup -P measure_radii.py -- <character.glb> <out.txt>"""
import bpy, sys
import numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a[0])
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
# the mesh with the finger skin (a character split into body, clothes, hair... has several skinned meshes; the biggest can be
# the clothes): the one with the most vertices weighted to finger bones
def _finger_verts(o):
    gi = {g.index for g in o.vertex_groups if g.name.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky")}
    return sum(1 for v in o.data.vertices if any(g.group in gi and g.weight >= 0.5 for g in v.groups))
body = max((o for o in sc.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)), key=_finger_verts)
print("RADII skin mesh:", body.name)
for pb in arm.pose.bones:
    pb.matrix_basis.identity()
bpy.context.view_layer.update()
V = np.array([body.matrix_world @ v.co for v in body.data.vertices])
gi = {g.index: g.name for g in body.vertex_groups}
W = {}
for v in body.data.vertices:
    for g in v.groups:
        if g.weight >= 0.5:
            W.setdefault(gi[g.group], []).append(v.index)
# the arms' and the torso's OUTER surface: every skinned mesh except head-only parts (hair, brows, lashes, eyes, teeth: over
# 90 % of their weight on the head and neck). A character split into body and clothes (MakeHuman/MPFB deletes the body's skin
# under the clothes) measured on the body alone gave a cook's torso 4.4 x 3.2 cm (half depth x half width): the arm-in-torso
# limit then tested a stick, and the arms went through the shirt.
def _head_only(o):
    gn = {g.index: g.name for g in o.vertex_groups}; tot = hd = 0.0
    for v in o.data.vertices:
        for g in v.groups:
            tot += g.weight; hd += g.weight if gn[g.group].startswith(("head", "neck")) else 0.0
    return tot > 0 and hd / tot > 0.9
HAIR = ("hair", "bob0", "long0", "short0", "ponytail", "braid", "brow", "lash", "eye", "teeth", "tongue")    # long hair is
# weighted to the upper spine too, and hanging down the back it would make the chest look deeper than it is
OUTER = [o for o in sc.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers) and not _head_only(o)
         and not any(k in o.name.lower() for k in HAIR)]
print("RADII outer meshes (arms, torso):", ", ".join(o.name for o in OUTER))
VO, WO = [], {}
for o in OUTER:
    gio = {g.index: g.name for g in o.vertex_groups}
    for v in o.data.vertices:
        for g in v.groups:
            if g.weight >= 0.5:
                WO.setdefault(gio[g.group], []).append(len(VO))
        VO.append(o.matrix_world @ v.co)
VO = np.array(VO)
H = lambda n: np.array(arm.matrix_world @ arm.data.bones[n].head_local)
T = lambda n: np.array(arm.matrix_world @ arm.data.bones[n].tail_local)


def seg_dist(P, a_, b_):
    ab = b_ - a_; t = np.clip(((P - a_) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(P - (a_ + t[:, None] * ab), axis=1)


out = []
for side in "lr":
    for f in ("thumb", "index", "middle", "ring", "pinky"):
        for j in (1, 2, 3):
            n = "%s_0%d_%s" % (f, j, side)
            nxt = "%s_0%d_%s" % (f, j + 1, side) if j < 3 else "%s_tip_%s" % (f, side)
            if n not in W or n not in arm.data.bones:
                continue
            end = H(nxt) if nxt in arm.data.bones else T(n)
            out.append((n, np.percentile(seg_dist(V[W[n]], H(n), end), 80)))
            # the PAD side: how far the skin reaches from the bone toward the palm (what touches a held object). The all-round
            # bulk above is larger, and closing a finger until that bulk touches leaves a visible gap at the pad.
            hn_ = "hand_%s" % side
            k_ = [H("index_01_%s" % side), H("pinky_01_%s" % side)]
            nrm_ = np.cross(H("middle_01_%s" % side) - H(hn_), k_[0] - k_[1]); nrm_ /= np.linalg.norm(nrm_)
            th_ = H("thumb_03_%s" % side) - H(hn_)
            if nrm_ @ th_ < 0: nrm_ = -nrm_                      # palm side = the side the thumb folds to
            P_ = V[W[n]]; a_, b_ = H(n), end; ab_ = b_ - a_
            tt_ = np.clip(((P_ - a_) @ ab_) / max(ab_ @ ab_, 1e-12), 0, 1); rel_ = P_ - (a_ + tt_[:, None] * ab_)
            pad_ = rel_ @ nrm_
            out.append((n + "_pad", np.percentile(pad_[pad_ > 0], 90) if np.any(pad_ > 0) else np.percentile(seg_dist(P_, a_, b_), 80)))
    for n, nxt in (("upperarm_%s" % side, "lowerarm_%s" % side), ("lowerarm_%s" % side, "hand_%s" % side)):
        if n in WO:
            out.append((n, np.percentile(seg_dist(VO[WO[n]], H(n), H(nxt)), 80)))
    hn = "hand_%s" % side
    if hn in W:
        k = [H("index_01_%s" % side), H("middle_01_%s" % side), H("pinky_01_%s" % side)]
        nrm = np.cross(k[0] - H(hn), k[2] - H(hn)); nrm /= np.linalg.norm(nrm)
        out.append(("palm_%s" % side, np.percentile(np.abs((V[W[hn]] - H(hn)) @ nrm), 80)))
torso = [i for n in ("spine_01", "spine_02", "spine_03") if n in WO for i in WO[n]]
if torso:
    out.append(("torso", np.percentile(seg_dist(VO[torso], H("pelvis"), H("neck_01")), 80)))
    # a chest is wider than it is deep: half depth along the facing (heel to toe) and half width across, at the spine's height
    up = H("neck_01") - H("pelvis"); up /= np.linalg.norm(up)
    fw = (H("ball_l") - H("foot_l")) + (H("ball_r") - H("foot_r")); fw -= up * (fw @ up); fw /= np.linalg.norm(fw)
    rt = np.cross(fw, up)
    rel = VO[torso] - H("pelvis"); rel -= np.outer(rel @ up, up)
    out.append(("torso_depth", np.percentile(np.abs(rel @ fw), 90)))
    out.append(("torso_width", np.percentile(np.abs(rel @ rt), 90)))
sc_ = 100.0       # metres -> cm
# The fingers' real SKIN, for contact: per finger segment, its outer skin vertices (weighted >= 0.5 to it, the outer half by
# distance from the bone, up to 90 of them), written as "skin <bone> u v w" in cm in a frame built only from joint
# POSITIONS (so it maps onto any engine's bones without knowing their axes): origin the joint, u toward the next joint, v the
# palm's normal (toward the side the thumb folds to) made square to u, w = u x v. Unreal is mirrored from Blender (Y), so
# there w changes sign (GripHand.cpp does that). A bone-and-thickness capsule cannot reach millimetre contact: a thumb tapers
# to its tip and bulges at its base.
skin_lines = []
for side in "lr":
    hn_ = "hand_%s" % side
    if hn_ not in arm.data.bones:
        continue
    k_ = [H("index_01_%s" % side), H("pinky_01_%s" % side)]
    nrm0 = np.cross(H("middle_01_%s" % side) - H(hn_), k_[0] - k_[1]); nrm0 /= np.linalg.norm(nrm0)
    if nrm0 @ (H("thumb_03_%s" % side) - H(hn_)) < 0: nrm0 = -nrm0
    for f in ("thumb", "index", "middle", "ring", "pinky"):
        for j in (1, 2, 3):
            n = "%s_0%d_%s" % (f, j, side)
            nxt = "%s_0%d_%s" % (f, j + 1, side) if j < 3 else "%s_tip_%s" % (f, side)
            if n not in W or n not in arm.data.bones:
                continue
            h_ = H(n); e_ = H(nxt) if nxt in arm.data.bones else T(n)
            u_ = (e_ - h_) / np.linalg.norm(e_ - h_)
            v_ = nrm0 - u_ * (nrm0 @ u_); v_ /= np.linalg.norm(v_)
            w_ = np.cross(u_, v_)
            P_ = V[W[n]]
            d_ = seg_dist(P_, h_, e_)
            P_ = P_[d_ >= np.percentile(d_, 50)]
            if len(P_) > 90:
                P_ = P_[np.linspace(0, len(P_) - 1, 90).astype(int)]
            for q in P_:
                r_ = q - h_
                skin_lines.append("skin %s %.3f %.3f %.3f" % (n, (r_ @ u_) * sc_, (r_ @ v_) * sc_, (r_ @ w_) * sc_))
with open(a[1], "w") as fh:
    for l_ in skin_lines:
        fh.write(l_ + "\n")
    for n, r in out:
        fh.write("%s %.3f\n" % (n, r * sc_))
print("RADII", " ".join("%s=%.2f" % (n, r * sc_) for n, r in out if n.endswith("_r") or n.endswith("_r_pad") or n.startswith("torso") or n == "palm_r"))
