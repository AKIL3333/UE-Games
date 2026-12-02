"""build_grip_rigs.py (editor Python): the two Control Rigs of a grip scene, built by script on the character's skeleton.
  CR_GripA  "normal approach": Two Bone IK (upper arm, forearm, hand) to hand_ctl, the elbow towards pole_ctl. Fingers come from the
            animation (the library torch grip), untouched.
  CR_GripB  Stage 1: Full Body IK (Epic's PBIK node) from the pelvis (pinned to the input pose) with ONLY the hand effector
            (position + rotation), fingers excluded, the spine stiffer than the arm. Stage 2: one PBIK per finger ROOTED AT hand_r,
            position effectors on joints 02, 03 and the tip (thumb: tip), hinge limits on each joint's MEASURED bend axis (read from
            the skeleton's reference pose: never assumed, rigs differ), 400 iterations; targets are hand-local controls multiplied by
            the solved hand_r inside the graph.
Controls are set from C++ every frame (UControlRigComponent::SetControlTransform, world space). Prints GRIPRIG lines."""
import unreal

EAL = unreal.EditorAssetLibrary
import os
SKM = os.environ.get("GRIP_SKM", "/Game/GripTest/Character/Character")      # the skeletal mesh (with <finger>_tip_r bones)
DIR = os.environ.get("GRIP_RIG_DIR", "/Game/GripTest/Rigs")


def sp(o, **kw):
    for k, v in kw.items():
        o.set_editor_property(k, v)
    return o


def log(m):
    unreal.log("GRIPRIG " + str(m))


def new_rig(name):
    path = DIR + "/" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    bp = unreal.ControlRigBlueprintFactory.create_control_rig_from_skeletal_mesh_or_skeleton(unreal.load_asset(SKM))
    src = bp.get_path_name().split(".")[0]
    EAL.rename_asset(src, path)
    bp = unreal.load_asset(path)
    return bp


def add_control(bp, name, parent_bone=None):
    hc = bp.get_hierarchy_controller()
    st = unreal.RigControlSettings()
    st.control_type = unreal.RigControlType.EULER_TRANSFORM
    val = bp.get_hierarchy().make_control_value_from_euler_transform(unreal.EulerTransform())
    par = unreal.RigElementKey(type=unreal.RigElementType.BONE, name=parent_bone) if parent_bone else unreal.RigElementKey()
    k = hc.add_control(name, par, st, val)
    return k


def add_weight_control(bp, c, name="rig_weight"):
    """rig_weight: a float control, 0 by default, that scales everything the rig does (the arm IK and the FK fingers). The game
    eases it in after it has set the targets: if the rig solved first with its controls still at their defaults, the arm reached
    for the world origin (between the feet) and the hand ended up in the belly. Returns the node whose FloatValue to link."""
    hc = bp.get_hierarchy_controller()
    st = unreal.RigControlSettings()
    st.control_type = unreal.RigControlType.FLOAT
    hc.add_control(name, unreal.RigElementKey(), st, bp.get_hierarchy().make_control_value_from_float(0.0))
    n = c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_GetControlFloat", "Execute", unreal.Vector2D(-200, 400 + (100 if name.endswith("_l") else 0)), "Get_" + name)
    c.set_pin_default_value("Get_%s.Control" % name, name, True)
    return "Get_%s.FloatValue" % name


def graph_info(bp):
    m = bp.get_default_model()
    for n in m.get_nodes():
        log("node %s : %s pins %s" % (n.get_name(), n.get_node_title(), [p.get_name() for p in n.get_pins()]))
    return m


def begin_node(bp):
    for n in bp.get_default_model().get_nodes():
        t = (n.get_node_title() or "").lower()
        if "forward" in t or "beginexecution" in n.get_name().lower() or "begin" in t:
            return n
    # a rig made by script starts with an empty graph: add the Forwards Solve event
    c = bp.get_controller_by_name("RigVMModel") or bp.get_controller()
    n = c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_BeginExecution", "Execute", unreal.Vector2D(-200, 0), "BeginExecution")
    log("added %s pins %s" % (n.get_name() if n else None, [p.get_name() for p in n.get_pins()] if n else None))
    return n


def exec_pin(node):
    for p in node.get_pins():
        if p.get_name() in ("ExecuteContext", "ExecutePin", "Execute"):
            return p.get_name()
    return node.get_pins()[0].get_name()


