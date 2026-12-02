"""restyle_asset.py: turn one fetched static model into a new, game-ready variant, baked and exported as a GLB.

  blender -b --factory-startup -P restyle_asset.py -- --in model.glb --out variant.glb [options]

Input: .glb .gltf .obj .fbx .stl .ply .blend (OBJ is read Y-up; --obj-up Z for Z-up files such as Google Scanned Objects) (static meshes; skinned characters are refused, see SKILL.md).
Output: one GLB at the input's real size, one material, one UV set (TEXCOORD_0), baked textures:
  albedo (sRGB), metal-rough (glTF layout: G roughness, B metallic, R ambient occlusion) and a tangent-space normal map.
  The PNGs are also written next to the GLB (<out>_albedo.png, _orm.png, _normal.png) for direct Unreal import.

Size (first): --scale F multiplies every length (print STLs are in millimetres: --scale 0.001);
              --height M scales uniformly to M metres tall. Without either, the file's own size is kept.
Shape (applied, in order):
  --squash F          height x F, width x 1/sqrt(F) (0.7 = squat, 1.3 = tall)
  --twist DEG         twist about the vertical axis (degrees over the full height)
  --taper F           taper toward the top (-1..1)
  --lowpoly R         decimate to ratio R (0.05-0.3) with flat shading: a faceted look
  --voxel N           block remesh with about N blocks across the longest side (16-64)
  --max-tris N        decimate to at most N triangles (budget), after everything else
Look (replaces or overlays the model's own colours):
  --mm PREFIX         a Material Maker export (PREFIX_albedo.png, PREFIX_orm.png or PREFIX_roughness.png, PREFIX_height.png
                      or PREFIX_normal.png) box-projected in object space; --mm-scale S tiles per metre (default 1.5).
                      Relief comes from the height map (--mm-depth M metres, default 0.01); the normal map is used only
                      when the export has no height map (its green is flipped from Unreal's DirectX convention)
  --clay R,G,B        one flat colour (0-1), e.g. 0.75,0.70,0.64
  --weather KIND      grime | moss | snow | burnt | gilded | dust, overlaid on the model's own colours; --weather-amount 0-2
  --hue DEG           rotate hue; --sat F saturation multiplier; --val F value multiplier
  --tint #RRGGBB      multiply by a colour (--tint-amount 0-1)
  --outline T         add an inverted-hull outline mesh, T metres thick, material M_Outline (black; set it Unlit in Unreal)
Bake:
  --size PX           texture size (default 1024; 2048 at most for game use)
  --ao                bake ambient occlusion into R of the ORM map (otherwise R = 1)
  --gpu               bake on the GPU (OptiX or CUDA) instead of the CPU
Prints RESTYLE_OK <out> tris=<n> on success."""
import argparse, math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="src", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--obj-up", default="Y", choices=["Y", "Z"])
ap.add_argument("--height", type=float); ap.add_argument("--scale", type=float)
ap.add_argument("--squash", type=float); ap.add_argument("--twist", type=float); ap.add_argument("--taper", type=float)
ap.add_argument("--lowpoly", type=float); ap.add_argument("--voxel", type=int); ap.add_argument("--max-tris", type=int)
ap.add_argument("--mm"); ap.add_argument("--mm-scale", type=float, default=1.5); ap.add_argument("--mm-depth", type=float, default=0.01)
ap.add_argument("--clay"); ap.add_argument("--weather"); ap.add_argument("--weather-amount", type=float, default=1.0)
ap.add_argument("--hue", type=float, default=0.0); ap.add_argument("--sat", type=float, default=1.0); ap.add_argument("--val", type=float, default=1.0)
ap.add_argument("--tint"); ap.add_argument("--tint-amount", type=float, default=0.6)
ap.add_argument("--outline", type=float)
ap.add_argument("--size", type=int, default=1024); ap.add_argument("--ao", action="store_true"); ap.add_argument("--gpu", action="store_true")
A = ap.parse_args(argv)
SRC, OUT = os.path.abspath(A.src), os.path.abspath(A.out)
STEM = os.path.splitext(OUT)[0]
NAME = os.path.splitext(os.path.basename(OUT))[0]

