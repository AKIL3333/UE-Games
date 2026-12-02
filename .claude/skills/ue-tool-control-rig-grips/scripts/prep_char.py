"""prep_char.py: a second bench character from any game-skeleton GLB (e.g. a MakeHuman/MPFB game_engine person), so the grip
skill is proved on more than one body. Writes <out>/<Name>.glb with:
  - <finger>_tip_<side> end bones (non-deforming) on both hands, if missing;
  - one clip <Name>Stand: the rest pose with the upper arms lowered to the sides (an A/T-pose rest would hold the free arm out).
blender -b --factory-startup -P prep_char.py -- <in.glb> <out dir> <Name>"""
import bpy, sys, os, math
from mathutils import Vector, Quaternion

a = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, NAME = a[0], a[1], a[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
for o in list(sc.objects):
    if o.type == "MESH" and not any(m.type == "ARMATURE" for m in o.modifiers):
        bpy.data.objects.remove(o, do_unlink=True)
for act in list(bpy.data.actions):
    bpy.data.actions.remove(act)

# fingertip end bones
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones
added = []
for s in "lr":
    for f in ("thumb", "index", "middle", "ring", "pinky"):
        d = eb.get("%s_03_%s" % (f, s))
        n = "%s_tip_%s" % (f, s)
        if d is None or eb.get(n) is not None:
            continue
        t = eb.new(n)
        v = (d.tail - d.head).normalized()
        t.head = d.tail.copy(); t.tail = d.tail + v * max((d.tail - d.head).length * 0.3, 0.003)
        t.roll = d.roll; t.parent = d; t.use_deform = False
        added.append(n)
bpy.ops.object.mode_set(mode="OBJECT")
print("PREPCHAR tips added", added)

# the stand clip: each upper arm turned (in armature space) from its rest direction to hang down, 8 deg out from the body
arm.animation_data_create()
act = bpy.data.actions.new(NAME + "Stand"); act.use_fake_user = True
arm.animation_data.action = act
bpy.ops.object.mode_set(mode="POSE")
mw = arm.matrix_world
for s, sgn in (("l", 1.0), ("r", -1.0)):
    pb = arm.pose.bones.get("upperarm_%s" % s)
    if pb is None:
        continue
    b = pb.bone
    head_w = mw @ b.head_local; tail_w = mw @ b.tail_local
    cur = (tail_w - head_w).normalized()
    side = Vector((cur.x, cur.y, 0.0)).normalized() if abs(cur.z) < 0.99 else Vector((sgn, 0, 0))
    want = (Vector((0, 0, -1)) * math.cos(math.radians(8)) + side * math.sin(math.radians(8))).normalized()
    rw = cur.rotation_difference(want)                    # world-space turn
    ra = (mw.to_quaternion().inverted() @ rw @ mw.to_quaternion())   # armature space
    rest = b.matrix_local.to_quaternion()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = rest.inverted() @ ra @ rest
    print("PREPCHAR %s lowered %.1f deg" % (pb.name, math.degrees(cur.angle(want))))
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"
    for fr in (1, 30):
        pb.keyframe_insert("rotation_quaternion", frame=fr); pb.keyframe_insert("location", frame=fr)
bpy.ops.object.mode_set(mode="OBJECT")
os.makedirs(OUT, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, NAME + ".glb"), export_animations=True, export_animation_mode="ACTIONS",
                          export_force_sampling=True)
print("PREPCHAR wrote", os.path.join(OUT, NAME + ".glb"), "bones", len(arm.data.bones))
