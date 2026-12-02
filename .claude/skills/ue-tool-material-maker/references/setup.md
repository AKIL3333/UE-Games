# Setup: Material Maker

## Install (on a desktop machine)

1. Download the release for your OS from github.com/RodZill4/material-maker/releases (version 1.x: a Windows zip, a
   Linux tar.gz, a macOS dmg). It is portable: unzip it anywhere, for example `C:\tools\material_maker\`.
2. Keep the licence (MIT) beside it.
3. Start it once interactively. It needs a GPU with Vulkan or OpenGL and a real display: a desktop session, or a real X
   server running on a server's GPU. A virtual framebuffer (Xvfb) is not enough.

The examples ship with it: open them from the File menu, or from the `examples` folder in the install.

## Verify

```bat
cd C:\tools\material_maker
material_maker.exe --export-material --target "Unreal/Unreal Engine 5" -o C:\tmp\mm_test C:\tools\material_maker\examples\bricks.ptex
```
`C:\tmp\mm_test` gets `bricks_albedo.png`, `bricks_normal.png`, `bricks_orm.png` and `bricks_height.png`, plus an import
helper. Use absolute paths. Use the example's real file name from the install (names can differ by version).

## If the command-line export crashes

On some machines `--export-material` crashes every time, right after `Output dir:`. Retrying, other renderers and a
settings reset do not help. A fallback that has worked is to run Material Maker's own load and export inside the
normal app:

1. Start the app with a display (a desktop, or a real X server on a server's GPU).
2. Add the autoload `scripts/mm_inapp_export.gd`: it waits for the main window, loads each `.ptex` and calls the app's
   own export for the `Unreal/Unreal Engine 5` target, then quits. Godot reads an `override.cfg` beside the
   executable, so no rebuild is needed. Work on a **copy** of the app folder and put this in the copy's `override.cfg`:
   ```
   [autoload]

   mm_inapp_export="*/absolute/path/to/mm_inapp_export.gd"
   ```
   It was written against Material Maker 1.8 (`do_load_material`, `get_current_project`, `export_material`); if a
   later version renames them, take the names from its source (github.com/RodZill4/material-maker: the code the
   `--export-material` option calls).
3. Run the jobs with `scripts/mm_batch.sh jobs.json` (a JSON list of `[graph.ptex, output prefix]`, absolute paths):
   a few jobs per app launch, each launch time-limited, finished jobs skipped, logs kept beside the jobs file. The
   output is the same set of maps, made by the same exporter.
4. For many variants at once, `scripts/mm_variants.py <examples dir> <out dir>` writes 8 looks (orig, desert,
   glacier, toxic, royal, ash, chunky, fine) of 18 example graphs and the `jobs.json` for them.

## Running it on a Linux server

Xvfb fails. A real X server on the GPU works: `scripts/start_xorg.sh 7 1` starts `Xorg` with the NVIDIA driver on
display `:7` on GPU 1 (it writes the config from `scripts/xorg_gpu.conf.example` with that GPU's PCI bus id). Then:

```bash
MM_APP_DIR=/path/to/material_maker_copy DISPLAY=:7 MM_VK_LIB=/path/to/folder_with_libvulkan.so.1 \
  scripts/mm_batch.sh /abs/path/jobs.json 4        # -> MM_BATCH_DONE n/m exported
```

- Starting Xorg needs root (`sudo -n`) or an Xwrapper setting (`allowed_users=anybody`, `needs_root_rights=yes`): on
  a shared server ask its owner first. Stop it afterwards by its exact PID (`ps -eo pid,cmd | grep "[X]org :7 "`).
- If the system has no Vulkan loader (`libvulkan.so.1`), point `MM_VK_LIB` at a folder holding one: Unreal ships it
  as `Engine/Binaries/ThirdParty/Vulkan/Linux/libvulkan.so` (link it as `libvulkan.so.1`).
- Without a GPU display, export on a desktop machine and copy the maps over.

## Moving the maps to a build server

Copy them with `scp`/`rsync` into the game's `RawAssets/materialmaker/<name>/`, together with the `.ptex`. Compare
checksums on both sides. The lit tile sheet (`scripts/mm_tiles.py`) can then run on the server in Blender.

## Setup problems and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| It crashes at start on a server | No display or GPU context | Run it on a desktop machine |
| The first material of a batch is missing or blank | It lost a load race | Put a throwaway file first, or export it again |
| "file not found" for the `.ptex` | Relative path | Absolute path |
| It crashes right after `Output dir:` | The command-line export crashes on this machine | The in-app export fallback above |
| In-app batch: a graph fails to load after an earlier crash | The app left a rescue file (`<graph>.ptex.mmcr`) and its restore prompt blocks the load | `mm_batch.sh` deletes the jobs' rescue files before each launch |
| In-app batch: about one frame a second, jobs time out | Vsync on a virtual monitor | `mm_inapp_export.gd` turns vsync and low-processor mode off; also set `vsync=false` in `~/.local/share/material_maker_2/mm_config.ini` |
| In-app batch: Vulkan errors at start | No system Vulkan loader | `MM_VK_LIB` (above) |
| In-app batch: a heavy graph never finishes | It renders slower than the chunk's time limit | Raise `MM_TIMEOUT` (seconds per chunk) or run it alone |
| `mm_edit.py` says a parameter does not exist | Names differ by example and version | Run it with `--list` and copy the path |
| The export looks different from the editor preview | The preview uses its own light and scale | Judge on the lit tile sheet and in the game |