# ---------------------------------------------------------------- load
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
ext = os.path.splitext(SRC)[1].lower()
if ext in (".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=SRC)
elif ext == ".obj":
    bpy.ops.wm.obj_import(filepath=SRC, forward_axis="NEGATIVE_Z" if A.obj_up == "Y" else "Y", up_axis=A.obj_up)
elif ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=SRC)
elif ext == ".stl":
    bpy.ops.wm.stl_import(filepath=SRC)
elif ext == ".ply":
    bpy.ops.wm.ply_import(filepath=SRC)
elif ext == ".blend":
    with bpy.data.libraries.load(SRC) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        if o is not None:
            bpy.context.scene.collection.objects.link(o)
else:
    raise SystemExit("unsupported input " + ext)

for o in list(bpy.data.objects):
    if o.type in ("CAMERA", "LIGHT", "LIGHT_PROBE", "SPEAKER"):
        bpy.data.objects.remove(o)
if any(o.type == "ARMATURE" for o in bpy.data.objects):
    raise SystemExit("REFUSED: skinned model (armature found). This script is for static props; see SKILL.md for characters.")
meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.visible_get()]
if not meshes:
    raise SystemExit("no visible mesh in " + SRC)

# bake every transform and modifier into the meshes, then join them into one object
dg = bpy.context.evaluated_depsgraph_get()
for o in meshes:
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.transform(o.matrix_world)
    o.modifiers.clear(); o.parent = None; o.matrix_world = Matrix.Identity(4); o.data = me
for o in list(bpy.data.objects):
    if o not in meshes:
        bpy.data.objects.remove(o)
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
ob.name = NAME
if not ob.data.materials:
    ob.data.materials.append(bpy.data.materials.new("M_base"))


def bounds():
    vs = [v.co for v in ob.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return lo, hi


def apply_mod(m):
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)


def tris():
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


lo, hi = bounds()
if A.scale:
    ob.data.transform(Matrix.Diagonal((A.scale, A.scale, A.scale, 1))); lo, hi = bounds()
if A.height:
    f = A.height / max(hi.z - lo.z, 1e-6)
    ob.data.transform(Matrix.Diagonal((f, f, f, 1))); lo, hi = bounds()
SIZE = max(hi - lo)
print("RESTYLE in", os.path.basename(SRC), "tris", tris(), "size %.3f m" % SIZE, flush=True)

# ---------------------------------------------------------------- shape
base = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
if A.squash:
    w = 1.0 / math.sqrt(A.squash)
    ob.data.transform(Matrix.Translation(base) @ Matrix.Diagonal((w, w, A.squash, 1)) @ Matrix.Translation(-base))
for kind, val in (("TWIST", A.twist), ("TAPER", A.taper)):
    if val:
        e = bpy.data.objects.new("deform_origin", None); bpy.context.scene.collection.objects.link(e); e.location = base
        m = ob.modifiers.new(kind, "SIMPLE_DEFORM"); m.deform_method = kind; m.deform_axis = "Z"; m.origin = e
        m.angle = math.radians(val) if kind == "TWIST" else 0; m.factor = val if kind == "TAPER" else m.factor
        apply_mod(m); bpy.data.objects.remove(e)
# Steps that rebuild or thin the topology lose the model's UVs (voxel) or smear them (heavy decimation). Keep the
# deformed full-detail mesh as HI and bake its look onto the new mesh by ray projection (selected to active).
HI = None
if A.voxel or A.lowpoly or (A.max_tris and tris() > A.max_tris):
    HI = ob.copy(); HI.data = ob.data.copy(); HI.name = NAME + "_hi"; bpy.context.scene.collection.objects.link(HI)
    HI.select_set(False)
    ob.data.materials.clear(); ob.data.materials.append(bpy.data.materials.new("M_bake_target"))
