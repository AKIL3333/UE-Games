"""look_preview.py: a contact page of models spinning once (or one still), each with a label, to compare sources and looks.
blender -b --factory-startup -P look_preview.py -- <spec.json> <frames dir>
spec: {"title": str, "frames": 96 (1 = one still), "samples": 24, "layout": "grid"|"row", "cols": 4,
       "items": [{"file": path (.glb .gltf .obj .fbx .stl .ply .blend), "label": str, "src": str, "style": optional}]}
Each model is fitted to the same box. Styles render a look without changing the file (to choose one before baking it
with restyle_asset.py): real (default), clay, toon, ink, holo, wire, lowpoly, voxel, grime, moss, snow, burnt, gilded,
squash, twist, taper, and mm:<name> for a Material Maker export <name>_albedo/_orm/_normal.png in $MM_TEX_DIR.
Frames go to <frames dir>/f_0001.jpg ...; make a video with ffmpeg -framerate 24 -i f_%04d.jpg."""
import sys, os, json, math
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SPEC = json.load(open(argv[0]))
OUTD = argv[1]
os.makedirs(OUTD, exist_ok=True)
FR = SPEC.get("frames", 96)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)


def load(p):
    before = set(bpy.data.objects)
    ext = os.path.splitext(p)[1].lower()
    if ext == ".obj":
        bpy.ops.wm.obj_import(filepath=p, forward_axis="Y", up_axis="Z")
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=p)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=p)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=p)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=p)
    elif ext == ".blend":
        with bpy.data.libraries.load(p) as (src, dst):
            dst.objects = [n for n in src.objects]
        for o in dst.objects:
            if o is not None and o.type in ("MESH", "EMPTY", "CURVE"):
                bpy.context.collection.objects.link(o)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:                      # drop cameras/lights shipped inside files
        if o.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(o)
    return [o for o in bpy.data.objects if o not in before]


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" and o.visible_get() is not False for c in o.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def mat(name, color, rough=0.5, metal=0.0, emit=None, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = 3.0
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    return m


def toon_mat(base):
    m = bpy.data.materials.new("toon"); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; L = nt.links
    for x in list(n):
        if x.type != "OUTPUT_MATERIAL":
            n.remove(x)
    out = [x for x in n if x.type == "OUTPUT_MATERIAL"][0]
    d = n.new("ShaderNodeBsdfDiffuse"); d.inputs["Color"].default_value = (*base, 1)
    s2r = n.new("ShaderNodeShaderToRGB")
    ramp = n.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (base[0] * .35, base[1] * .35, base[2] * .45, 1)
    ramp.color_ramp.elements[1].position = 0.25; ramp.color_ramp.elements[1].color = (*base, 1)
    e = ramp.color_ramp.elements.new(0.75); e.color = (min(1, base[0] * 1.3 + .1), min(1, base[1] * 1.3 + .1), min(1, base[2] * 1.3 + .1), 1)
    em = n.new("ShaderNodeEmission")
    L.new(d.outputs[0], s2r.inputs[0]); L.new(s2r.outputs[0], ramp.inputs[0]); L.new(ramp.outputs[0], em.inputs[0]); L.new(em.outputs[0], out.inputs[0])
    return m


def holo_mat():
    m = bpy.data.materials.new("holo"); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; L = nt.links
    for x in list(n):
        if x.type != "OUTPUT_MATERIAL":
            n.remove(x)
    out = [x for x in n if x.type == "OUTPUT_MATERIAL"][0]
    lw = n.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.25
    em = n.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.2, 0.9, 1.0, 1); em.inputs["Strength"].default_value = 6
    tr = n.new("ShaderNodeBsdfTransparent")
    mix = n.new("ShaderNodeMixShader")
    L.new(lw.outputs["Facing"], mix.inputs[0]); L.new(tr.outputs[0], mix.inputs[1]); L.new(em.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0])
    return m


