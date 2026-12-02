"""render_hold.py: stills of a pose-dump GLB (poses_to_glb.py) at given times, framed on the held object (named Ball) and the
right hand, from three sides. blender -b --factory-startup -P render_hold.py -- <run.glb> <out_prefix> <t1,t2,...> [side=r]"""
import bpy, sys
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
GLB, OUT, TS = a[0], a[1], [float(x) for x in a[2].split(",")]
SIDE = a[3] if len(a) > 3 else "r"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
ball = next(o for o in sc.objects if o.name.startswith("Ball"))
fps = sc.render.fps / sc.render.fps_base
sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.render.resolution_x = 560; sc.render.resolution_y = 560
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.47, 0.5, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.2
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 45
for t in TS:
    sc.frame_set(int(round(t * fps)) + 1)
    hand = arm.matrix_world @ arm.pose.bones["hand_" + SIDE].head
    c = 0.5 * (ball.matrix_world.translation + hand)
    for i, d in enumerate([Vector((0.45, 0, 0.12)), Vector((0, 0.45, 0.1)), Vector((-0.25, -0.3, 0.35))]):
        cam.location = c + d
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = "%s_t%.1f_%d.png" % (OUT, t, i)
        bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)
