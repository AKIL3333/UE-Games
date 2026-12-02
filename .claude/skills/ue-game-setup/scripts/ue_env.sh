# ue_env.sh: sourced by the other scripts. Finds the engine, Blender and the tools' Python; nothing machine-specific.
# Override any of them: UE_ROOT, TOOLS_DIR, BLENDER, TOOLS_PY, GPU.
if [ -z "${UE_ROOT:-}" ]; then
  for d in /opt/UnrealEngine "$HOME/UnrealEngine" "$HOME/UE_5.8" /opt/UE_5.8 /opt/unreal-engine "$HOME/Epic/UE_5.8"; do
    [ -x "$d/Engine/Binaries/Linux/UnrealEditor" ] && { UE_ROOT=$d; break; }
  done
fi
UE_ROOT=${UE_ROOT:-}
UE_EDITOR="$UE_ROOT/Engine/Binaries/Linux/UnrealEditor"
UE_CMD="$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd"
UE_BUILD="$UE_ROOT/Engine/Build/BatchFiles/Linux/Build.sh"
TOOLS_DIR=${TOOLS_DIR:-$HOME/ue-tools}
if [ -z "${BLENDER:-}" ]; then
  if [ -x "$TOOLS_DIR/tools/blender/blender" ]; then BLENDER="$TOOLS_DIR/tools/blender/blender"; else BLENDER=$(command -v blender || true); fi
fi
# MPFB and Sapling live in the tools folder's own Blender user folder (install_tools.sh), not in ~/.config/blender
if [ -z "${BLENDER_USER_RESOURCES:-}" ] && [ -d "$TOOLS_DIR/blender_user" ]; then export BLENDER_USER_RESOURCES="$TOOLS_DIR/blender_user"; fi
TOOLS_PY=${TOOLS_PY:-$TOOLS_DIR/venv/py311/bin/python}
# keeps an editor-side MCP server (where one is installed) from taking a port; harmless where none is
UE_QUIET_INI="-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False"

need_engine() {
  [ -n "$UE_ROOT" ] && [ -x "$UE_EDITOR" ] || { echo "SETUP_PROBLEM no Unreal Engine found: set UE_ROOT to the folder that holds Engine/" >&2; exit 2; }
}
game_uproject() {   # game_uproject <game dir> -> its .uproject
  local u; u=$(ls "$1"/*.uproject 2>/dev/null | head -1)
  [ -n "$u" ] || { echo "SETUP_PROBLEM no .uproject in $1" >&2; exit 2; }
  echo "$u"
}
pick_gpu() {        # the GPU with the most free memory, or $GPU
  if [ -n "${GPU:-}" ]; then echo "$GPU"; return; fi
  local g; g=$(timeout 10 nvidia-smi --query-gpu=index,memory.free --format=csv,noheader,nounits 2>/dev/null | sort -t, -k2 -nr | head -1 | cut -d, -f1)
  echo "${g:-0}"
}
