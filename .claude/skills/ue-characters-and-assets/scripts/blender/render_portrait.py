"""A lit close portrait of a character GLB, to look at before it goes to Unreal: the face, hair line, collar and hands read
up close or they do not. And a probe that names the mesh, material slot and UV under any pixel of that render.

    blender -b --factory-startup -P render_portrait.py -- <character.glb> <out.png> [--view face|bust|full] [--yaw 35]
            [--front -y] [--bone head] [--tex base_colour.png] [--res 768] [--samples 64] [--gpu] [--bg 0.09,0.12,0.19]
    blender -b --factory-startup -P render_portrait.py -- <character.glb> <out.png> <same view options> --probe 412,230 --probe 300,500

The camera frames the head bone (any bone whose name contains --bone, case-blind; else the top of the mesh) from the
character's front (--front: the axis the character faces after import, -y for most Blender exports; measure it, some imports
face +y) turned --yaw degrees to a three-quarter view. Lights: a warm key from the camera's side and above, a cool rim from
behind, a soft fill. --tex puts one colour texture on every material (for GLBs whose maps the game applies itself).
With --probe, nothing is rendered: each pixel (in the render's own pixels) is ray-cast from the same camera and printed as
PROBE px py object [material] uv (u, v) at (x, y, z). Use it to find which texel a fault sits on (an old cap's band painted
between hair cards, a sleeve badge wider than its paint-out) before fixing the texture painter.
Render every re-dressed scan this way before import, with every part shown (review renders that hid parts once missed a
jacket flap the export showed), and judge colour in the engine (Blender's sheen washes dark cloth grey).
"""
import bpy, math, os, sys
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PROBES = []
while "--probe" in ARGS:
    i = ARGS.index("--probe"); PROBES.append(tuple(float(v) for v in ARGS[i + 1].split(","))); del ARGS[i:i + 2]


def opt(name, default, cast=str):
    if name in ARGS: i = ARGS.index(name); v = ARGS[i + 1]; del ARGS[i:i + 2]; return cast(v)
    return default


VIEW = opt("--view", "face"); YAW = opt("--yaw", 35.0, float); FRONT = opt("--front", "-y"); BONE = opt("--bone", "head").lower()
TEX = opt("--tex", None); RES = opt("--res", 768, int); SAMPLES = opt("--samples", 64, int); BG = opt("--bg", "0.09,0.12,0.19")
GPU = "--gpu" in ARGS
if GPU: ARGS.remove("--gpu")
if len(ARGS) < 2: raise SystemExit("usage: -- <character.glb> <out.png> [options]")
GLB, OUT = os.path.abspath(ARGS[0]), os.path.abspath(ARGS[1])

bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene; meshes = [o for o in sc.objects if o.type == "MESH"]
if not meshes: raise SystemExit("no mesh in " + GLB)
dg = bpy.context.evaluated_depsgraph_get()
pts = [o.matrix_world @ v.co for o in meshes for v in o.evaluated_get(dg).to_mesh().vertices]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
height = hi.z - lo.z
head = None
for arm in [o for o in sc.objects if o.type == "ARMATURE"]:
    b = next((b for b in arm.data.bones if BONE in b.name.lower()), None)
    if b: head = arm.matrix_world @ b.head_local; break
if head is None: head = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z - 0.09 * height))

if TEX:
    img = bpy.data.images.load(os.path.abspath(TEX))
    for o in meshes:
        for m in o.data.materials:
            if not m: continue
            m.use_nodes = True; nt = m.node_tree; bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bs: t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; nt.links.new(t.outputs[0], bs.inputs["Base Color"])

axis = {"-y": Vector((0, -1, 0)), "+y": Vector((0, 1, 0)), "-x": Vector((-1, 0, 0)), "+x": Vector((1, 0, 0))}[FRONT]
c, s = math.cos(math.radians(YAW)), math.sin(math.radians(YAW))
dirn = Vector((axis.x * c - axis.y * s, axis.x * s + axis.y * c, 0)).normalized()        # from the character toward the camera
if VIEW == "face": tgt = head + Vector((0, 0, 0.05)); dist = max(0.9, 0.85 * height); lens = 85
elif VIEW == "bust": tgt = head - Vector((0, 0, 0.18 * height)); dist = max(1.4, 1.25 * height); lens = 70
else: tgt = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + 0.5 * height)); dist = 2.6 * height; lens = 50
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = lens
cam.location = tgt + dirn * dist + Vector((0, 0, 0.02 * dist)); cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
side = Vector((-dirn.y, dirn.x, 0))


def light(name, loc, energy, col, size):
    L = bpy.data.lights.new(name, "AREA"); L.energy = energy * dist ** 2; L.color = col; L.size = size * dist
    o = bpy.data.objects.new(name, L); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (tgt - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


light("Key", tgt + (dirn * 0.7 + side * 0.7 + Vector((0, 0, 0.45))) * dist, 52, (1.0, 0.88, 0.76), 0.5)
light("Rim", tgt + (-dirn * 0.6 - side * 0.6 + Vector((0, 0, 0.35))) * dist, 40, (0.55, 0.72, 1.0), 0.35)
light("Fill", tgt + (dirn * 0.6 - side * 0.7 - Vector((0, 0, 0.05))) * dist, 10, (0.7, 0.8, 1.0), 0.9)
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = tuple(float(v) for v in BG.split(",")) + (1.0,)
sc.render.resolution_x = sc.render.resolution_y = RES; sc.render.resolution_percentage = 100

if PROBES:
    dg = bpy.context.evaluated_depsgraph_get(); fr = cam.data.view_frame(scene=sc); M = cam.matrix_world
    tr, br, bl, tl = [M @ v for v in fr]                                    # view_frame: top-right, bottom-right, bottom-left, top-left
    for px, py in PROBES:
        u, v = px / RES, py / RES; p = tl.lerp(tr, u).lerp(bl.lerp(br, u), v); d = (p - M.translation).normalized()
        hit, loc, nrm, idx, ob, _ = sc.ray_cast(dg, M.translation, d)
        if not hit: print("PROBE", px, py, "miss", flush=True); continue
        ev = ob.evaluated_get(dg); me = ev.to_mesh(); poly = me.polygons[idx]
        mat = me.materials[poly.material_index].name if me.materials and me.materials[poly.material_index] else "-"
        uv = me.uv_layers.active.data[poly.loop_indices[0]].uv if me.uv_layers.active else None
        print("PROBE", px, py, ob.name, f"[{mat}]", "uv", tuple(round(x, 3) for x in uv) if uv else None, "at", tuple(round(x, 3) for x in loc), flush=True)
        ev.to_mesh_clear()
    print("PROBE_DONE"); sys.exit(0)

sc.render.engine = "CYCLES"; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
if GPU:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
        try: prefs.compute_device_type = kind; prefs.get_devices(); break
        except Exception: continue
    for dv in prefs.devices: dv.use = True
    sc.cycles.device = "GPU"
os.makedirs(os.path.dirname(OUT), exist_ok=True); sc.render.filepath = OUT
bpy.ops.render.render(write_still=True); print("PORTRAIT", OUT, "view", VIEW, "head", tuple(round(x, 3) for x in head), flush=True)
