# The same steps on Windows

The scripts are bash for Linux. On Windows run the same commands by hand (PowerShell shown); the project template,
the recorder and every skill are the same. `$UE` is the engine folder (for example `C:\Program Files\Epic Games\UE_5.8`).

## Tools

| Tool | Install |
|---|---|
| Unreal Engine 5.8 | Epic Games launcher, with "Editor symbols" if you debug |
| Visual Studio 2022 | the "Game development with C++" workload (the engine's compiler) |
| Blender 4.5 LTS | blender.org installer or zip; then extensions: `blender --online-mode -c extension sync`, `blender --online-mode -c extension install -s --enable mpfb`, the same for `sapling_tree_gen` |
| MakeHuman system assets | `files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip`, unzipped into MPFB's user data folder (`%APPDATA%\Blender Foundation\Blender\4.5\extensions\.user\blender_org\mpfb\data`) |
| Python 3.11 venv | `py -3.11 -m venv C:\ue-tools\venv\py311`, then `pip install coacd trimesh numpy scipy rtree pedalboard soundfile pyloudnorm matplotlib opencv-python-headless pillow pyarrow shapely` |
| ffmpeg | a static build on the PATH |
| Surge XT, Audacity, Instant Meshes, Material Maker | their Windows installers or zips (`ue-game-tools` `references/common-setup.md`) |

## Project and everyday commands

Create the project by copying `templates/project/` and replacing `__NAME__` in file names and contents with the game's
name, then copy `FilmRecorder.h/.cpp` from `ue-visual-quality/scripts/reference/` and `PoseLog.h` from
`ue-character-locomotion/scripts/` into `Source/<Name>/`.

```powershell
# build the editor target
& "$UE\Engine\Build\BatchFiles\Build.bat" <Name>Editor Win64 Development -Project="C:\games\<Name>\<Name>.uproject" -waitmutex
# editor Python (the first map)
& "$UE\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "C:\games\<Name>\<Name>.uproject" -run=pythonscript -script="C:\...\make_map.py" -unattended -nosplash -nullrhi
# run hidden and film clip 1 for 3 s
& "$UE\Engine\Binaries\Win64\UnrealEditor.exe" "C:\games\<Name>\<Name>.uproject" -game -RenderOffscreen -windowed -ForceRes -ResX=1920 -ResY=1080 -unattended -nosplash -nosound -UseFixedTimeStep -FPS=60 -clip=1 -filmframes -quitat=3
# encode for the checks
ffmpeg -framerate 60 -start_number 0 -i C:\games\<Name>\Saved\clips\clip1_frames\f_%06d.png -c:v libx264 -crf 16 -pix_fmt yuv420p C:\games\<Name>\Saved\clips\clip1.mp4
```

Check what `film_clip.sh` checks: the PNG count, the rows of `frames.csv` and `clip1_track.csv`, and the video's frame
count all equal. The clip checks (`run_all.sh`) are bash; run them in Git Bash or WSL, or run each check's Python script
on its own (`ue-visual-quality` `scripts/checks/README.md`).