def get_node(c, name, ctl, pos, kind="Control"):
    n = c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_GetTransform", "Execute", unreal.Vector2D(pos[0], pos[1]), name)
    c.set_pin_default_value(name + ".Item", '(Type=%s,Name="%s")' % (kind, ctl), True)
    c.set_pin_default_value(name + ".Space", "GlobalSpace", True)
    return n


def finish(bp, name):
    bp.recompile_vm()
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_asset(DIR + "/" + name)
    log("%s compiled and saved" % name)


# ------------------------------------------------------------------ CR_GripB: Full Body IK, then one small IK per finger
# Stage 1: Full Body IK from the pelvis (pinned to the input) to the hand: spine, clavicle and arm share the reach, the hand takes the
#          grip position and rotation exactly.
# Stage 2: one PBIK per finger, rooted at hand_r (rooting at the knuckle pinned the knuckle), effectors on its joints; the joints
#          bend like hinges (fingers about their local X, flexion negative; the thumb about its local Y), spread only at the knuckle.
# (Putting the fingertips in the stage 1 solve made the whole arm fight the fingers: the hand twisted and the skin tore.)
import os
# GRIP_FINGERS=fk (default): the fingers are FK controls, one per finger bone, each holding that bone's LOCAL transform; the game
# computes the pose (GripHand.cpp closes each finger until it touches) and the rig applies it exactly. Measured: the per-finger IK
# (GRIP_FINGERS=ik, the old stage 2) landed 1.3-7 cm off reachable targets and 0.8-1.2 cm inside the ball, so a pose computed
# against the object is the reliable way; IK stays for the body and arm, where it is needed.
FINGER_MODE = os.environ.get("GRIP_FINGERS", "fk")
# GRIP_ARM=twobone (default): the arm by Two Bone IK toward an explicit pole the game places (a collision-aware elbow direction,
# see GripScene.cpp); GRIP_ARM=pbik: the old Full Body IK body solve, which has no pole: measured, it tucked the upper arm ~3 cm
# into the torso while holding the ball in front of the chest.
ARM_MODE = os.environ.get("GRIP_ARM", "twobone")
FINGER_BONES = ["%s_0%d_r" % (f, j) for f in ("thumb", "index", "middle", "ring", "pinky") for j in (1, 2, 3)]
FINGER_BONES_L = ["%s_0%d_l" % (f, j) for f in ("thumb", "index", "middle", "ring", "pinky") for j in (1, 2, 3)]
# The body: FK controls on the spine, the neck and the head, applied BEFORE the arms (the arms then solve from the turned
# shoulders). The game sets each bone's LOCAL transform (the animation's own, turned: a torso turn spread over the spine, the
# head turned to look at what the hand holds), weighted by body_weight (0 by default: untouched animation).
BODY_BONES = [b.strip() for b in os.environ.get("GRIP_BODY_BONES", "spine_01,spine_02,spine_03,clavicle_l,clavicle_r,neck_01,Head").split(",") if b.strip()]
bp = new_rig("CR_GripB")
if FINGER_MODE == "fk":
    CTLS = ["hand_ctl"] + [b + "_fk" for b in FINGER_BONES]
if ARM_MODE == "twobone":
    CTLS = CTLS + ["pole_ctl", "hand_l_ctl", "pole_l_ctl"] + [b + "_fk" for b in FINGER_BONES_L] + [b + "_fk" for b in BODY_BONES]
else:
    CTLS = ["hand_ctl"] + ["%s_ctl" % f for f in ("index", "middle", "thumb", "ring", "pinky")] + \
        ["%s_0%d_ctl" % (f, j) for f in ("index", "middle", "thumb", "ring", "pinky") for j in (2, 3)]
for n in CTLS:
    add_control(bp, n)
c = bp.get_controller_by_name("RigVMModel") or bp.get_controller()
L, LIM, FREE = unreal.PBIKLimitType.LOCKED, unreal.PBIKLimitType.LIMITED, unreal.PBIKLimitType.FREE
ss = sp(unreal.PBIKSolverSettings(), iterations=40, allow_stretch=False, root_behavior=unreal.PBIKRootBehavior.PIN_TO_INPUT)


