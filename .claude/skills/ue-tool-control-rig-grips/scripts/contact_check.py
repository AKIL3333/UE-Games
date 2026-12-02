"""contact_check.py (Blender): does the drawn SKIN touch what the hand holds? Measured on the real skinned mesh, not on bone
capsules: a capsule fatter than the real finger pad reads "touching" while the picture shows a gap; a thinner one reads
"clear" while the skin is inside.

  blender -b --factory-startup -P contact_check.py -- <run.glb> <from_s> <to_s> [side=r] [object=Ball]

For every sampled frame in [from_s, to_s]: each finger's skin (the vertices weighted > 0.4 to its last two bones) against
the held object's surface (a BVH of the evaluated object mesh): the closest skin vertex's signed distance (cm; negative =
inside). A finger "grips" when its skin comes within 1.5 cm. Prints CONTACT lines per frame and a CONTACT_RESULT:
  gap_max_cm     the largest gap of any gripping finger (target <= 0.1: a visible gap is not a hold)
  inside_max_cm  the deepest skin inside the object (target <= 0.1)
and a HANDS_RESULT: the two hands' skin (hand and finger bones, weight > 0.4) against each other, every sampled frame:
  min_gap_cm     the closest the two hands' skin comes
  inside_max_cm  the deepest one hand's skin goes under the other's (signed by the other skin's outward normal: on smooth
                 skin that is reliable; ray parity is not, a hand's skin is open at the wrist)
  frames_through frames with one hand more than 0.3 cm under the other's skin (target 0: hands never pass through)

Any rig: finger and hand bones are found by name (finger_bone() below) on UE / MakeHuman game_engine (index_02_r), Mixamo
and rigs named like it, Tripo and Meshy among them (mixamorig:RightHandIndex2, RightHandIndex2), 3ds Max Bip01 and
Rocketbox (Bip01 R Finger12), Rigify deform bones (DEF-f_index.02.R) and names that carry a side, a finger word and a
segment number (R_Index_2). Each finger's skin is the vertices on its LAST TWO segments. It prints the bones it used, and
CONTACT_PROBLEM when the hand has no finger bones (some generated rigs stop at the hand: no grip can close them).
"""
import re, sys, bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

a = sys.argv[sys.argv.index("--") + 1:]
GLB, T0, T1 = a[0], float(a[1]), float(a[2])
SIDE = a[3] if len(a) > 3 else "r"
OBJ = a[4] if len(a) > 4 else "Ball"
FINGERS = ["thumb", "index", "middle", "ring", "pinky"]
_WORD = {"thumb": "thumb", "index": "index", "middle": "middle", "ring": "ring", "pinky": "pinky", "pinkie": "pinky",
         "little": "pinky", "fore": "index", "mid": "middle"}


def _side(tok):
    return "l" if tok.lower() in ("l", "left") else "r"


