"""poses_to_glb.py: a recorded grip run (Saved/Poses/<name>.txt, written by the bench with -posedump=<name>) rebuilt as an
animated GLB anyone can open in a 3D viewer: the character posed bone by bone, the ball and the table.
blender -b --factory-startup -P poses_to_glb.py -- <Character.glb> <poses.txt> <out.glb> [object]
  object: ball radius cm (3.6) | box:hx,hy,hz (half extents, cm) | torus:R,r | bat:r,len | cyl:r,half_len (along local Z) |
          frustum:r_bottom,r_top,half_height (a bowl or cup, along local Z), all centred on the object's origin
Unreal's world (cm, left-handed) is matched to Blender's by a best-fit rigid transform between the logged reference pose and
the GLB's own rest pose, so no axis convention is assumed; the fit error is printed (it should be well under 1 mm)."""
import bpy, sys, math
import numpy as np
from mathutils import Matrix, Quaternion, Vector

a = sys.argv[sys.argv.index("--") + 1:]
CHAR, POSES, OUT = a[0], a[1], a[2]
OBJ = a[3] if len(a) > 3 else "3.6"
BOX = [float(v) for v in OBJ.split(":")[1].split(",")] if OBJ.startswith("box:") else None
TORUS = [float(v) for v in OBJ.split(":")[1].split(",")] if OBJ.startswith("torus:") else None     # band radius, half thickness (cm); axis X
BAT = [float(v) for v in OBJ.split(":")[1].split(",")] if OBJ.startswith("bat:") else None         # handle radius, handle length (cm); origin at its top, down -Z
CYL = [float(v) for v in OBJ.split(":")[1].split(",")] if OBJ.startswith("cyl:") else None
FRU = [float(v) for v in OBJ.split(":")[1].split(",")] if OBJ.startswith("frustum:") else None
BALL_R = 3.6 if (BOX or TORUS or BAT or CYL or FRU) else float(OBJ)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=CHAR)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
for o in list(sc.objects):              # stray unskinned meshes (the mannequin's icosphere)
    if o.type == "MESH" and o.parent != arm and not any(m.type == "ARMATURE" for m in o.modifiers):
        bpy.data.objects.remove(o, do_unlink=True)
arm.animation_data_create(); arm.animation_data.action = None
for t in list(arm.animation_data.nla_tracks):    # the character's own clips: the file holds only the recorded run
    arm.animation_data.nla_tracks.remove(t)
for act in list(bpy.data.actions):
    bpy.data.actions.remove(act)
for pb in arm.pose.bones:
    pb.matrix_basis = Matrix()
bpy.context.view_layer.update()

lines = open(POSES).read().split("\n")
names = lines[0].split()[1:]
rest_ue = np.array([float(x) for x in lines[1].split()[1:]]).reshape(-1, 7)
frames = []
for ln in lines[2:]:
    p = ln.split()
    if not p or p[0] != "F":
        continue
    v = np.array([float(x) for x in p[2:]]).reshape(-1, 7)
    frames.append((float(p[1]), v[0], v[1:]))
print("POSES %d bones, %d frames, %.2f-%.2f s" % (len(names), len(frames), frames[0][0], frames[-1][0]))


def conv_p(x):          # Unreal cm, left-handed -> right-handed metres (mirror Y)
    return np.array([x[0], -x[1], x[2]]) / 100.0


def conv_q(q):          # the same mirror for a rotation (x y z w in) -> Blender Quaternion (w x y z)
    return Quaternion((q[3], -q[0], q[1], -q[2]))


# best-fit rigid transform G: Blender rest heads ~ G * conv(Unreal rest heads)
bl_rest = {b.name: arm.matrix_world @ b.matrix_local for b in arm.data.bones}
common = [i for i, n in enumerate(names) if n in bl_rest]
A = np.array([conv_p(rest_ue[i][:3]) for i in common])
B = np.array([np.array(bl_rest[names[i]].translation) for i in common])
ca, cb = A.mean(0), B.mean(0)
U, S, Vt = np.linalg.svd((A - ca).T @ (B - cb))
d = np.sign(np.linalg.det(Vt.T @ U.T))
Rg = Vt.T @ np.diag([1, 1, d]) @ U.T
tg = cb - Rg @ ca
err = np.abs((Rg @ A.T).T + tg - B).max()
print("POSES rest fit: %d bones, worst %.2f mm" % (len(common), err * 1000))
GR = Matrix(Rg.tolist()).to_quaternion()
Gp = lambda x: Vector((Rg @ conv_p(x)) + tg)
Gq = lambda q: GR @ conv_q(q) @ GR.inverted()