if A.voxel:
    lo, hi = bounds()
    m = ob.modifiers.new("vox", "REMESH"); m.mode = "BLOCKS"; m.use_remove_disconnected = False
    m.octree_depth = max(3, min(9, int(round(math.log2(max(A.voxel, 2))))))
    apply_mod(m)
if A.lowpoly:
    m = ob.modifiers.new("lp", "DECIMATE"); m.ratio = A.lowpoly; apply_mod(m)
    for p in ob.data.polygons:
        p.use_smooth = False
if A.max_tris and tris() > A.max_tris:
    m = ob.modifiers.new("budget", "DECIMATE"); m.ratio = A.max_tris / tris(); apply_mod(m)
ob.data.validate()
print("RESTYLE shape done tris", tris(), flush=True)

# ---------------------------------------------------------------- new UVs for the bake
LOOKSRC = HI or ob                                   # the object whose own materials and UVs are sampled
old_uvs = [u.name for u in LOOKSRC.data.uv_layers]
if HI:
    while ob.data.uv_layers:
        ob.data.uv_layers.remove(ob.data.uv_layers[0])
bake_uv = ob.data.uv_layers.new(name="bake")
ob.data.uv_layers.active = bake_uv
bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")   # only ob: HI keeps its own UVs
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, scale_to_bounds=False)
bpy.ops.object.mode_set(mode="OBJECT")

# ---------------------------------------------------------------- look graph, one per material slot
def hexrgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x ** 2.2 for x in c] + [1.0]


def S(node, name):
    """The enabled socket called name (the Mix node has one A/B per data type)."""
    return next(s for s in node.inputs if s.name == name and s.enabled)


def const(nt, value):
    v = nt.nodes.new("ShaderNodeRGB" if hasattr(value, "__len__") else "ShaderNodeValue")
    v.outputs[0].default_value = value
    return v.outputs[0]


def upstream(nt, sock, fallback_value, uv_name):
    """The socket feeding a Principled input, pinning bare image nodes to the model's own UV map first."""
    n = nt.nodes
    if sock.links:
        for node in nt.nodes:
            if node.type == "TEX_IMAGE" and not node.inputs["Vector"].links and uv_name:
                u = n.new("ShaderNodeUVMap"); u.uv_map = uv_name; nt.links.new(u.outputs[0], node.inputs["Vector"])
        return sock.links[0].from_socket
    return const(nt, fallback_value)


def mm_tex(nt, suffix, non_color):
    p = "%s_%s.png" % (A.mm, suffix)
    if not os.path.exists(p):
        return None
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.projection = "BOX"; t.projection_blend = 0.25
    if non_color:
        t.image.colorspace_settings.name = "Non-Color"
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (A.mm_scale,) * 3
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    return t


WEATHER = {  # overlay colour (linear), roughness, metallic, where: 'up' faces or 'crevice'
    "grime": ((0.05, 0.04, 0.03), 0.95, 0.0, "crevice"), "moss": ((0.14, 0.27, 0.06), 0.9, 0.0, "up"),
    "snow": ((0.90, 0.92, 0.96), 0.55, 0.0, "up"), "burnt": ((0.015, 0.012, 0.01), 0.9, 0.0, "crevice"),
    "gilded": ((1.0, 0.70, 0.26), 0.3, 1.0, "all"), "dust": ((0.55, 0.48, 0.38), 0.95, 0.0, "up"),
}