def outline(o, thick):
    mo = o.modifiers.new("outline", "SOLIDIFY"); mo.thickness = abs(thick); mo.use_flip_normals = True; mo.offset = 1
    mo.use_even_offset = False; mo.use_rim = False
    mo.material_offset = len(o.data.materials)
    blk = bpy.data.materials.get("outline_black")
    if blk is None:          # inverted hull for Cycles: transparent where the flipped hull faces the camera, black at the silhouette
        blk = bpy.data.materials.new("outline_black"); blk.use_nodes = True
        nt = blk.node_tree; nn = nt.nodes; L = nt.links
        for x in list(nn):
            if x.type != "OUTPUT_MATERIAL":
                nn.remove(x)
        out = [x for x in nn if x.type == "OUTPUT_MATERIAL"][0]
        geo = nn.new("ShaderNodeNewGeometry"); tr = nn.new("ShaderNodeBsdfTransparent")
        em = nn.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.01, 0.01, 0.01, 1); em.inputs["Strength"].default_value = 1
        mix = nn.new("ShaderNodeMixShader")
        L.new(geo.outputs["Backfacing"], mix.inputs[0]); L.new(em.outputs[0], mix.inputs[1]); L.new(tr.outputs[0], mix.inputs[2])
        L.new(mix.outputs[0], out.inputs[0])
    o.data.materials.append(blk)


MMDIR = os.environ.get("MM_TEX_DIR", "")