def pbik_node(name, root, effectors, sets, excluded, pos, iters=40):
    n = c.add_unit_node_from_struct_path("/Script/PBIK.RigUnit_PBIK", "Execute", unreal.Vector2D(pos[0], pos[1]), name)
    u = unreal.RigUnit_PBIK()
    effs = [sp(unreal.PBIKEffector(), bone=b, position_alpha=1.0, rotation_alpha=r, strength_alpha=1.0, pull_chain_alpha=pc, pin_rotation=r)
            for b, r, pc in effectors]
    sp(u, root=root, effectors=effs, bone_settings=sets, excluded_bones=excluded,
       settings=sp(unreal.PBIKSolverSettings(), iterations=iters, sub_iterations=int(os.environ.get("GRIP_SUB", "0")) if iters > 40 else 0, allow_stretch=False, root_behavior=unreal.PBIKRootBehavior.PIN_TO_INPUT))
    c.set_unit_node_defaults(n, u.export_text())
    c.set_pin_default_value(name + ".Root", root, True)
    log("%s root=%s effectors=%s" % (name, c.get_graph().find_pin(name + ".Root").get_default_value(), [e[0] for e in effectors]))
    return n


body_sets = [sp(unreal.PBIKBoneSetting(), bone=n, rotation_stiffness=st) for n, st in (("spine_01", 0.97), ("spine_02", 0.97), ("spine_03", 0.95), ("clavicle_r", 0.6))]
fingers_all = [b for f in ("thumb", "index", "middle", "ring", "pinky") for b in ("%s_01_r" % f, "%s_02_r" % f, "%s_03_r" % f, "%s_tip_r" % f)]
nodes = [] if ARM_MODE == "twobone" else [pbik_node("PBIK", "pelvis", [("hand_r", 1.0, float(os.environ.get("GRIP_PULL", "0.0")))], body_sets,
                   ["neck_01", "head", "clavicle_l", "thigh_l", "thigh_r"] + fingers_all, (600, 0))]


# ---- the finger axes, measured on the skeleton's reference pose (rigs differ: MakeHuman fingers bend about local X, 3ds Max
# Biped about Z, a glTF import can differ again; a wrong axis makes a finger twist or swing sideways instead of closing).
def _qrot(q, v):          # rotate v by quaternion q (x y z w)
    ux, uy, uz, w = q.x, q.y, q.z, q.w
    tx, ty, tz = 2 * (uy * v[2] - uz * v[1]), 2 * (uz * v[0] - ux * v[2]), 2 * (ux * v[1] - uy * v[0])
    return (v[0] + w * tx + (uy * tz - uz * ty), v[1] + w * ty + (uz * tx - ux * tz), v[2] + w * tz + (ux * ty - uy * tx))


def _unrot(q, v):
    return _qrot(unreal.Quat(-q.x, -q.y, -q.z, q.w), v)


_sub = lambda a, b: (a[0] - b[0], a[1] - b[1], a[2] - b[2])
_dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
_cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
_unit = lambda a: tuple(c / max(_dot(a, a) ** 0.5, 1e-9) for c in a)
_REF = unreal.AnimPoseExtensions.get_reference_pose(unreal.load_asset(SKM).get_editor_property("skeleton"))
_W = lambda b: unreal.AnimPoseExtensions.get_bone_pose(_REF, b, unreal.AnimPoseSpaces.WORLD)
_P = lambda b: (lambda t: (t.x, t.y, t.z))(_W(b).translation)
_F = _unit(_sub(_P("middle_01_r"), _P("hand_r")))                      # along the fingers
_T = _sub(_P("index_01_r"), _P("pinky_01_r")); _T = _unit(_sub(_T, tuple(c * _dot(_T, _F) for c in _F)))   # toward the thumb
_PALM = _cross(_F, _T)                                                   # out of the palm
if _dot(_sub(_P("thumb_03_r"), _P("hand_r")), _PALM) < 0:
    log("PROBLEM the palm faces away from the thumb: a mirrored hand; mirror the grip")


def bone_axes(bone, child, toward):
    """(bend axis, sign that closes, spread axis) in the bone's local frame: the bend axis is the local axis nearest
    along x toward (a positive turn about along x toward swings the bone toward `toward`)."""
    q = _W(bone).rotation
    along = _unit(_sub(_P(child), _P(bone)))
    bend = _unrot(q, _unit(_cross(along, toward)))
    k = max(range(3), key=lambda i: abs(bend[i]))
    spread = _unrot(q, toward)
    ks = max((i for i in range(3) if i != k), key=lambda i: abs(spread[i]))
    return "xyz"[k], 1.0 if bend[k] > 0 else -1.0, "xyz"[ks]