def build_look(mat):
    """Returns (colour socket, roughness socket, metallic socket, normal socket or None) inside mat's node tree."""
    mat.use_nodes = True
    nt = mat.node_tree; n = nt.nodes; L = nt.links
    bsdf = next((x for x in n if x.type == "BSDF_PRINCIPLED"), None)
    uv0 = old_uvs[0] if old_uvs else None
    if bsdf is None:
        col = const(nt, list(mat.diffuse_color)); rough = const(nt, 0.6); metal = const(nt, 0.0); nrm = None
    else:
        col = upstream(nt, bsdf.inputs["Base Color"], list(bsdf.inputs["Base Color"].default_value), uv0)
        rough = upstream(nt, bsdf.inputs["Roughness"], bsdf.inputs["Roughness"].default_value, uv0)
        metal = upstream(nt, bsdf.inputs["Metallic"], bsdf.inputs["Metallic"].default_value, uv0)
        nrm = bsdf.inputs["Normal"].links[0].from_socket if bsdf.inputs["Normal"].links else None
    if A.mm:
        a = mm_tex(nt, "albedo", False)
        if a:
            col = a.outputs["Color"]
        o = mm_tex(nt, "orm", True)
        if o:
            sp = n.new("ShaderNodeSeparateColor"); L.new(o.outputs["Color"], sp.inputs[0]); rough = sp.outputs[1]; metal = sp.outputs[2]
        else:
            r = mm_tex(nt, "roughness", True)
            if r:
                rough = r.outputs["Color"]
        hgt = mm_tex(nt, "height", True)
        t = None if hgt else mm_tex(nt, "normal", True)
        if hgt:
            # Relief from the height map (white = high) through a Bump node: correct on every face. A box-projected
            # tangent-space normal map is read in the mesh UV's frame, which is turned against the projection axes
            # wherever the unwrap rotated an island, so its lighting would come out rotated there.
            bp = n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = A.mm_depth
            L.new(hgt.outputs["Color"], bp.inputs["Height"]); nrm = bp.outputs["Normal"]
        if t:
            # No height map in this export: fall back to the normal map. Material Maker's Unreal export writes DirectX
            # normals (green = -Y); Blender and glTF expect OpenGL (+Y), so flip green or bumps bake inverted.
            sp = n.new("ShaderNodeSeparateColor"); L.new(t.outputs["Color"], sp.inputs[0])
            inv = n.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; L.new(sp.outputs[1], inv.inputs[1])
            cc = n.new("ShaderNodeCombineColor"); L.new(sp.outputs[0], cc.inputs[0]); L.new(inv.outputs[0], cc.inputs[1]); L.new(sp.outputs[2], cc.inputs[2])
            nm = n.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.9; L.new(cc.outputs[0], nm.inputs["Color"]); nrm = nm.outputs[0]
    if A.clay:
        c = n.new("ShaderNodeRGB"); c.outputs[0].default_value = [float(x) for x in A.clay.split(",")] + [1.0]; col = c.outputs[0]
        v = n.new("ShaderNodeValue"); v.outputs[0].default_value = 0.85; rough = v.outputs[0]
        v2 = n.new("ShaderNodeValue"); v2.outputs[0].default_value = 0.0; metal = v2.outputs[0]
    if A.weather:
        oc, orough, ometal, where = WEATHER[A.weather]
        tc = n.new("ShaderNodeTexCoord"); noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 4.0 / max(SIZE, 1e-3)
        L.new(tc.outputs["Object"], noise.inputs["Vector"])
        ramp = n.new("ShaderNodeValToRGB")
        if where == "up":
            geo = n.new("ShaderNodeNewGeometry"); sep = n.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
            L.new(sep.outputs["Z"], ramp.inputs[0])
            ramp.color_ramp.elements[0].position = 0.45 if A.weather == "snow" else 0.3; ramp.color_ramp.elements[1].position = 0.75
        elif where == "crevice":
            ao = n.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.06 * SIZE; ao.samples = 16
            inv = n.new("ShaderNodeInvert"); L.new(ao.outputs["AO"], inv.inputs["Color"]); L.new(inv.outputs["Color"], ramp.inputs[0])
            ramp.color_ramp.elements[0].position = 0.0 if A.weather == "burnt" else 0.05
            ramp.color_ramp.elements[1].position = 0.2 if A.weather == "burnt" else 0.45
        else:
            ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
        f = n.new("ShaderNodeMath"); f.operation = "MULTIPLY"; L.new(ramp.outputs["Color"], f.inputs[0]); L.new(noise.outputs["Fac"], f.inputs[1])
        g = n.new("ShaderNodeMath"); g.operation = "MULTIPLY"; g.use_clamp = True; g.inputs[1].default_value = 1.8 * A.weather_amount
        L.new(f.outputs[0], g.inputs[0]); fac = g.outputs[0]
        if where == "all":
            fac = ramp.outputs["Color"]
        mc = n.new("ShaderNodeMix"); mc.data_type = "RGBA"; L.new(fac, S(mc, "Factor")); L.new(col, S(mc, "A"))
        S(mc, "B").default_value = (*oc, 1); col = mc.outputs[2]
        for which, target in (("rough", orough), ("metal", ometal)):
            mf = n.new("ShaderNodeMix"); mf.data_type = "FLOAT"; L.new(fac, S(mf, "Factor"))
            L.new(rough if which == "rough" else metal, S(mf, "A")); S(mf, "B").default_value = target
            if which == "rough":
                rough = mf.outputs[0]
            else:
                metal = mf.outputs[0]
    if A.hue or A.sat != 1.0 or A.val != 1.0:
        h = n.new("ShaderNodeHueSaturation"); h.inputs["Hue"].default_value = (0.5 + A.hue / 360.0) % 1.0
        h.inputs["Saturation"].default_value = A.sat; h.inputs["Value"].default_value = A.val
        L.new(col, h.inputs["Color"]); col = h.outputs["Color"]
    if A.tint:
        mt = n.new("ShaderNodeMix"); mt.data_type = "RGBA"; mt.blend_type = "MULTIPLY"; S(mt, "Factor").default_value = A.tint_amount
        L.new(col, S(mt, "A")); S(mt, "B").default_value = hexrgb(A.tint); col = mt.outputs[2]
    return nt, col, rough, metal, nrm