def finger_bone(name):
    """-> ("finger", finger, segment, side), ("hand", None, 0, side) or None. Segment counts from the hand (1 = proximal);
    metacarpals and tip/end bones are not segments."""
    n = name.strip()
    low = n.lower()
    if "metacarpal" in low or low.endswith(("_end", "tip", "nub")) or "_tip_" in low:
        return None
    m = re.match(r"^(thumb|index|middle|ring|pinky)_0?(\d)_(l|r)$", low)                       # UE, MakeHuman game_engine
    if m: return "finger", m.group(1), int(m.group(2)), m.group(3)
    m = re.match(r"^hand_(l|r)$", low)
    if m: return "hand", None, 0, m.group(1)
    m = re.match(r"^(?:mixamorig\d*[:_])?(left|right)hand(thumb|index|middle|ring|pinky)(\d)$", low)   # Mixamo, Tripo, Meshy
    if m: return "finger", m.group(2), int(m.group(3)), _side(m.group(1))
    m = re.match(r"^(?:mixamorig\d*[:_])?(left|right)hand$", low)
    if m: return "hand", None, 0, _side(m.group(1))
    m = re.match(r"^bip\d*[ _-](l|r)[ _-]finger(\d)(\d?)$", low)                                # Bip01, Rocketbox
    if m: return "finger", FINGERS[int(m.group(2))] if int(m.group(2)) < 5 else None, (int(m.group(3)) + 1) if m.group(3) else 1, m.group(1)
    m = re.match(r"^bip\d*[ _-](l|r)[ _-]hand$", low)
    if m: return "hand", None, 0, m.group(1)
    m = re.match(r"^(?:def|org)?-?(?:f_)?(thumb|index|middle|ring|pinky)\.0?(\d)\.(l|r)$", low)     # Rigify
    if m: return "finger", m.group(1), int(m.group(2)), m.group(3)
    m = re.match(r"^(?:def-)?hand\.(l|r)$", low)
    if m: return "hand", None, 0, m.group(1)
    # anything else that names a side, a finger and a segment: R_Index_2, Thumb2_L, finger_ring_3_left, LeftThumb1
    toks = [t for t in re.split(r"[^a-z0-9]+|(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", re.sub(r"([a-z])([A-Z])", r"\1_\2", n).lower()) if t]
    sides = [t for t in toks if t in ("l", "r", "left", "right")]
    fw = [_WORD[t] for t in toks if t in _WORD]
    nums = [t for t in toks if t.isdigit()]
    if len(sides) == 1 and len(fw) == 1 and nums:
        return "finger", fw[0], int(nums[-1]), _side(sides[0])
    if len(sides) == 1 and not fw and "hand" in toks and not nums:
        return "hand", None, 0, _side(sides[0])
    return None

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene
# the skinned mesh that carries the finger skin: a character is often split into body, clothes, hair, eyes and teeth, each
# bound to the same armature (the first one found can be the hair). Pick the one with the most vertices weighted to finger bones.
def _finger_verts(o):
    gi = {g.index for g in o.vertex_groups if (finger_bone(g.name) or ("",))[0] == "finger"}
    return sum(1 for v in o.data.vertices if any(g.group in gi and g.weight > 0.4 for g in v.groups))
body = max((o for o in sc.objects if o.type == "MESH" and o.find_armature() is not None), key=_finger_verts)
print("CONTACT skin mesh:", body.name)
obj = next((o for o in sc.objects if o.name.startswith(OBJ)), None)
if obj is None:
    print("CONTACT_PROBLEM no object named %s in %s" % (OBJ, [o.name for o in sc.objects])); sys.exit(1)
# the skin of each finger: vertices mostly bound to its two end bones
groups = {g.index: g.name for g in body.vertex_groups}
info = {g.index: finger_bone(g.name) for g in body.vertex_groups}
segs = {}                                 # (side, finger) -> the segment numbers this rig has
for gi_, b in info.items():
    if b and b[0] == "finger" and b[1]:
        segs.setdefault((b[3], b[1]), set()).add(b[2])
end2 = {k: sorted(v)[-2:] for k, v in segs.items()}   # each finger's last two segments carry its pad and tip skin
verts = {f: [] for f in FINGERS}
for v in body.data.vertices:
    for g in v.groups:
        b = info.get(g.group)
        if g.weight > 0.4 and b and b[0] == "finger" and b[3] == SIDE and b[1] and b[2] in end2.get((SIDE, b[1]), ()):
            verts[b[1]].append(v.index)
print("CONTACT bones side=%s: %s" % (SIDE, "; ".join("%s=%s" % (f, ",".join(groups[i] for i, b in info.items() if b and b[0] == "finger"
      and b[3] == SIDE and b[1] == f and b[2] in end2.get((SIDE, f), ()))) for f in FINGERS if (SIDE, f) in end2) or "none"))
if not any(verts.values()):
    print("CONTACT_PROBLEM no finger skin on side %s: the rig's hand bones are %s. A rig with no finger bones cannot close a "
          "grip (add finger bones and weights, or cast from a rig that has them); other names: rename them or extend "
          "finger_bone()" % (SIDE, [n for n in groups.values() if re.search(r"hand|finger|thumb|index|pinky", n, re.I)][:30]))
    sys.exit(1)
HANDBONES = {s_: {groups[i] for i, b in info.items() if b and b[3] == s_ and (b[0] == "hand" or b[1])} for s_ in "lr"}
hand_verts = {s_: [v.index for v in body.data.vertices if any(g.weight > 0.4 and groups.get(g.group, "") in HANDBONES[s_]
                                                              for g in v.groups)] for s_ in "lr"}


