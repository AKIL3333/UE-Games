#!/bin/bash
# install_skills.sh <game_dir>: put the Unreal game skills and their workflow into a game's own project, so a Claude Code
# session started in that folder has them. Re-runnable; overwrites older copies of the same files, deletes nothing.
set -eu
[ $# -eq 1 ] || { echo "usage: install_skills.sh <game_dir>" >&2; exit 2; }
SRC=$(cd "$(dirname "$0")" && pwd)
G=$(cd "$1" 2>/dev/null && pwd) || { echo "no folder $1" >&2; exit 2; }
[ "$G" != "$(dirname "$SRC")" ] || { echo "that is this repo itself; pass the game's folder" >&2; exit 2; }

mkdir -p "$G/.claude/skills"
cp -R "$SRC/skills/." "$G/.claude/skills/"
cp "$SRC/CLAUDE.md" "$G/.claude/ue-skills-workflow.md"

C="$G/.claude/CLAUDE.md"
if [ ! -f "$C" ]; then
  printf '# Project instructions\n\n@ue-skills-workflow.md\n' > "$C"
  echo "created $C (imports the workflow)"
elif ! grep -q '^@ue-skills-workflow.md' "$C"; then
  printf '\n@ue-skills-workflow.md\n' >> "$C"
  echo "added the workflow import to $C"
fi
n=$(ls -d "$G/.claude/skills"/*/ | wc -l)
echo "INSTALL_OK skills=$n into $G/.claude/skills"

# The same skill name in the user's own folder (~/.claude/skills) gives a session two versions of it, and which one it
# follows then depends on where it was started. Say so; move nothing.
H="${HOME:-}/.claude/skills"
dup=""
if [ -n "${HOME:-}" ] && [ -d "$H" ]; then
  for d in "$SRC/skills"/*/; do
    s=$(basename "$d")
    if [ -e "$H/$s" ]; then dup="$dup $s"; fi
  done
fi
if [ -n "$dup" ]; then
  echo "WARN the user folder $H also has:$dup"
  echo "  A session sees two versions of each. Keep one: copy any newer lessons from those into the skills repo, then"
  echo "  move them aside (nothing is deleted):"
  echo "  mkdir -p ~/.claude/skills_aside && for s in$dup; do mv ~/.claude/skills/\$s ~/.claude/skills_aside/; done"
fi
