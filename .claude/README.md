# Claude Code skills for Unreal Engine games

- `skills/`: one folder per skill (the table below).
- `CLAUDE.md`: the workflow, the order a session works in when it starts or takes over a game.

You need Claude Code, git and bash (Git Bash on Windows), Unreal Engine 5.8 with its C++ toolchain, and a GPU.

## The skills

| Skill | What it is for |
|---|---|
| `ue-game-setup` | A new machine and a new game: `check_env.sh`, a C++ project template that compiles, runs and films from the first build, compile / run / film scripts |
| `ue-game-asset-plan` | Start of every game: the profile, the look card, `Docs/asset_plan.md` with a source and modification per asset, `check_asset_plan.py` |
| `ue-asset-sources` | Where assets come from and their licences; fetch scripts (Sketchfab, BlenderKit, open pools) |
| `ue-asset-modifier` | Making fetched assets fit the game by script: colour, surfaces, weathering, size, budget, variants, people |
| `ue-characters-and-assets` | The quality bar and build pipeline for characters, creatures, props, sets and kits |
| `ue-character-locomotion` | How people and animals move on screen: foot lock, ground fit, gaits; `motion_checks.py` and `PoseLog.h` |
| `ue-character-movement` | The movement component itself (upstream MIT copy) |
| `ue-lighting-and-cinematics` | Light to a target look, the look card, shots and cuts |
| `ue-visual-quality` | The quality bar, the review loop, the gate before showing anything, the clip checks (`run_all.sh`) and the film recorder |
| `ue-game-tools` | Index of the upgrade tools below and `install_tools.sh` |
| `ue-tool-control-rig-grips` | Hands that hold things: fingers that touch, arms inside a person's joint ranges, `contact_check.py` |
| `ue-tool-rigify` | Rigging a generated or scanned humanoid in Blender, weights back on its own skeleton |
| `ue-tool-physics-control` | Hit reactions and pushes while the animation plays |
| `ue-tool-coacd` | Collision that matches concave props |
| `ue-tool-instant-meshes` | Low-poly remeshing of heavy scans, with the colour baked across |
| `ue-tool-material-maker` | Procedural PBR surfaces |
| `ue-tool-surge-xt` | Synthesised sounds, and the crackle and click checks |
| `ue-tool-unreal-insights` | What a frame really costs |
| `ue-tool-frame-exact-filming` | Frame-exact films from a game without the template's recorder, or from a screen recording |
| `ue-procedural-generation`, `ue5-pcg-building` | Level dressing and buildings by rule (PCG; upstream copies) |

## A new machine

1. Install Unreal Engine 5.8 (Epic Games launcher or a source build; it needs an Epic account) and a Vulkan GPU driver.
2. `TOOLS_DIR=~/ue-tools bash .claude/skills/ue-game-tools/scripts/install_tools.sh` (Linux; Windows:
   `ue-game-setup` `references/windows.md`): Blender with MPFB and Sapling, MakeHuman's CC0 assets, the Python venv,
   Surge XT, Instant Meshes, Audacity, Material Maker.
3. `TOOLS_DIR=~/ue-tools bash .claude/skills/ue-game-setup/scripts/check_env.sh` until it prints `ENV_OK`.
4. A new game: `bash .claude/skills/ue-game-setup/scripts/new_project.sh <Name> <parent dir>`, then the steps it prints.

## Putting them into a game

Claude Code loads a project's skills from `<project>/.claude/skills/` (or `~/.claude/skills/` for every project of one
user) and its instructions from the project's `CLAUDE.md`. A game built in its own folder gets nothing from this repo
until they are copied in:

    bash .claude/install_skills.sh <game_dir>

It:
- copies every skill into `<game_dir>/.claude/skills/` (overwriting older copies of the same files, deleting nothing);
- puts the workflow at `<game_dir>/.claude/ue-skills-workflow.md`;
- imports it from `<game_dir>/.claude/CLAUDE.md` with an `@ue-skills-workflow.md` line, creating that file if it is missing.

Re-run it after the skills change. The game's own `CLAUDE.md` and rules still win over the skills.

Check: start Claude Code in the game folder and ask which skills it has; `ue-game-asset-plan` must be among them.

The external tools the skills use (Blender, CoACD, Instant Meshes, Material Maker, Surge XT and the Python venv) are
installed by `skills/ue-game-tools/scripts/install_tools.sh` (Linux) or by hand (`ue-game-tools`
`references/common-setup.md`).

Install, don't fetch: a session that reads a SKILL.md through the web or an API gets its first page and none of its
references or scripts. If the script warns that `~/.claude/skills` holds skills of the same names, keep one copy
(it prints how).

## Starting a session

Say which skills to load and which checks must run, so the answer is checkable: a vague instruction ("use them when
needed") lets a session skip them. For example:

    Install the skills (bash <repo>/.claude/install_skills.sh .) and follow .claude/ue-skills-workflow.md.
    Load ue-visual-quality and ue-character-locomotion. Every take: run
    bash .claude/skills/ue-visual-quality/scripts/checks/run_all.sh . <clip number> and end the report with the
    skills line.

Name the skills the game needs (`ue-tool-control-rig-grips` for hands that hold, `ue-asset-modifier` for restyles);
the plan's Skill column lists them.
