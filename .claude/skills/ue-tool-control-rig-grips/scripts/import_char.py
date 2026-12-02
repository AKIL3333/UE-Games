"""Editor Python: a second bench character (RawAssets/<dir>/<Name>.glb from prep_char.py) into /Game/GripTest/<Name>:
the skeletal mesh <Name> and its clip <Name>Stand. CHAR_NAME / CHAR_DIR from the environment (default Cook / cook).
Run with the editor's Python: UnrealEditor-Cmd <Game>.uproject -run=pythonscript -script=<abs path to this file>."""
import unreal, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EAL = unreal.EditorAssetLibrary
NAME = os.environ.get("CHAR_NAME", "Cook")
SUB = os.environ.get("CHAR_DIR", NAME.lower())


def log(*a):
    unreal.log("LABUE " + " ".join(str(x) for x in a))


def pipeline():
    p = unreal.InterchangeGenericAssetsPipeline()
    p.get_editor_property("material_pipeline").set_editor_property("import_materials", True)
    me = p.get_editor_property("mesh_pipeline")
    me.set_editor_property("build_nanite", False)
    me.set_editor_property("import_static_meshes", False)
    me.set_editor_property("import_skeletal_meshes", True)
    p.get_editor_property("animation_pipeline").set_editor_property("import_animations", True)
    p.get_editor_property("common_meshes_properties").set_editor_property("force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH)
    return p


D = "/Game/GripTest/" + NAME
if EAL.does_directory_exist(D):
    EAL.delete_directory(D)
EAL.make_directory(D)
p = pipeline()
sd = unreal.InterchangeManager.create_source_data(os.path.join(ROOT, "RawAssets", SUB, NAME + ".glb"))
params = unreal.ImportAssetParameters(); params.is_automated = True
params.override_pipelines.append(unreal.SoftObjectPath(p.get_path_name()))
unreal.InterchangeManager.get_interchange_manager_scripted().import_asset(D, sd, params)
got = EAL.list_assets(D, recursive=True)
log("imported ->", [g.split(".")[0] for g in got])
skm = [g for g in got if isinstance(unreal.load_asset(g), unreal.SkeletalMesh)]
anims = [g for g in got if isinstance(unreal.load_asset(g), unreal.AnimSequence)]
if len(skm) != 1:
    log("PROBLEM skeletal meshes", skm)
else:
    EAL.rename_asset(skm[0].split(".")[0], D + "/" + NAME)
for g in anims:
    if "Stand" in g.split("/")[-1]:
        EAL.rename_asset(g.split(".")[0], D + "/" + NAME + "Stand"); break
EAL.save_directory(D)
log("done", [g.split(".")[0] for g in EAL.list_assets(D, recursive=True)])
