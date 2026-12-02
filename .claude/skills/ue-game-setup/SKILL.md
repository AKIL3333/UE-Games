---
name: ue-game-setup
description: >-
  Setting up to build an Unreal Engine 5.8 game with these skills: what a machine needs and how to check it
  (check_env.sh), installing every external tool (Blender with MPFB and Sapling, MakeHuman assets, the Python venv,
  Surge XT, Instant Meshes, Audacity, Material Maker), creating a new C++ game project that compiles, runs and films
  from the first build, and the everyday commands: compile, run the game hidden and offscreen, run editor Python,
  film a clip for the checks. Linux scripts, Windows commands. Use it first on a new machine or a new game, and whenever
  a build, run or film will not start: "no editor build", "no .uproject", "command not found", a missing Blender or
  Python package, a black or missing film, or an engine that cannot be found.
---

# Setting up: the machine, the project, the everyday commands

## The order on a new machine

1. **Unreal Engine 5.8** must already be installed (the Epic Games launcher, or a source build). It needs an Epic
   account, so nothing here installs it. The scripts find it at `UE_ROOT`, or in `/opt/UnrealEngine`,
   `~/UnrealEngine`, `~/UE_5.8` or `/opt/UE_5.8`. A GPU with Vulkan is needed to run and film (offscreen is fine,
   no display).
2. **The tools:** `TOOLS_DIR=~/ue-tools bash ../ue-game-tools/scripts/install_tools.sh` (Linux, user space,
   re-runnable; read `$TOOLS_DIR/install.log`). On Windows install them by hand: [references/windows.md](references/windows.md).
3. **Check:** `bash scripts/check_env.sh` prints one `ENV` line per item and ends with `ENV_OK`, or
   `ENV_MISSING <items>` for what must be fixed first. Items marked `option` are needed only by the skill named.
4. **The skills into the game** (once the game folder exists): `bash .claude/install_skills.sh <game dir>` from the
   skills repo.

## A new game

```bash
S=.claude/skills/ue-game-setup/scripts        # or wherever the skills are installed
bash $S/new_project.sh <Name> <parent dir>     # <parent dir>/<Name>: C++ project, game mode, film recorder
bash $S/compile.sh <game dir>                  # the editor build; prints COMPILE ok
bash $S/py_run.sh <game dir> $S/make_map.py    # the startup map /Game/Maps/Main; prints MAKE_MAP ok
bash $S/film_clip.sh <game dir> 1 3            # a 3 s film: Saved/clips/clip1.mp4 + its logs; prints FILM_CLIP ok
bash ../ue-visual-quality/scripts/checks/run_all.sh <game dir> 1   # the clip checks on it
```

The new project holds:
- `<Name>.uproject` (Python and editor scripting plugins on), `Config/DefaultEngine.ini` (the game mode, the startup
  map, auto exposure and motion blur off);
- `Source/<Name>/`: the module, a game mode that lights a starter scene from code (a sun and a sky from engine
  classes, no engine assets) and films on request, `FilmRecorder.h/.cpp` from `ue-visual-quality` and `PoseLog.h`
  from `ue-character-locomotion`;
- `Docs/`, `Tools/`, `RawAssets/`, `Content/`, and a `.gitignore`.

The game mode's switches, kept by every game built from it:
- `-clip=<N>` writes `Saved/clips/clip<N>_director.csv` and `_track.csv`, and `_pose.csv` once moving characters are
  added to the pose log (`Pose.Add`); `-filmframes` adds every frame as a PNG;
- `-quitat=<s>` quits after `<s>` seconds of game time. Every scripted run needs its own end.
- the frames include the UI (UMG/Slate widgets: HUD, cards, captions) as the player sees it; `-filmnoui` leaves that
  layer out (a canvas HUD is always in).

Then plan the game (`ue-game-asset-plan`), replace the starter scene, and keep calling the recorder: `Event()` where
the game raises an event, `Cut()` on each shot's first frame, the subject's screen box in `Frame()`. Then `CLAUDE.md`
from step 1.

## Everyday commands

