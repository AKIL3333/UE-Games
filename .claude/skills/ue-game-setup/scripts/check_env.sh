#!/bin/bash
# check_env.sh: what this machine has for building Unreal games with these skills, and what is missing.
#   bash check_env.sh            prints one ENV line per item, then ENV_OK or ENV_MISSING <required items>
set -u
. "$(dirname "$0")/ue_env.sh"
MISSING=()
ok()   { echo "ENV ok      $1"; }
miss() { echo "ENV MISSING $1${2:+ -> $2}"; [ "${3:-req}" = req ] && MISSING+=("${1%% *}"); }
opt()  { echo "ENV option  $1${2:+ -> $2}"; }

# Unreal Engine (required): installed by the user (Epic launcher or a source build); it cannot be scripted from here
if [ -n "$UE_ROOT" ] && [ -x "$UE_EDITOR" ]; then
  v=$(python3 -c "import json;d=json.load(open('$UE_ROOT/Engine/Build/Build.version'));print('%d.%d.%d'%(d['MajorVersion'],d['MinorVersion'],d['PatchVersion']))" 2>/dev/null)
  ok "engine $v at $UE_ROOT"
  [ -x "$UE_BUILD" ] && ok "engine build script" || miss "engine-build-script" "$UE_BUILD"
  [ -x "$UE_CMD" ] && ok "editor command line" || miss "editor-cmd" "$UE_CMD"
else
  miss "engine" "install Unreal Engine 5.8 and set UE_ROOT"
fi
# GPU (required to film; -RenderOffscreen needs a Vulkan GPU)
if g=$(timeout 10 nvidia-smi --query-gpu=index,name,memory.free --format=csv,noheader 2>/dev/null) && [ -n "$g" ]; then
  echo "$g" | while read -r l; do ok "gpu $l"; done
elif command -v vulkaninfo >/dev/null && vulkaninfo --summary >/dev/null 2>&1; then ok "gpu (vulkan)"
else miss "gpu" "a Vulkan GPU and its driver"; fi
# Blender (required) and its add-ons
if [ -n "$BLENDER" ] && [ -x "$BLENDER" ]; then
  ok "blender $("$BLENDER" --version 2>/dev/null | head -1 | cut -d' ' -f2-) at $BLENDER"
  E="${BLENDER_USER_RESOURCES:-$HOME/.config/blender}/extensions"
  for x in mpfb sapling_tree_gen; do
    [ -n "$(ls -d "$E"/*/"$x" 2>/dev/null)" ] && ok "blender extension $x" || opt "blender extension $x" "install_tools.sh"
  done
  D="${BLENDER_USER_RESOURCES:-$HOME/.config/blender}/extensions/.user/blender_org/mpfb/data"
  [ -d "$D/skins" ] && ok "makehuman system assets" || opt "makehuman system assets" "install_tools.sh"
else
  miss "blender" "install_tools.sh, or Blender 4.5 on the PATH"
fi
# Python for the tools and the checks
if [ -x "$TOOLS_PY" ]; then
  ok "tools python $("$TOOLS_PY" --version 2>&1 | cut -d' ' -f2) at $TOOLS_PY"
  "$TOOLS_PY" -c 'import sys; sys.exit(0 if sys.version_info.releaselevel == "final" else 1)' 2>/dev/null     || opt "a final python release for the venv (it runs a pre-release: tools work, torch voices will not)" "install_tools.sh with PYTHON="
  for m in numpy cv2 PIL; do "$TOOLS_PY" -c "import $m" 2>/dev/null && ok "python $m" || miss "python-$m" "install_tools.sh"; done
  for m in coacd trimesh scipy rtree pedalboard soundfile pyloudnorm pyarrow shapely kokoro; do
    "$TOOLS_PY" -c "import $m" 2>/dev/null && ok "python $m" || opt "python $m" "install_tools.sh"
  done
else
  miss "tools-python" "install_tools.sh (a venv at \$TOOLS_DIR/venv/py311)"
fi
# command-line programs
for c in ffmpeg ffprobe; do command -v $c >/dev/null && ok "$c" || miss "$c" "your package manager"; done
for c in xvfb-run curl unzip git; do command -v $c >/dev/null && ok "$c" || opt "$c" "your package manager"; done
# upgrade tools (optional: each skill says when it is needed)
[ -d "$TOOLS_DIR/tools/surge/usr/lib/vst3/Surge XT.vst3" ] && ok "surge xt" || opt "surge xt" "install_tools.sh"
[ -x "$TOOLS_DIR/tools/instantmeshes/Instant Meshes" ] && ok "instant meshes" || opt "instant meshes" "install_tools.sh"
[ -x "$TOOLS_DIR/tools/audacity/squashfs-root/AppRun" ] && ok "audacity" || opt "audacity" "install_tools.sh"
[ -n "$(ls "$TOOLS_DIR"/tools/materialmaker/*/material_maker* 2>/dev/null | head -1)" ] && ok "material maker (runs only with a display)" || opt "material maker" "install_tools.sh"
# disk
ok "disk free $(df -h "$HOME" | awk 'NR==2{print $4}') in $HOME (a filmed take is a few GB of frames)"

if [ ${#MISSING[@]} -eq 0 ]; then echo "ENV_OK"; else echo "ENV_MISSING ${MISSING[*]}"; exit 1; fi