def inside(tree, p):
    """Inside a closed surface by ray-crossing parity, 2 of 3 directions agreeing. The nearest face's normal alone is
    ambiguous at a sharp edge (a bowl's rim, a box's corner): a vertex 20 cm away read 22 cm INSIDE."""
    votes = 0
    for dv in (Vector((0.0, 0.0, 1.0)), Vector((0.577, 0.577, 0.577)), Vector((-0.8, 0.6, 0.0))):
        n, q = 0, p.copy()
        for _ in range(16):
            loc_, _n, _i, _d = tree.ray_cast(q, dv)
            if loc_ is None:
                break
            n += 1; q = loc_ + dv * 1e-5
        votes += n % 2
    return votes >= 2


print("CONTACT skin vertices per finger:", {f: len(v) for f, v in verts.items()})
fps = sc.render.fps / sc.render.fps_base
act = None
for o in sc.objects:
    if o.animation_data and o.animation_data.action:
        act = o.animation_data.action
f0, f1 = (int(act.frame_range[0]), int(act.frame_range[1])) if act else (1, 250)
dg = bpy.context.evaluated_depsgraph_get()
gap_max, in_max, rows = 0.0, 0.0, 0
hands_min, hands_in, hands_through = 1e9, 0.0, 0
for fr in range(f0, f1 + 1, 2):
    t = (fr - 1) / fps
    if t < T0 or t > T1:
        continue
    sc.frame_set(fr)
    dg = bpy.context.evaluated_depsgraph_get()
    oe = obj.evaluated_get(dg)
    bm = bmesh.new(); bm.from_mesh(oe.to_mesh()); bm.transform(oe.matrix_world); bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    be = body.evaluated_get(dg); me = be.to_mesh(); mw = be.matrix_world
    out = {}
    for f in FINGERS:
        best = None
        for i in verts[f]:
            p = mw @ me.vertices[i].co
            loc, nrm, _, d = tree.find_nearest(p)
            if loc is None:
                continue
            s = d if (p - loc).dot(nrm) >= 0 else -d
            if s < 0 and not inside(tree, p):
                s = d
            if best is None or s < best:
                best = s
        out[f] = None if best is None else best * 100.0
    if hand_verts["l"] and hand_verts["r"]:
        deep, gap = 0.0, 1e9
        for a_, b_ in (("l", "r"), ("r", "l")):         # each hand's vertices against the other hand's skin
            hb = bmesh.new(); hb.from_mesh(me); hb.transform(mw)
            keep = set(hand_verts[b_])
            bmesh.ops.delete(hb, geom=[v for v in hb.verts if v.index not in keep], context="VERTS")
            hb.normal_update(); ht = BVHTree.FromBMesh(hb)
            for i in hand_verts[a_]:
                p = mw @ me.vertices[i].co
                loc_, nrm_, _i, d_ = ht.find_nearest(p, 0.03)
                if loc_ is None:
                    continue
                gap = min(gap, d_)
                if (p - loc_).dot(nrm_) < 0:
                    deep = max(deep, d_)
            hb.free()
        hg = gap * 100.0 if gap < 1e9 else 99.0
        hands_min = min(hands_min, hg); hands_in = max(hands_in, deep * 100.0)
        if deep * 100.0 > 0.3:
            hands_through += 1
        out["hands"] = hg
        out["hands_in"] = deep * 100.0
    be.to_mesh_clear(); oe.to_mesh_clear(); bm.free()
    grip = {f: v for f, v in out.items() if f in FINGERS and v is not None and v < 1.5}
    if grip:
        gap_max = max(gap_max, max(max(v, 0.0) for v in grip.values()))
        in_max = max(in_max, max(max(-v, 0.0) for v in grip.values()))
    rows += 1
    print("CONTACT t=%.2f " % t + " ".join("%s=%s" % (f, "-" if v is None else "%.2f" % v) for f, v in out.items()))
print("CONTACT_RESULT frames=%d gap_max_cm=%.2f inside_max_cm=%.2f (gripping fingers: skin within 1.5 cm)" % (rows, gap_max, in_max))
if hands_min < 1e9:
    print("HANDS_RESULT frames=%d min_gap_cm=%.2f inside_max_cm=%.2f frames_through=%d (the two hands' skin; target: none "
          "through)" % (rows, min(hands_min, 99.0), hands_in, hands_through))
