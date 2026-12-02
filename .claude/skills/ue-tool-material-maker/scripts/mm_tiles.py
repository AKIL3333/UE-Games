"""mm_tiles.py (Blender -b --factory-startup -P mm_tiles.py -- <tex dir> <out png> <cols> <name,name,...>)
Material Maker exports (albedo, normal, ORM = occlusion/roughness/metallic, height) on lit sample tiles: each tile is a
subdivided plane displaced by the height map, under a low sun so relief and roughness show. One tile per material, in a grid,
with its name under it. Cycles on the GPU.
Each map is <name>_<channel>.png in <tex dir> or any folder under it (mm_batch.sh writes one folder per graph); a material
with no albedo prints MM_TILES_PROBLEM and the script exits 1, rather than render a blank tile."""
import bpy, sys, os, math, glob

a = sys.argv[sys.argv.index("--") + 1:]
TEX, OUT, COLS, NAMES = a[0], a[1], int(a[2]), a[3].split(",")
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        pr.compute_device_type = kind; pr.get_devices()
        if any(d.type == kind for d in pr.devices):
            for d in pr.devices:
                d.use = d.type == kind
            break
    except Exception:
        pass
sc.cycles.device = "GPU"; sc.cycles.samples = 64; sc.cycles.use_denoising = True


def find(n, ch):
    p = os.path.join(TEX, "%s_%s.png" % (n, ch))
    if os.path.exists(p):
        return p
    hits = sorted(glob.glob(os.path.join(TEX, "**", "%s_%s.png" % (n, ch)), recursive=True))
    return hits[0] if hits else None


MISSING = [n for n in NAMES if find(n, "albedo") is None]
for n in MISSING:
    print("MM_TILES_PROBLEM no %s_albedo.png in %s or its subfolders" % (n, TEX))


def img(n, ch, non_color):
    p = find(n, ch)
    if p is None:
        return None
    im = bpy.data.images.load(p)
    if non_color:
        im.colorspace_settings.name = "Non-Color"
    return im


ROWS = math.ceil(len(NAMES) / COLS)
for i, n in enumerate(NAMES):
    col, row = i % COLS, i // COLS
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(col * 1.15, -row * 1.3, 0))
    ob = bpy.context.active_object; ob.name = n
    sub = ob.modifiers.new("sub", "SUBSURF"); sub.subdivision_type = "SIMPLE"; sub.levels = sub.render_levels = 7
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    al = img(n, "albedo", False)
    if al:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = al; nt.links.new(t.outputs["Color"], bs.inputs["Base Color"])
    orm = img(n, "orm", True)
    if orm:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = orm
        sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t.outputs["Color"], sp.inputs["Color"])
        nt.links.new(sp.outputs["Green"], bs.inputs["Roughness"]); nt.links.new(sp.outputs["Blue"], bs.inputs["Metallic"])
    nm = img(n, "normal", True)
    if nm:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = nm
        nmn = nt.nodes.new("ShaderNodeNormalMap"); nmn.inputs["Strength"].default_value = 1.0
        nt.links.new(t.outputs["Color"], nmn.inputs["Color"]); nt.links.new(nmn.outputs["Normal"], bs.inputs["Normal"])
    hi = img(n, "height", True)
    if hi:
        tx = bpy.data.textures.new(n + "_h", "IMAGE"); tx.image = hi
        dm = ob.modifiers.new("disp", "DISPLACE"); dm.texture = tx; dm.texture_coords = "UV"; dm.strength = 0.06; dm.mid_level = 0.5
    ob.data.materials.append(m)
    bpy.ops.object.text_add(location=(col * 1.15 - 0.48, -row * 1.3 - 0.62, 0))
    tx_ob = bpy.context.active_object; tx_ob.data.body = n.replace("_", " "); tx_ob.data.size = 0.085
    tm = bpy.data.materials.new("txt"); tm.use_nodes = True; tm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.02, 0.025, 1)
    tx_ob.data.materials.append(tm)
cx, cy = (COLS - 1) * 1.15 / 2, -(ROWS - 1) * 1.3 / 2
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = max(COLS * 1.15, ROWS * 1.3 * 16 / 9) * 1.04
cam.location = (cx, cy - 0.06, 10); cam.rotation_euler = (0, 0, 0)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 4.0; sun.data.angle = math.radians(2); sun.rotation_euler = (math.radians(55), 0, math.radians(35))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.63, 0.66, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("MMT rendered", len(NAMES), "->", OUT)
if MISSING:
    sys.exit(1)   # a blank tile is not a result: the material's maps were not found
