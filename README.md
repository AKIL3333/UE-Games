# Unreal Engine game skills for Claude Code

Skills, tools and a workflow that let Claude Code build Unreal Engine 5.8 games from a brief: plan the assets and the
look, set up a C++ project that compiles, runs and films from its first build, build the world, characters, motion,
light and sound with tested tools, and check every filmed take before anyone sees it.

Everything is in [`.claude/`](.claude):

- [`.claude/README.md`](.claude/README.md): setting up a machine, putting the skills into a game, starting a session,
  and a table of all the skills.
- [`.claude/CLAUDE.md`](.claude/CLAUDE.md): the workflow, the order a session works in.
- [`.claude/skills/`](.claude/skills): one folder per skill, with its references and scripts.

## Quick start

```bash
# 1. the external tools (Linux; Windows: .claude/skills/ue-game-setup/references/windows.md)
TOOLS_DIR=~/ue-tools bash .claude/skills/ue-game-tools/scripts/install_tools.sh
# 2. check the machine until it prints ENV_OK
TOOLS_DIR=~/ue-tools bash .claude/skills/ue-game-setup/scripts/check_env.sh
# 3. a new game, then the steps it prints
bash .claude/skills/ue-game-setup/scripts/new_project.sh MyGame ~/games
# 4. the skills and the workflow into the game
bash .claude/install_skills.sh ~/games/MyGame
```

Then start Claude Code in the game's folder and describe the game.

Unreal Engine 5.8 itself is installed separately (it needs an Epic Games account). Three skills are unmodified copies of MIT-licensed upstream skills; each says where it comes from in its `SOURCE.md` and `LICENSE`.