# each bone's world matrix in a frame: its posed head, and its rest orientation turned by the logged world-space change
rest_q = {names[i]: conv_q(rest_ue[i][3:]) for i in common}
order = [b.name for b in arm.data.bones]            # parents before children
idx = {n: i for i, n in enumerate(names)}
# key each sample at its own game time, so a GLB second is a game second (contact_check.py and render_hold.py turn seconds
# into frames). The frame rate follows the dump's sample rate (15 for the bench's every-2nd-frame dump at 30 fps, 60 for a
# game that dumps every frame); GLB time 0 is the first sample.
dts = np.diff([fr[0] for fr in frames])
dts = dts[dts > 1e-6]
fps = max(1, int(round(1.0 / float(np.median(dts))))) if len(dts) else 15
t0 = frames[0][0]
sc.render.fps = fps; sc.render.fps_base = 1.0
print("POSES keyed at %d fps of game time; GLB time 0 = game time %.3f s" % (fps, t0))
for k, (t, ball, bones) in enumerate(frames):
    f = 1 + int(round((t - t0) * fps))
    want = {}
    for n in order:
        if n not in idx:
            continue
        i = idx[n]
        dq = Gq(bones[i][3:]) @ Gq(rest_ue[i][3:]).inverted()      # world-space turn from rest
        rot = dq @ bl_rest[n].to_quaternion()
        want[n] = arm.matrix_world.inverted() @ Matrix.LocRotScale(Gp(bones[i][:3]), rot, Vector((1, 1, 1)))
    for n in order:
        if n not in want:
            continue
        b = arm.data.bones[n]; pb = arm.pose.bones[n]
        if b.parent and b.parent.name in want:
            pb.matrix_basis = (b.parent.matrix_local.inverted() @ b.matrix_local).inverted() @ (want[b.parent.name].inverted() @ want[n])
        else:
            pb.matrix_basis = b.matrix_local.inverted() @ want[n]
        pb.keyframe_insert("location", frame=f); pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("scale", frame=f)
    if k == 0:
        if BAT:
            r_, l_ = BAT[0] / 100.0, BAT[1] / 100.0
            bpy.ops.mesh.primitive_cylinder_add(radius=r_, depth=l_, vertices=32, location=(0, 0, -l_ / 2))
            hnd = bpy.context.active_object
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -l_ - 0.275)); bl = bpy.context.active_object
            bl.scale = (0.108, 0.04, 0.55); bpy.ops.object.transform_apply(scale=True)
            bpy.ops.object.select_all(action="DESELECT"); hnd.select_set(True); bl.select_set(True)
            bpy.context.view_layer.objects.active = hnd; bpy.ops.object.join()
            bobj = bpy.context.active_object; bobj.name = "Ball"
        elif TORUS:
            bpy.ops.mesh.primitive_torus_add(major_radius=TORUS[0] / 100.0, minor_radius=TORUS[1] / 100.0, major_segments=64,
                                             minor_segments=16, rotation=(0, math.radians(90), 0))
            bobj = bpy.context.active_object; bobj.name = "Ball"
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=False); bpy.ops.object.shade_smooth()
        elif CYL:
            bpy.ops.mesh.primitive_cylinder_add(radius=CYL[0] / 100.0, depth=2 * CYL[1] / 100.0, vertices=48)
            bobj = bpy.context.active_object; bobj.name = "Ball"; bpy.ops.object.shade_smooth()
        elif FRU:
            bpy.ops.mesh.primitive_cone_add(radius1=FRU[0] / 100.0, radius2=FRU[1] / 100.0, depth=2 * FRU[2] / 100.0, vertices=64)
            bobj = bpy.context.active_object; bobj.name = "Ball"; bpy.ops.object.shade_smooth()
        elif BOX:
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            bobj = bpy.context.active_object; bobj.name = "Ball"
            bobj.scale = (BOX[0] / 50.0, BOX[1] / 50.0, BOX[2] / 50.0)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=BALL_R / 100.0)
            bobj = bpy.context.active_object; bobj.name = "Ball"; bpy.ops.object.shade_smooth()
        m = bpy.data.materials.new("Ball"); m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.95, 0.55, 0.1, 1)
        bobj.data.materials.append(m)
        bobj.rotation_mode = "QUATERNION"
    # the object's ORIENTATION (not a turn): its mirrored local axes in Blender's world are GR @ conv_q(q), as the table and the
    # ledge (identity in Unreal) get GR. The conjugation Gq is for a world-space turn (the bones use it); on an orientation it
    # adds GR's inverse inside the object and drew a game's bowl upside down beside the hands whenever GR is not identity.
    bobj.location = Gp(ball[:3]); bobj.rotation_quaternion = GR @ conv_q(ball[3:])
    bobj.keyframe_insert("location", frame=f); bobj.keyframe_insert("rotation_quaternion", frame=f)
sc.frame_start, sc.frame_end = 1, 1 + int(round((frames[-1][0] - t0) * fps))
# an extra static block (a ledge), in Unreal cm: ledge:cx,cy,cz,hx,hy,hz as the 5th argument
if len(a) > 4 and a[4].startswith("ledge:"):
    v = [float(x) for x in a[4][6:].split(",")]
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    lg = bpy.context.active_object; lg.name = "Ledge"
    lg.location = Gp(np.array(v[:3])); lg.scale = (2 * v[3] / 100.0, 2 * v[4] / 100.0, 2 * v[5] / 100.0)
    lg.rotation_mode = "QUATERNION"; lg.rotation_quaternion = GR
# the table GripScene.cpp builds: 42 x 42 cm, top at the ball's resting underside (OTable z 100 - radius)
top = 100.0 - BALL_R
bpy.ops.mesh.primitive_cube_add(size=1.0)
tab = bpy.context.active_object; tab.name = "Table"
tab.location = Gp(np.array([-24.0, 30.0, top * 0.5, 0, 0, 0, 1])[:3]); tab.scale = (0.42, 0.42, top / 100.0)
tab.rotation_mode = "QUATERNION"; tab.rotation_quaternion = GR
tm = bpy.data.materials.new("Table"); tm.use_nodes = True
tm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.3, 0.27, 1)
tab.data.materials.append(tm)
# one animation for the body and the ball: both actions on NLA tracks of the same name, exported as one glTF animation
for ob in (arm, bobj):
    act = ob.animation_data.action
    tr = ob.animation_data.nla_tracks.new(); tr.name = "Grip"
    tr.strips.new("Grip", 1, act)
    ob.animation_data.action = None
bpy.ops.export_scene.gltf(filepath=OUT, export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True)
print("POSES wrote", OUT)
