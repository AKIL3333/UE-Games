"""add_fingertip_bones.py (Blender -b <character.blend> -P add_fingertip_bones.py -- [side=r] [length_cm=1.0] [out.blend])
Adds one non-deforming end bone per finger, <finger>_tip_<side>, with its head at the distal bone's tail and pointing the same
way, so IK can aim the finger PAD rather than the last joint (references/setup.md section 2). Written for the MPFB
game_engine skeleton (thumb/index/middle/ring/pinky _01.._03_<side>); change FINGERS/NAME for other rigs.
Prints TIP lines; saves to out.blend (default: overwrite the opened file)."""
import bpy, sys

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SIDE = a[0] if len(a) > 0 else "r"
LEN = (float(a[1]) if len(a) > 1 else 1.0) / 100.0          # metres
OUT = a[2] if len(a) > 2 else bpy.data.filepath
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
NAME = "{f}_03_{s}"                                          # the distal bone of each finger

arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones
for f in FINGERS:
    d = eb.get(NAME.format(f=f, s=SIDE))
    if d is None:
        print("TIP missing distal bone", NAME.format(f=f, s=SIDE))
        continue
    n = "%s_tip_%s" % (f, SIDE)
    t = eb.get(n) or eb.new(n)
    v = (d.tail - d.head).normalized()
    t.head = d.tail.copy()
    t.tail = d.tail + v * LEN
    t.roll = d.roll
    t.parent = d
    t.use_connect = True
    t.use_deform = False                                     # an IK target only: it must not take skin weights
    print("TIP", n, "head", tuple(round(x, 4) for x in t.head))
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("TIP saved", OUT)
