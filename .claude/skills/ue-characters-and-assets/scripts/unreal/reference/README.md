# Reference: one shipped game's asset build

These files are the whole asset build of one finished game (prefix `BC`), unchanged, as a worked example of the pipeline
`references/kits-and-export.md` describes. They run inside that game's project layout; read them, then write your game's
own from them.

| File | What it is |
|---|---|
| `build_assets.py` | The editor script, in stages chosen by `BC_STAGE=level,textures,materials,kits,chars,audio,ui`: imports textures with the right compression per suffix, builds every material from basic expression nodes (no engine materials, functions or textures), one `MI_<slot>` per kit slot from each kit's `materials.json` with an `OVERRIDES` table tuned in game light, imports static kits (gated by `glbcheck.py`) and the skinned cast, UI textures and audio, then the map. Import stamps skip unchanged sources. |
| `bcmat.py` | The material-graph helper it imports: creating or clearing a material, setting every property explicitly on every build (a rebuilt material keeps old properties), and node helpers. |
| `BCDevTools.h`, `BCDevTools.cpp` | The game's editor function library the scripts call for what Python cannot do: reset a texture's import record, read a material's compile errors, add a parameter-collection entry, set complex collision, translucency flags, clear the engine material a placed volume's brush leaves behind. |

To adapt: rename the prefix (`BC`, `MPC_BC`, `BCDevTools`) and the API macro (`MYGAME_API`) to your game's; set the module name in `/Script/MyGame.BCGameMode`, the map path (`MAP`) and the kit folders
(`KITS`); replace the masters in `materials()` with your game's; keep the stage structure, the stamps, the `glbcheck` gate,
the explicit material properties set in `bcmat.setup()` (`used_with_skeletal_mesh`, `used_with_instanced_static_meshes`:
without the last, every instanced piece draws the engine's grid) and the per-slot instances. Skinned-mesh materials are
applied in C++ by slot name, since assigning them from Python does not stick.

This game posed its cast in C++, so `import_skel()` imports no clips. If yours imports clips, count the AnimSequences after
every character import and fail on zero, and move the character folder's `.uasset` files aside in a shell step before Unreal
starts rather than clearing it with `delete_asset` as `import_skel()` does: in UE 5.8 `delete_asset` reported success but left
the old skeleton on disk, and importing onto it gave a mesh with no clips and no error.