def _limits(bone, bend, sgn, close, back, spread=None, sp_deg=0.0, extra=None):
    """closing up to `close` degrees about the bend axis (in its closing sense), opening `back`; the spread axis +-sp_deg on
    the knuckle only; every other axis locked."""
    st = unreal.PBIKBoneSetting(); st.set_editor_property("bone", bone)
    lo, hi = (-back, close) if sgn > 0 else (-close, back)
    for ax in "xyz":
        if ax == bend:
            st.set_editor_property(ax, LIM); st.set_editor_property("min_" + ax, lo); st.set_editor_property("max_" + ax, hi)
        elif ax == spread and sp_deg > 0:
            st.set_editor_property(ax, LIM); st.set_editor_property("min_" + ax, -sp_deg); st.set_editor_property("max_" + ax, sp_deg)
        elif extra and ax in extra:
            st.set_editor_property(ax, LIM); st.set_editor_property("min_" + ax, -extra[ax]); st.set_editor_property("max_" + ax, extra[ax])
        else:
            st.set_editor_property(ax, L)
    return st


def add_twobone(c, x=600, weight_pin=None, side="r"):
    """Two Bone IK on upperarm_r -> lowerarm_r -> hand_r toward hand_ctl, the elbow toward pole_ctl (a world location the game
    sets every frame). Primary axis = the upper arm's local axis along the bone; secondary = its local axis nearest the side the
    elbow points to (back, measured from the feet), so the pole turns the elbow the right way on any rig. side "l": the left arm
    (TwoBone_l, hand_l_ctl, pole_l_ctl)."""
    sfx = "" if side == "r" else "_l"
    hs = "" if side == "r" else "_l"
    tb = c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_TwoBoneIKSimplePerItem", "Execute", unreal.Vector2D(x, 0), "TwoBone" + sfx)
    log("twobone pins %s" % [p.get_name() for p in tb.get_pins()])
    c.set_pin_default_value("TwoBone" + sfx + ".ItemA", '(Type=Bone,Name="upperarm_%s")' % side, True)
    c.set_pin_default_value("TwoBone" + sfx + ".ItemB", '(Type=Bone,Name="lowerarm_%s")' % side, True)
    c.set_pin_default_value("TwoBone" + sfx + ".EffectorItem", '(Type=Bone,Name="hand_%s")' % side, True)
    _q = _W("upperarm_%s" % side).rotation
    _along = _unrot(_q, _unit(_sub(_P("lowerarm_%s" % side), _P("upperarm_%s" % side))))
    _fwd = _sub(_P("ball_%s" % side), _P("foot_%s" % side)); _fwd = _unit((_fwd[0], _fwd[1], 0.0))
    _back = _unrot(_q, tuple(-v for v in _fwd))
    _kp = max(range(3), key=lambda i: abs(_along[i])); _ks = max((i for i in range(3) if i != _kp), key=lambda i: abs(_back[i]))
    _ax = lambda k, v: "(X=%.1f,Y=%.1f,Z=%.1f)" % tuple((1.0 if v[k] > 0 else -1.0) if i == k else 0.0 for i in range(3))
    log("twobone axes: primary %s secondary %s (measured)" % (_ax(_kp, _along), _ax(_ks, _back)))
    c.set_pin_default_value("TwoBone" + sfx + ".PrimaryAxis", _ax(_kp, _along), True)
    c.set_pin_default_value("TwoBone" + sfx + ".SecondaryAxis", _ax(_ks, _back), True)
    c.set_pin_default_value("TwoBone" + sfx + ".SecondaryAxisWeight", "1.000000", True)
    c.set_pin_default_value("TwoBone" + sfx + ".PoleVectorKind", "Location", True)
    c.set_pin_default_value("TwoBone" + sfx + ".PoleVectorSpace", '(Type=None,Name="None")', True)
    c.set_pin_default_value("TwoBone" + sfx + ".bPropagateToChildren", "True", True)
    get_node(c, "Get_hand" + hs + "_ctl", "hand" + hs + "_ctl", (100, 0 if side == "r" else 600))
    get_node(c, "Get_pole" + hs + "_ctl", "pole" + hs + "_ctl", (100, 200 if side == "r" else 800))
    log("link effector %s" % c.add_link("Get_hand" + hs + "_ctl.Transform", "TwoBone" + sfx + ".Effector"))
    log("link pole %s" % c.add_link("Get_pole" + hs + "_ctl.Transform.Translation", "TwoBone" + sfx + ".PoleVector"))
    if weight_pin:
        log("link weight -> TwoBone %s" % c.add_link(weight_pin, "TwoBone" + sfx + ".Weight"))
    return tb