def mm_mat(name, size):
    """A Material Maker texture set (albedo / normal / ORM) on box projection: works on any mesh, no UVs needed."""
    m = bpy.data.materials.new("mm_" + name); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; L = nt.links
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.5 / size, 2.5 / size, 2.5 / size)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])

    def tex(suffix, non_color=False):
        p = os.path.join(MMDIR, "%s_%s.png" % (name, suffix))
        if not os.path.exists(p):
            return None
        t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.projection = "BOX"; t.projection_blend = 0.25
        if non_color:
            t.image.colorspace_settings.name = "Non-Color"
        L.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    a = tex("albedo")
    if a:
        L.new(a.outputs["Color"], b.inputs["Base Color"])
    o = tex("orm", True)
    if o:
        sep = n.new("ShaderNodeSeparateColor"); L.new(o.outputs["Color"], sep.inputs[0])
        L.new(sep.outputs[1], b.inputs["Roughness"]); L.new(sep.outputs[2], b.inputs["Metallic"])
    hg = tex("height", True)
    nm = None if hg else tex("normal", True)
    if hg:
        # relief from the height map (white = high): right on every face, unlike a box-projected tangent normal map
        bp = n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.01 * size
        L.new(hg.outputs["Color"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    if nm:
        # no height map: Material Maker's Unreal export is DirectX (green = -Y); Blender expects OpenGL: flip green
        sp = n.new("ShaderNodeSeparateColor"); L.new(nm.outputs["Color"], sp.inputs[0])
        inv = n.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; L.new(sp.outputs[1], inv.inputs[1])
        cc = n.new("ShaderNodeCombineColor"); L.new(sp.outputs[0], cc.inputs[0]); L.new(inv.outputs[0], cc.inputs[1]); L.new(sp.outputs[2], cc.inputs[2])
        nmn = n.new("ShaderNodeNormalMap"); nmn.inputs["Strength"].default_value = 0.8
        L.new(cc.outputs[0], nmn.inputs["Color"]); L.new(nmn.outputs[0], b.inputs["Normal"])
    return m


def weather_mat(base_mat, kind, size):
    """Procedural overlay on top of the model's own material: dirt in crevices, moss/snow on upward faces, char, gilding."""
    m = base_mat.copy() if base_mat else bpy.data.materials.new("w"); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; L = nt.links
    out = [x for x in n if x.type == "OUTPUT_MATERIAL"][0]
    orig = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
    geo = n.new("ShaderNodeNewGeometry"); sep = n.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
    noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 6.0 / max(size, 1e-4) * 1.0
    tc = n.new("ShaderNodeTexCoord"); L.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB"); mixf = n.new("ShaderNodeMath"); mixf.operation = "MULTIPLY"
    over = n.new("ShaderNodeBsdfPrincipled")
    if kind in ("moss", "snow"):
        L.new(sep.outputs["Z"], ramp.inputs[0])
        ramp.color_ramp.elements[0].position = 0.35 if kind == "moss" else 0.45; ramp.color_ramp.elements[1].position = 0.7
        over.inputs["Base Color"].default_value = (0.16, 0.30, 0.07, 1) if kind == "moss" else (0.92, 0.94, 0.97, 1)
        over.inputs["Roughness"].default_value = 0.9 if kind == "moss" else 0.55
    else:
        ao = n.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.08 * size
        inv = n.new("ShaderNodeInvert"); L.new(ao.outputs["AO"], inv.inputs["Color"])
        L.new(inv.outputs["Color"], ramp.inputs[0])
        ramp.color_ramp.elements[0].position = 0.05; ramp.color_ramp.elements[1].position = 0.45
        if kind == "grime":
            over.inputs["Base Color"].default_value = (0.06, 0.045, 0.03, 1); over.inputs["Roughness"].default_value = 0.95
        elif kind == "burnt":
            ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[1].position = 0.15
            over.inputs["Base Color"].default_value = (0.015, 0.012, 0.01, 1); over.inputs["Roughness"].default_value = 0.9
            over.inputs["Emission Color"].default_value = (1.0, 0.25, 0.02, 1); over.inputs["Emission Strength"].default_value = 0.0
        elif kind == "gilded":
            ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[1].position = 0.05
            ramp.color_ramp.elements[0].color = (1, 1, 1, 1); ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
            over.inputs["Base Color"].default_value = (1.0, 0.72, 0.28, 1); over.inputs["Metallic"].default_value = 1.0
            over.inputs["Roughness"].default_value = 0.3
    L.new(ramp.outputs["Color"], mixf.inputs[0]); L.new(noise.outputs["Fac"], mixf.inputs[1])
    gain = n.new("ShaderNodeMath"); gain.operation = "MULTIPLY"; gain.inputs[1].default_value = 1.8; gain.use_clamp = True
    L.new(mixf.outputs[0], gain.inputs[0])
    mix = n.new("ShaderNodeMixShader"); L.new(gain.outputs[0], mix.inputs[0])
    if orig is not None:
        L.new(orig, mix.inputs[1])
    L.new(over.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs["Surface"])
    return m


def apply_style(meshes, style, size, piv=None):
    if style in (None, "real"):
        return
    if style.startswith("mm:"):
        mmm = mm_mat(style[3:], size)
        for o in meshes:
            o.data.materials.clear(); o.data.materials.append(mmm)
        return
    if style in ("grime", "moss", "snow", "burnt", "gilded"):
        for o in meshes:
            for i, sl in enumerate(o.material_slots):
                sl.material = weather_mat(sl.material, style, size)
            if not o.material_slots:
                o.data.materials.append(weather_mat(None, style, size))
        return
    if style in ("squash", "twist", "taper"):
        if style == "squash":
            piv["squash"] = True          # applied to the upright pivot in the scale pass (files are often Y-up inside)
            return
        dfm = bpy.data.objects.new("dfm", None); bpy.context.collection.objects.link(dfm)
        dfm.parent = piv                  # world-upright deform origin at the model's base, spinning with it
        for o in meshes:
            dm = o.modifiers.new(style, "SIMPLE_DEFORM"); dm.deform_method = "TWIST" if style == "twist" else "TAPER"
            dm.factor = 1.0 if style == "twist" else 0.6; dm.deform_axis = "Z"; dm.origin = dfm
        return
    for o in meshes:
        size_w = size
        size = size_w / max(max(o.matrix_world.to_scale()), 1e-6)   # modifiers work in the object's own units
        if style == "toon":
            o.data.materials.clear(); o.data.materials.append(toon_mat((0.85, 0.45, 0.25))); outline(o, -0.012 * size)
        elif style == "clay":
            o.data.materials.clear(); o.data.materials.append(mat("clay", (0.75, 0.70, 0.64), 0.9))
        elif style == "holo":
            o.data.materials.clear(); o.data.materials.append(holo_mat())
        elif style == "wire":
            o.data.materials.clear(); o.data.materials.append(mat("gold", (1.0, 0.75, 0.3), 0.25, 1.0))
            w = o.modifiers.new("wire", "WIREFRAME"); w.thickness = 0.0025 * size; w.use_boundary = True
            w.use_even_offset = False; w.use_relative_offset = False   # even offset explodes on sliver triangles
        elif style == "lowpoly":
            d = o.modifiers.new("dec", "DECIMATE"); d.ratio = 0.06
            o.data.materials.clear(); o.data.materials.append(mat("lp", (0.35, 0.55, 0.85), 0.6))
            for p in o.data.polygons:
                p.use_smooth = False
        elif style == "voxel":
            r = o.modifiers.new("vox", "REMESH"); r.mode = "BLOCKS"; r.octree_depth = 6; r.use_remove_disconnected = False
            o.data.materials.clear(); o.data.materials.append(mat("vox", (0.45, 0.75, 0.35), 0.7))
        elif style == "ink":
            o.data.materials.clear(); o.data.materials.append(toon_mat((0.93, 0.91, 0.86))); outline(o, -0.02 * size)
        size = size_w


items = SPEC["items"]
n = len(items)
layout = SPEC.get("layout", "grid")
cols = SPEC.get("cols", 3) if layout == "grid" else n
rows = math.ceil(n / cols)
CELL = 1.0
infos = []
for i, it in enumerate(items):
    objs = load(it["file"])
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes:
        print("TT no mesh", it["file"]); continue
    for o in objs:                       # bake object transforms into a fresh pivot
        o.select_set(False)
    bpy.context.view_layer.update()
    lo, hi = bbox(objs)
    size = max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z)
    roots = [o for o in objs if o.parent is None]
    piv = bpy.data.objects.new("piv%d" % i, None); bpy.context.collection.objects.link(piv)
    c = (lo + hi) / 2
    for r in roots:
        r.location -= Vector((c.x, c.y, lo.z))
        r.parent = piv
    tot = sum(len(o.data.polygons) for o in meshes)
    if tot > 600000:                     # shrink very heavy models once at load (a 15 M-face tree re-syncs every frame)
        for o in meshes:
            for ps in list(o.modifiers):
                if ps.type == "PARTICLE_SYSTEM":
                    o.modifiers.remove(ps)
            if len(o.data.polygons) > 20000:
                dm = o.modifiers.new("shrink", "DECIMATE"); dm.ratio = max(0.02, 500000 / tot)
                bpy.context.view_layer.objects.active = o
                try:
                    bpy.ops.object.modifier_apply(modifier=dm.name)
                except Exception as e:
                    print("TT decimate", o.name, e)
        print("TT shrank", it.get("label"), tot, "->", sum(len(o.data.polygons) for o in meshes), flush=True)
    apply_style(meshes, it.get("style"), size, piv)
    col, row = i % cols, i // cols
    x = (col - (cols - 1) / 2) * CELL * (1.25 if layout == "grid" else SPEC.get("gap", 1.0))
    z = -(row) * CELL * 1.55
    piv.location = (x, 0, z)
    piv.rotation_euler = (0, 0, math.radians(-25))
    piv.keyframe_insert("rotation_euler", index=2, frame=1)
    piv.rotation_euler = (0, 0, math.radians(-25 + 360))
    piv.keyframe_insert("rotation_euler", index=2, frame=FR + 1)
    for fc in piv.animation_data.action.fcurves if hasattr(piv.animation_data.action, "fcurves") else []:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    infos.append((x, z, it, piv, size))
    print("TT", i, it.get("label"), "faces", sum(len(o.data.polygons) for o in meshes), flush=True)

# scale: "box" fits each model to its cell; "real" keeps relative sizes (the tallest fills the cell)
big = max((inf[4] for inf in infos), default=1.0)
for x, z, it, piv, size in infos:
    s = 0.82 * CELL / max(size if SPEC.get("fit", "box") == "box" else big, 1e-4)
    piv.scale = (s * 1.3, s * 1.3, s * 0.62) if piv.get("squash") else (s, s, s)
infos = [(x, z, it) for x, z, it, piv, size in infos]
PED = min(0.38, 0.45 * SPEC.get("gap", 1.0)) if layout == "row" else 0.38

# linear interpolation for layered actions (Blender 4.4+)
try:
    for a in bpy.data.actions:
        for layer in getattr(a, "layers", []):
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        for k in fc.keyframe_points:
                            k.interpolation = "LINEAR"
except Exception as e:
    print("TT interp", e)

FONT = bpy.data.fonts.load("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") else None


def text(body, loc, size, color):
    bpy.ops.object.text_add(location=loc)
    t = bpy.context.active_object; t.data.body = body; t.data.align_x = "CENTER"; t.data.size = size
    if FONT:
        t.data.font = FONT
    t.rotation_euler = (math.radians(90), 0, 0)
    m = mat("txt", color, 1.0); m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*color, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.0
    t.data.materials.append(m)


for x, z, it in infos:
    fs = 1.0 if layout == "grid" else min(1.0, SPEC.get("gap", 1.0) * 1.1)
    text(it.get("label", "")[:34], (x, -PED, z - 0.13), 0.062 * fs, (0.92, 0.92, 0.9))
    text(it.get("src", "")[:44], (x, -PED, z - 0.22), 0.045 * fs, (0.55, 0.78, 0.85))
    bpy.ops.mesh.primitive_cylinder_add(radius=PED, depth=0.04, location=(x, 0, z - 0.02))
    bpy.context.active_object.data.materials.append(mat("ped", (0.12, 0.13, 0.14), 0.6))

# world, lights
world = bpy.data.worlds.new("w"); bpy.context.scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.035, 0.04, 0.045, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
for name, rot, energy, ang in (("key", (50, 0, 35), 4.0, 4), ("fill", (70, 0, -60), 1.2, 15), ("rim", (60, 0, 160), 3.0, 3)):
    L = bpy.data.lights.new(name, "SUN"); L.energy = energy; L.angle = math.radians(ang)
    ob = bpy.data.objects.new(name, L); bpy.context.collection.objects.link(ob)
    ob.rotation_euler = [math.radians(a) for a in rot]

W = (cols - 1) * CELL * (1.25 if layout == "grid" else SPEC.get("gap", 1.0)) + CELL * 1.1
H = (rows - 1) * CELL * 1.55 + CELL * 1.35
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); bpy.context.collection.objects.link(cam)
cam.data.lens = 50
aspect = 16 / 9
fit_w = max(W, H * aspect)
dist = fit_w / (2 * math.tan(cam.data.angle_x / 2)) * 1.04 if hasattr(cam.data, "angle_x") else fit_w * 1.5
zc = -(rows - 1) * CELL * 1.55 / 2 + 0.25
cam.location = (0, -dist, zc + dist * 0.12)
cam.rotation_euler = (math.radians(90 - math.degrees(math.atan2(dist * 0.12 - 0.05, dist))), 0, 0)
sc = bpy.context.scene; sc.camera = cam
sc.frame_start, sc.frame_end = 1, FR
sc.render.engine = "CYCLES"; sc.cycles.samples = SPEC.get("samples", 24); sc.cycles.use_denoising = True
sc.render.use_persistent_data = True     # keep the scene on the GPU between frames; only the spin changes
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
    sc.cycles.denoiser = "OPTIX"
except Exception as e:
    print("TT gpu", e)
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 90
sc.view_settings.view_transform = "AgX"
sc.render.filepath = os.path.join(OUTD, "f_")
bpy.ops.render.render(animation=True)
print("TT_DONE", OUTD, len(infos))
