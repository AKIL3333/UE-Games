"""Compile every project material in the real editor and print its compile errors (MAT_OK / MAT_ERROR). Run it after every
material rebuild: a material that fails to compile draws the engine's default grid in the game, silently, and a tint change
then "does nothing" (evidence patches drew the grid for ten takes while a copied check listed another game's materials).

    UnrealEditor <Project>.uproject -ExecutePythonScript="<abs path>/check_materials.py" -unattended -nosplash -nosound
    environment: DEVTOOLS_CLASS=<the C++ library's Python name, e.g. XXDevTools>   MATERIAL_ROOT=/Game/Materials (default)

Run it with a real renderer (the editor, not a commandlet: without one every material reports "no resource"). It lists the
materials from the folder itself, never a hand-written list. The errors come from a small C++ helper in the game's editor
function library (MaterialErrors.cpp beside this file); Python has no way to read them. Exit code: the editor quits after
printing MAT_SUMMARY ok=<n> errors=<n>. Also grep every play log for "Default Material will be used in game" and
"missing usage flag" (a material used on instanced meshes needs used_with_instanced_static_meshes): both must be zero.
"""
import os
import unreal

ROOT = os.environ.get("MATERIAL_ROOT", "/Game/Materials")
CLS = os.environ.get("DEVTOOLS_CLASS", "")
lib = getattr(unreal, CLS, None) if CLS else None
reg = unreal.AssetRegistryHelpers.get_asset_registry()
assets = reg.get_assets(unreal.ARFilter(package_paths=[ROOT], recursive_paths=True, class_paths=[unreal.TopLevelAssetPath("/Script/Engine", "Material")]))
ok = bad = 0
for a in sorted(assets, key=lambda a: str(a.asset_name)):
    m = a.get_asset()
    if lib is None:
        print("MAT_FOUND", m.get_path_name(), "(set DEVTOOLS_CLASS to read compile errors)"); continue
    e = lib.material_errors(m)
    if e: bad += 1; print("MAT_ERROR", m.get_path_name(), e[:900])
    else: ok += 1; print("MAT_OK", m.get_path_name())
print(f"MAT_SUMMARY root={ROOT} materials={len(assets)} ok={ok} errors={bad}")
unreal.SystemLibrary.quit_editor()
