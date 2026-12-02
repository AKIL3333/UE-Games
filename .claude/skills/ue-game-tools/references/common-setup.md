# Shared setup for the upgrade tools

Contents
1. What runs where
2. The tools folder and the install script
3. The Python venv
4. Engine plugins and modules
5. Project layout, copying scripts, caching
6. Running tool jobs on a remote Linux build server
7. Licences

## 1. What runs where

| Tool | Runs on | Install |
|---|---|---|
| Control Rig, Full Body IK (PBIK), Physics Control | inside the game (Win, Mac, Linux) | engine plugins, nothing to download |
| Unreal Insights, Animation Insights, Chaos Visual Debugger | the engine's own programs and editor windows | ships with the engine; on a source build, build the `UnrealInsights` target |
| CoACD | any OS with Python 3.9-3.12 | `pip install coacd trimesh scipy rtree` |
| Blender 4.5 | Win, Mac, Linux | `install_tools.sh` (portable, pinned), or blender.org |
| Rigify | Blender 4.x (bundled add-on) | enable it in Blender |
| MPFB (MakeHuman bodies) and Sapling Tree Gen | Blender extensions | `install_tools.sh`, into `$TOOLS_DIR/blender_user`, with MakeHuman's CC0 system assets |
| Instant Meshes | Win, Mac, Linux binary | release zip |
| Material Maker | Win, Mac, Linux, but **needs a GPU-backed display** (it crashes under Xvfb; a real X server on the GPU works) | `install_tools.sh` unpacks it; or the release zip |
| Surge XT | Win, Mac, Linux; rendered offline from Python through `pedalboard` | installer, or the Linux .deb unpacked |
| Audacity | Win, Mac, Linux | installer or AppImage |
| Frame-exact filming | your game + ffmpeg + any screen recorder | ~20 lines of C++ and one script |

## 2. The tools folder and the install script

Keep every external tool in one folder outside any game, for example `~/ue-tools` (`$TOOLS_DIR` in the scripts). Every
game uses it, so never delete or move it while games depend on it.

```
$TOOLS_DIR/
  dl/<tool>/        downloads exactly as downloaded, plus each licence text
  tools/<tool>/     unpacked programs
  venv/py311/       the Python venv
  install.log
```

On Linux, `scripts/install_tools.sh` does all of it in user space (no root, nothing in the engine folder):

```bash
TOOLS_DIR=~/ue-tools bash install_tools.sh      # re-runnable; read install.log afterwards
```

It pins versions that are known to work together, picks the **x86-64** release assets (a loose pattern once picked an
ARM build of Audacity, which cannot run), and keeps every download in its own empty folder.

On Windows or macOS, install the tools with their normal installers. Then set the same environment variables (§3 and
each tool skill) to their install paths.

## 3. The Python venv

```bash
python3.11 -m venv $TOOLS_DIR/venv/py311
$TOOLS_DIR/venv/py311/bin/pip install coacd trimesh numpy scipy rtree pedalboard soundfile pyloudnorm matplotlib \
  opencv-python-headless pillow pyarrow shapely   # the clip checks, the Smithsonian fetch, the z-fight audit; kokoro for voices
```

- Keep it separate from the system Python, from Blender's Python and from the engine's Python.
- Blender scripts run inside Blender's own Python (`blender -b -P script.py`). Unreal scripts run inside the editor's
  Python. Neither can import packages from the venv, so do not try.
- Scripts read the tool locations from environment variables: `TOOLS_DIR`, `SURGE_VST`, `SURGE_PATCHES`,
  `INSTANT_MESHES`, `UE`.

## 4. Engine plugins and modules

Enable only what the game uses, in the `.uproject` `Plugins` list:

| Plugin | For | Notes |
|---|---|---|
| `ControlRig` | grip rigs | under `Engine/Plugins/Animation` |
| `FullBodyIK` | the PBIK node and solver | under `Engine/Plugins/Experimental` |
| `PhysicsControl` | hit reactions | under `Engine/Plugins/Animation` |
| `PythonScriptPlugin`, `EditorScriptingUtilities` | building rigs and assets by script | editor only |
| `ChaosVD` | the Chaos Visual Debugger | usually on by default |

In `Source/<Game>/<Game>.Build.cs`, `PublicDependencyModuleNames`:
- `"ControlRig", "RigVM"` for a Control Rig grip;
- `"PBIK"` alone to call the solver from a code-only anim instance;
- `"PhysicsControl", "PhysicsCore"` for hit reactions;
- `"RenderCore", "RHI"` for the frame-exact capture's GPU wait.

Build once right after adding a plugin. The first build after a plugin change rebuilds more than usual.

## 5. Project layout, copying scripts, caching

- **Copy a script into the game's `Tools/` and adapt it there.** Do not run a game's pipeline from a shared folder. The
  shared copy changes over time, and the game's asset library should hold the exact script that made its files.
- Keep each tool's raw inputs and outputs under the game's `RawAssets/<tool>/` with a small JSON of the settings used
  (threshold, patch, face count, seed). Then any result can be remade.
- **Cache slow outputs by content.** Store them under the input's sha256 (`cache/<tool>/<sha256>/`): hulls of a mesh, a
  remesh, a rendered sound. Another game asking for the same input copies them instead of running the tool again.

## 6. Running tool jobs on a remote Linux build server

- Long jobs (bakes, renders, trace exports, capture runs) run detached, with a log that ends in a known line:
  `setsid nohup bash job.sh > job.log 2>&1 < /dev/null &`. Wait for that line; do not keep a terminal open on the job.
- Never `pkill -f` or `pgrep -f` a pattern that your own command line also contains. It matches itself. Use the `[x]yz`
  bracket trick, or stop the job by PID after checking that PID's command line.
- On a shared server, stop only your own processes, and keep Blender jobs at `nice -n 10`. Put `timeout 10` in front of
  `nvidia-smi`, which hangs when the driver hangs. Several Unreal processes on one GPU can hang the driver on some
  drivers: two per GPU is a safe limit.
- **Look for installed tools before installing.** On shared servers the tools often already live elsewhere (a shared
  tools folder, a shared Python venv); point `$TOOLS_DIR` and the scripts' variables at them.
- Unreal's build tool and the headless editor on Linux need the engine's bundled .NET:
  `export DOTNET_ROOT=<engine>/Engine/Binaries/ThirdParty/DotNet/<version>/linux-x64`.
- "Cannot create a Vulkan device" at start can be transient on a shared GPU: retry once before debugging.
- Write scripts that contain quotes or apostrophes as files and copy them over. Do not inline them in a quoted remote
  command.
- Headless Linux has no display. Tools that need one (Unreal Insights' CLI, Audacity scripting) run under `xvfb-run -a`.
  Material Maker does not run under Xvfb: use a desktop machine, or a real X server running on the server's GPU
  (`ue-tool-material-maker`, setup).

## 7. Licences

| Tool | Licence | Ship the program in a game? | The output |
|---|---|---|---|
| CoACD | MIT | not needed | yours |
| Control Rig, FBIK/PBIK, Physics Control, Insights, Chaos VD | part of Unreal Engine | no | yours (game code and data) |
| Rigify | GPL (Blender add-on) | never | yours: the rig and weights |
| Instant Meshes | BSD-3 | not needed | yours |
| Material Maker | MIT | not needed | yours |
| Surge XT | GPL-3.0 | never | yours: rendered audio |
| pedalboard | GPL-3.0 | never | yours |
| Audacity | GPL | never | yours |

Never put a GPL program inside a game or its asset library; ship what it made. Record in the game's asset ledger which
tool made which file, and with what settings.