def finger_sets(f):
    out = []
    if os.environ.get("GRIP_FREE") == "1":
        return out
    for i in (1, 2, 3):
        b, ch = "%s_0%d_r" % (f, i), ("%s_0%d_r" % (f, i + 1) if i < 3 else "%s_tip_r" % f)
        if f == "thumb":
            # the thumb closes across the palm, toward the little finger and into the palm
            toward = _unit(tuple(-a + 0.6 * p for a, p in zip(_T, _PALM)))
            bend, sgn, spread = bone_axes(b, ch, toward)
            other = next(ax for ax in "xyz" if ax not in (bend, spread))
            out.append(_limits(b, bend, sgn, 45.0 if i == 1 else 70.0, 12.0, spread, 35.0 if i == 1 else 0.0, {other: 20.0} if i == 1 else None))
        else:
            bend, sgn, spread = bone_axes(b, ch, _PALM)
            out.append(_limits(b, bend, sgn, 100.0 if i < 3 else 85.0, 8.0, spread, 14.0 if i == 1 else 0.0))
        log("axes %s: bends about local %s%s, spreads about %s" % (b, "-" if sgn < 0 else "+", bend.upper(), spread.upper()))
    return out


LINKS = [("hand_ctl", "PBIK", 0)] if ARM_MODE == "pbik" else []
WPIN = add_weight_control(bp, c)
WPIN_L = add_weight_control(bp, c, "rig_weight_l")       # the left side acts only where the game drives it
WPIN_B = add_weight_control(bp, c, "body_weight")
if ARM_MODE == "twobone":
    nodes.insert(0, add_twobone(c, weight_pin=WPIN))
    nodes.insert(1, add_twobone(c, x=600, weight_pin=WPIN_L, side="l"))
    # the body first, base to tip: spine, neck, head (local space, from their controls)
    for k_, b in enumerate(BODY_BONES):
        gn, sn = "Get_" + b + "_fk", "SetBody_" + b
        get_node(c, gn, b + "_fk", (-100, -600 - 120 * k_))
        c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_SetTransform", "Execute", unreal.Vector2D(200, -600 - 120 * k_), sn)
        c.set_pin_default_value(sn + ".Item", '(Type=Bone,Name="%s")' % b, True)
        c.set_pin_default_value(sn + ".Space", "LocalSpace", True)
        c.set_pin_default_value(sn + ".bInitial", "False", True)
        c.set_pin_default_value(sn + ".bPropagateToChildren", "True", True)
        c.add_link(WPIN_B, sn + ".Weight")
        log("body fk %s: %s" % (b, c.add_link(gn + ".Transform", sn + ".Value")))
        nodes.insert(k_, c.get_graph().find_node_by_name(sn))
for k, f in enumerate(("index", "middle", "thumb", "ring", "pinky") if FINGER_MODE == "ik" else ()):
    # rooted at the hand (pinned to the stage 1 result) so the knuckle can bend too; the other fingers are left out of the solve.
    # Effectors on every joint the wrap places (02, 03 and the tip; the thumb 03 and the tip), position only.
    others = [b for g in ("thumb", "index", "middle", "ring", "pinky") if g != f for b in ("%s_01_r" % g, "%s_02_r" % g, "%s_03_r" % g, "%s_tip_r" % g)]
    joints = ["02", "03", "tip"]          # every finger, the thumb too: a tip-only thumb bends anywhere on the way
    effs = [("%s_%s_r" % (f, j), 0.0, 0.0) for j in joints]
    nodes.append(pbik_node("PBIK_" + f, "hand_r", effs, finger_sets(f), others, (900 + 300 * k, 0), iters=int(os.environ.get("GRIP_FIT", "400"))))
    for e, j in enumerate(joints):
        LINKS.append(("%s_ctl" % f if j == "tip" else "%s_%s_ctl" % (f, j), "PBIK_" + f, e))