# ---------------------------------------------------------------- bake
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 16 if (A.ao or A.weather) else 1
if A.gpu:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev; prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == dev
                sc.cycles.device = "GPU"; break
        except TypeError:
            continue
sc.render.bake.margin = 8

imgs = {k: bpy.data.images.new("%s_%s" % (NAME, k), A.size, A.size, alpha=False) for k in ("albedo", "orm", "normal")}
for k in ("orm", "normal"):
    imgs[k].colorspace_settings.name = "Non-Color"
looks, targets = [], []


def add_target(nt):
    tgt = nt.nodes.new("ShaderNodeTexImage"); tgt.interpolation = "Closest"
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "bake"; nt.links.new(uvn.outputs[0], tgt.inputs["Vector"])
    nt.nodes.active = tgt; targets.append(tgt)


if HI:                                               # the low mesh only receives: one material holding the target image
    tm = ob.material_slots[0].material; tm.use_nodes = True; add_target(tm.node_tree)
if not LOOKSRC.material_slots:
    LOOKSRC.data.materials.append(bpy.data.materials.new("M_base"))
for slot in LOOKSRC.material_slots:
    m = slot.material.copy() if slot.material else bpy.data.materials.new("M_slot")
    slot.material = m
    nt, col, rough, metal, nrm = build_look(m)
    out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None) or nt.nodes.new("ShaderNodeOutputMaterial")
    if not HI:
        add_target(nt)
    em = nt.nodes.new("ShaderNodeEmission"); pb = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if nrm is not None:
        nt.links.new(nrm, pb.inputs["Normal"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.05 * SIZE; ao.samples = 16
    comb = nt.nodes.new("ShaderNodeCombineColor")
    if A.ao:
        nt.links.new(ao.outputs["AO"], comb.inputs[0])
    else:
        comb.inputs[0].default_value = 1.0
    nt.links.new(rough, comb.inputs[1]); nt.links.new(metal, comb.inputs[2])
    looks.append(dict(nt=nt, out=out, em=em, pb=pb, col=col, comb=comb))


def bake(kind):
    for t in targets:
        t.image = imgs[kind]
    for lk in looks:
        nt = lk["nt"]
        for l in list(lk["out"].inputs["Surface"].links):
            nt.links.remove(l)
        if kind == "normal":
            nt.links.new(lk["pb"].outputs[0], lk["out"].inputs["Surface"])
        else:
            for l in list(lk["em"].inputs["Color"].links):
                nt.links.remove(l)
            nt.links.new(lk["col"] if kind == "albedo" else lk["comb"].outputs[0], lk["em"].inputs["Color"])
            nt.links.new(lk["em"].outputs[0], lk["out"].inputs["Surface"])
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    kw = dict(uv_layer="bake", use_clear=True)
    if HI:
        HI.select_set(True)
        kw.update(use_selected_to_active=True, cage_extrusion=0.06 * SIZE, max_ray_distance=0.0)   # 0 = no limit
    if kind == "normal":
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", **kw)
    else:
        bpy.ops.object.bake(type="EMIT", **kw)
    p = "%s_%s.png" % (STEM, kind)
    imgs[kind].filepath_raw = p; imgs[kind].file_format = "PNG"; imgs[kind].save()
    print("RESTYLE baked", kind, flush=True)


for k in ("albedo", "orm", "normal"):
    bake(k)

# ---------------------------------------------------------------- final material, one UV set
fm = bpy.data.materials.new("M_" + NAME); fm.use_nodes = True
nt = fm.node_tree; n = nt.nodes; L = nt.links; b = n["Principled BSDF"]
ta = n.new("ShaderNodeTexImage"); ta.image = bpy.data.images.load("%s_albedo.png" % STEM)
to = n.new("ShaderNodeTexImage"); to.image = bpy.data.images.load("%s_orm.png" % STEM); to.image.colorspace_settings.name = "Non-Color"
tn = n.new("ShaderNodeTexImage"); tn.image = bpy.data.images.load("%s_normal.png" % STEM); tn.image.colorspace_settings.name = "Non-Color"
sp = n.new("ShaderNodeSeparateColor"); nm = n.new("ShaderNodeNormalMap")
L.new(ta.outputs["Color"], b.inputs["Base Color"]); L.new(to.outputs["Color"], sp.inputs[0])
L.new(sp.outputs[1], b.inputs["Roughness"]); L.new(sp.outputs[2], b.inputs["Metallic"])
L.new(tn.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs[0], b.inputs["Normal"])
ob.data.materials.clear(); ob.data.materials.append(fm)
for p in ob.data.polygons:
    p.material_index = 0
for name in [u.name for u in ob.data.uv_layers if u.name != "bake"]:
    ob.data.uv_layers.remove(ob.data.uv_layers[name])
ob.data.uv_layers["bake"].name = "UVMap"
for a in list(ob.data.color_attributes):
    ob.data.color_attributes.remove(a)          # the baked albedo already holds any vertex colour

if HI:
    bpy.data.objects.remove(HI)
objs = [ob]
if A.outline:
    hull = ob.copy(); hull.data = ob.data.copy(); hull.name = NAME + "_outline"; bpy.context.scene.collection.objects.link(hull)
    bm = bmesh.new(); bm.from_mesh(hull.data); bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * A.outline
    bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(hull.data); bm.free()
    om = bpy.data.materials.new("M_Outline"); om.use_nodes = True; om.use_backface_culling = True
    om.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1)
    om.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    hull.data.materials.clear(); hull.data.materials.append(om)
    objs.append(hull)

bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True)
print("RESTYLE_OK %s tris=%d size=%.3fm" % (OUT, tris(), max(bounds()[1] - bounds()[0])), flush=True)
