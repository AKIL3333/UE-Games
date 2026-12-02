"""make_map.py: editor Python. Creates and saves an empty map (default /Game/Maps/Main, the template's startup map).
Run: bash py_run.sh <game dir> make_map.py [/Game/Maps/Name]. The game mode builds the scene in it from code."""
import sys
import unreal

path = sys.argv[1] if len(sys.argv) > 1 else "/Game/Maps/Main"
if unreal.EditorAssetLibrary.does_asset_exist(path):
    print("MAKE_MAP have %s" % path)
else:
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.new_level(path)
    les.save_current_level()
    print("MAKE_MAP %s %s" % ("ok" if unreal.EditorAssetLibrary.does_asset_exist(path) else "PROBLEM", path))