# The finger controls hold targets in the hand bone's frame. Each is carried into rig space by the hand bone AFTER the body solve
# (a Get of hand_r feeding a transform multiply, consumed by the finger solve, so it reads the solved hand), so the fingers aim at
# the ball the hand really holds, not where the hand was asked to be.
for n, (ctl, node, e) in enumerate(LINKS):
    gn = "Get_" + ctl
    get_node(c, gn, ctl, (100, 120 * n))
    if ctl == "hand_ctl":
        log("link %s -> %s.%d: %s" % (ctl, node, e, c.add_link(gn + ".Transform", "%s.Effectors.%d.Transform" % (node, e))))
        continue
    hn, mn = "GetHand_" + ctl, "Mul_" + ctl
    get_node(c, hn, "hand_r", (300, 120 * n), kind="Bone")
    c.add_unit_node_from_struct_path("/Script/RigVM.RigVMFunction_MathTransformMul", "Execute", unreal.Vector2D(500, 120 * n), mn)
    ok = (c.add_link(gn + ".Transform", mn + ".A"), c.add_link(hn + ".Transform", mn + ".B"),
          c.add_link(mn + ".Result", "%s.Effectors.%d.Transform" % (node, e)))
    log("link %s (hand-local) x hand_r -> %s.%d: %s" % (ctl, node, e, ok))
# FK fingers: after the body solve, each finger bone's local transform is set from its control (bone order: base to tip)
if FINGER_MODE == "fk":
    for n_, b in enumerate(FINGER_BONES + (FINGER_BONES_L if ARM_MODE == "twobone" else [])):
        gn, sn = "Get_" + b + "_fk", "Set_" + b
        get_node(c, gn, b + "_fk", (1000, 120 * n_))
        c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_SetTransform", "Execute", unreal.Vector2D(1300, 120 * n_), sn)
        c.set_pin_default_value(sn + ".Item", '(Type=Bone,Name="%s")' % b, True)
        c.set_pin_default_value(sn + ".Space", "LocalSpace", True)
        c.set_pin_default_value(sn + ".bInitial", "False", True)
        c.set_pin_default_value(sn + ".Weight", "1.000000", True)
        c.add_link(WPIN_L if b.endswith("_l") else WPIN, sn + ".Weight")
        c.set_pin_default_value(sn + ".bPropagateToChildren", "True", True)
        ok = c.add_link(gn + ".Transform", sn + ".Value")
        nodes.append(c.get_graph().find_node_by_name(sn))
        if n_ < 2 or not ok:
            log("fk %s -> %s: %s" % (gn, sn, ok))
    log("fk fingers: %d bones set from their controls (local space)" % len(FINGER_BONES))
# execution: Forwards Solve -> body -> fingers
bn = begin_node(bp)
prev = bn.get_name() + "." + exec_pin(bn)
for n in nodes:
    log("exec %s -> %s: %s" % (prev, n.get_name(), c.add_link(prev, n.get_name() + "." + exec_pin(n))))
    prev = n.get_name() + "." + exec_pin(n)
finish(bp, "CR_GripB")

# ------------------------------------------------------------------ CR_GripA: Two Bone IK (the normal approach)
bp = new_rig("CR_GripA")
for n in ("hand_ctl", "pole_ctl"):
    add_control(bp, n)
c = bp.get_controller_by_name("RigVMModel") or bp.get_controller()
for n in ("hand_l_ctl", "pole_l_ctl"):
    add_control(bp, n)
tb = add_twobone(c, weight_pin=add_weight_control(bp, c))
tbl = add_twobone(c, x=900, weight_pin=add_weight_control(bp, c, "rig_weight_l"), side="l")
log("exec TwoBone -> TwoBone_l %s" % c.add_link("TwoBone." + exec_pin(tb), "TwoBone_l." + exec_pin(tbl)))
bn = begin_node(bp)
if bn:
    log("exec link %s" % c.add_link(bn.get_name() + "." + exec_pin(bn), "TwoBone." + exec_pin(tb)))
finish(bp, "CR_GripA")
log("PYDONE")
