"""prep_props.py (Blender, -b --factory-startup -P prep_props.py -- <mode> <name> <src or hulls.obj> <outdir> [max_dim_cm] [weld=M] [skin=M])
mode prep: import a prop (glTF/GLB), join it into one mesh named <name>, base centred on the origin, real size; weld the vertices
           that UV seams split (weld=0.001 m by default; weld=0 keeps them); for open nets and thin sheets add a skin (skin=0.02
           gives a 2 cm solid, then run run_coacd.py --no-preprocess); save <outdir>/<name>.blend, <name>.obj (for CoACD) and
           <name>.fbx (the plain mesh, for the UE auto-convex variants).
mode ucx:  open <name>.blend, add the CoACD hulls from hulls.obj as UCX_<name>_CoACD_NN, export <name>_CoACD.fbx (mesh + UCX).
Welding and the skin change only the copy CoACD reads: the render mesh in the .fbx and the collision FBX keeps its own vertices."""
import bpy, bmesh, sys, os, mathutils

a = sys.argv[sys.argv.index("--") + 1:]
mode, name, src, out = a[0], a[1], a[2], a[3]
rest = a[4:]
maxdim = float(rest.pop(0)) if rest and "=" not in rest[0] else 0.0
opt = dict(t.split("=", 1) for t in rest if "=" in t)
weld = float(opt.get("weld", 0.001))
skin = float(opt.get("skin", 0.0))
os.makedirs(out, exist_ok=True)


def fbx(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, path_mode="COPY", embed_textures=True, object_types={"MESH"},
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)


if mode == "prep":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in bpy.context.scene.objects:
        o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    # bake parents' transforms into the meshes, then one object
    for o in meshes:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name; ob.data.name = name
    for o in list(bpy.context.scene.objects):
        if o != ob:
            bpy.data.objects.remove(o, do_unlink=True)
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    lo = mathutils.Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = mathutils.Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    dims = hi - lo
    s = (maxdim / 100.0) / max(dims) if maxdim > 0 else 1.0
    off = mathutils.Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for v in ob.data.vertices:
        v.co = (v.co - off) * s
    ob.data.update()
    d2 = dims * s
    print("PREP %s verts=%d tris=%d size_cm=%.0f x %.0f x %.0f" % (name, len(ob.data.vertices), sum(len(p.vertices) - 2 for p in ob.data.polygons),
                                                                 d2.x * 100, d2.y * 100, d2.z * 100))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + ".blend"))
    fbx(os.path.join(out, name + ".fbx"), [ob])
    # the copy CoACD reads: seams welded (split seams cut a ring into many hulls), and a skin on open sheets
    if weld > 0 or skin > 0:
        n0 = len(ob.data.vertices)
        if weld > 0:
            bm = bmesh.new(); bm.from_mesh(ob.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
            bm.to_mesh(ob.data); bm.free(); ob.data.update()
        if skin > 0:
            md = ob.modifiers.new("skin", "SOLIDIFY"); md.thickness = skin; md.offset = 0.0
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier=md.name)
        print("WELD %s weld_m=%.4f verts %d -> %d skin_m=%.3f" % (name, weld, n0, len(ob.data.vertices), skin))
    bpy.ops.wm.obj_export(filepath=os.path.join(out, name + ".obj"), export_selected_objects=False, export_materials=False,
                          export_uv=False, export_normals=False, forward_axis="Y", up_axis="Z")
else:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out, name + ".blend"))
    ob = bpy.data.objects[name]
    ob.name = name + "_CoACD"; ob.data.name = name + "_CoACD"
    before = set(bpy.context.scene.objects)
    bpy.ops.wm.obj_import(filepath=src, forward_axis="Y", up_axis="Z")
    hulls = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    hulls.sort(key=lambda o: o.name)
    for i, h in enumerate(hulls):
        h.name = "UCX_%s_CoACD_%02d" % (name, i)
        h.data.materials.clear()
    fbx(os.path.join(out, name + "_CoACD.fbx"), [ob] + hulls)
    print("UCX %s hulls=%d" % (name, len(hulls)))
