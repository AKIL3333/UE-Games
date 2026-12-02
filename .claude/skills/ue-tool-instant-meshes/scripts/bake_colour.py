"""bake_colour.py (Blender -b --factory-startup -P bake_colour.py -- <high.obj> <low.obj> <out dir> [size=2048] [ray=0.05])
Bakes the diffuse colour of a dense mesh (a scan, a generated model) onto its Instant Meshes remesh (Cycles, GPU when there is
one): smart-UV the low mesh, bake DIFFUSE COLOR selected-to-active, save <out>/low_baked.png and <out>/low_baked.obj (with UVs).
Both meshes must share scale and orientation (remesh and bake the same files). The high mesh's material must carry its colour
(an OBJ with an .mtl and texture, or vertex colours wired into Base Color).
Prints BAKE lines. Stops with BAKE_FAIL when a texture of the high mesh is missing (it would bake magenta) and when
more than 0.5 % of the bake comes out magenta (set BAKE_ALLOW_MAGENTA=1 for a model that really is magenta)."""
import bpy, sys, os, math, time

a = sys.argv[sys.argv.index("--") + 1:]
HIGH, LOW, OUT = a[0], a[1], a[2]
SIZE = int(a[3]) if len(a) > 3 else 2048
RAY = float(a[4]) if len(a) > 4 else 0.05                     # metres; start at 2-5 % of the object's size
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in new:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    if len(new) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


t0 = time.time()
hi = load(HIGH); hi.name = "High"
lo = load(LOW); lo.name = "Low"
print("BAKE loaded in %.0fs: high %d polys, low %d polys" % (time.time() - t0, len(hi.data.polygons), len(lo.data.polygons)))
missing = []
for ms in hi.material_slots:
    if ms.material and ms.material.use_nodes:
        for nd in ms.material.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and not nd.image.packed_file:
                f = bpy.path.abspath(nd.image.filepath)          # images load lazily: test the file, not has_data
                if not os.path.isfile(f):
                    missing.append(f)
if missing:
    print("BAKE_FAIL missing texture(s): %s - put each next to the OBJ (the .mtl path is relative)" % ", ".join(missing))
    sys.exit(1)

sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
sc.cycles.device = "CPU"
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind; prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            break
    except Exception:
        pass
sc.cycles.samples = 16

bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True); bpy.context.view_layer.objects.active = lo
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")
img = bpy.data.images.new("baked", SIZE, SIZE)
m = bpy.data.materials.new("LowBaked"); m.use_nodes = True; nt = m.node_tree
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
lo.data.materials.clear(); lo.data.materials.append(m); nt.nodes.active = tex
hi.select_set(True); lo.select_set(True); bpy.context.view_layer.objects.active = lo
t1 = time.time()
bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_selected_to_active=True, cage_extrusion=0.02, max_ray_distance=RAY, margin=8)
img.filepath_raw = os.path.join(OUT, "low_baked.png"); img.file_format = "PNG"; img.save()
import numpy as np
px = np.empty(SIZE * SIZE * 4, dtype=np.float32); img.pixels.foreach_get(px); px = px.reshape(-1, 4)
pink = float(((px[:, 0] > 0.9) & (px[:, 1] < 0.1) & (px[:, 2] > 0.9)).mean())
if pink > 0.005 and os.environ.get("BAKE_ALLOW_MAGENTA") != "1":
    print("BAKE_FAIL %.1f %% of the bake is magenta: a texture of the high mesh was not found" % (pink * 100))
    sys.exit(1)
bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True)
bpy.ops.wm.obj_export(filepath=os.path.join(OUT, "low_baked.obj"), export_selected_objects=True, export_uv=True, export_materials=True)
print("BAKE %dpx colour map in %.0fs (%s) -> %s" % (SIZE, time.time() - t1, sc.cycles.device, OUT))