| Job | Command | Prints |
|---|---|---|
| Is everything here? | `bash scripts/check_env.sh` | `ENV` lines, `ENV_OK` / `ENV_MISSING` |
| Build | `bash scripts/compile.sh <game dir> [Target]` | errors, warnings, `COMPILE ok` / `COMPILE FAIL` |
| Did it really rebuild? | `python ../ue-visual-quality/scripts/checks/build_fresh.py <game dir> --since <epoch before the build>` | PASS / FAIL |
| Run the game hidden | `bash scripts/run_game.sh <game dir> <cap s> [game args]` | the game's `LogTemp` lines, `RUN exit=` |
| Editor Python (imports, maps, materials, rigs) | `bash scripts/py_run.sh <game dir> <script.py> [args]` | the script's `LogPython` lines, `PY_RUN exit=` |
| Film a clip for the checks | `bash scripts/film_clip.sh <game dir> <N> <seconds> [game args]` | `FILM_CLIP ok` with frame counts |
| Blender scripts | `"$BLENDER" -b --factory-startup -P <script.py> -- <args>` | the script's own lines |
| Blender with MPFB (MakeHuman bodies) | `BLENDER_USER_RESOURCES=$TOOLS_DIR/blender_user "$BLENDER" -b -P <script.py>` (no `--factory-startup`: it turns extensions off) | |

`scripts/ue_env.sh` holds the paths every script uses (`UE_ROOT`, `TOOLS_DIR`, `BLENDER`, `TOOLS_PY`, `GPU`); set
any of them to override.

`run_game.sh` runs the uncooked game through the editor binary with `-game -RenderOffscreen -nosound
-UseFixedTimeStep -FPS=60` at 1920x1080 on the GPU with the most free memory (`GPU=` picks one). Game time moves
exactly 1/FPS a frame however slowly the GPU draws, so films and logs line up frame for frame.

## Traps

- **"Result: Succeeded" is not proof.** A build can succeed without rebuilding this project (a makefile copied from
  another project's `Intermediate/`). Run `build_fresh.py` after every build that matters.
- **Never two compiles of the same game at once.** Different games may compile together.
- **The last filmed frame:** the recorder captures a frame only when it draws, so `End()` goes on the tick after the
  last `Frame()`. The template does this; `film_clip.sh` fails when the PNG, `frames.csv`, track and video counts differ.
- **The first run of a new project compiles shaders** before the game starts: a quiet editor is not a hung one. The
  run's cap must leave room for it.
- **`--factory-startup` turns Blender's extensions off.** Scripts that need MPFB run without it, with
  `BLENDER_USER_RESOURCES` set; everything else keeps it (a clean Blender every run).
- **The engine prints `UnifiedErrorTest` errors at start.** They are its own self-test, not the game's.
- **Material Maker needs a GPU-backed display**: on a server, a real X server on the GPU (`ue-tool-material-maker`).
- **Anny needs Python 3.10** and its own venv (`ue-asset-modifier` people.md); the tools venv is 3.11.
- **On a shared machine:** at most two Unreal runs per GPU; kill only processes you started, by PID (a `pkill -f`
  pattern also matches your own shell).
- **Disk:** a filmed take is a few GB of PNGs. `film_clip.sh` moves the frames to `Saved/clips/frames_old/` after a
  good encode (`KEEP_FRAMES=1` keeps them in place); clear that folder when it grows.

## Done when

- `check_env.sh` prints `ENV_OK` and every option the game's plan needs is `ok`.
- The new project compiles, `make_map.py` prints `MAKE_MAP ok`, and `film_clip.sh` prints `FILM_CLIP ok`.
- `run_all.sh` runs on that clip and prints its table.
- The skills are in the game's `.claude/` (`install_skills.sh`).

## Files

| File | What it is |
|---|---|
| `scripts/ue_env.sh` | the paths and helpers every script sources |
| `scripts/check_env.sh` | what the machine has and what is missing |
| `scripts/new_project.sh` | a new C++ game from `templates/project/` |
| `scripts/compile.sh`, `scripts/run_game.sh`, `scripts/py_run.sh`, `scripts/film_clip.sh` | build, run hidden, editor Python, film a clip |
| `scripts/make_map.py` | editor Python: an empty map saved at a path |
| `templates/project/` | the project files (`__NAME__` is replaced by the game's name) |
| `../ue-game-tools/scripts/install_tools.sh` | every external tool, in user space on Linux |
| [references/windows.md](references/windows.md) | the same steps on Windows |
