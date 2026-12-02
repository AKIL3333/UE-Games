#!/bin/bash
# install_tools.sh: installs every external tool the skills use, in user space on Linux x86-64 (no root, nothing in the
# engine folder). The engine itself is not here: install Unreal Engine 5.8 first (Epic launcher or a source build).
#   TOOLS_DIR=~/ue-tools bash install_tools.sh          (re-runnable; skips what is already there; log: $TOOLS_DIR/install.log)
# Installs:
#   - the Python venv: CoACD, trimesh, numpy, scipy, rtree, pedalboard, soundfile, pyloudnorm, matplotlib, shapely (tools);
#     opencv-python-headless, pillow (the clip checks); pyarrow (Smithsonian fetches); kokoro with INSTALL_VOICE=1 (voices)
#   - Blender (portable, pinned) with its own user folder $TOOLS_DIR/blender_user holding the MPFB (MakeHuman) and
#     Sapling Tree Gen extensions, and MakeHuman's CC0 system assets (skins, eyes, hair, clothes) for MPFB;
#     NO_MH_ASSETS=1 skips the assets
#   - Surge XT (unpacked from its .deb), Instant Meshes, Audacity (AppImage, extracted)
#   - Material Maker (unpacked; it runs only with a GPU-backed display: ue-tool-material-maker)
# Versions are pinned to ones known to work together; override with BLENDER_VERSION / SURGE_VERSION / AUDACITY_VERSION /
# MM_VERSION. Needs: curl, unzip, tar, xz, dpkg-deb, python3.11 with venv (a final release for the voices; PYTHON=...
# picks it), ffmpeg; xvfb-run for Audacity scripting.
# Afterwards: ue-game-setup scripts/check_env.sh prints what is present and what is missing.
set -u
T=${TOOLS_DIR:-$HOME/ue-tools}
BLENDER_VERSION=${BLENDER_VERSION:-4.5.14}
SURGE_VERSION=${SURGE_VERSION:-1.3.4}
AUDACITY_VERSION=${AUDACITY_VERSION:-3.7.9}
MM_VERSION=${MM_VERSION:-1.8}
mkdir -p "$T/dl" "$T/tools" "$T/venv"
exec >> "$T/install.log" 2>&1
echo "=== START $(date -u +%FT%T)"
get() {   # get <tool> <url> [file name]  -> $T/dl/<tool>/<file>, each tool in its own folder
  local f="${3:-$(basename "${2%%\?*}")}"
  mkdir -p "$T/dl/$1"
  if [ -s "$T/dl/$1/$f" ]; then echo "HAVE $1 $f"; return 0; fi
  curl -fsSL -o "$T/dl/$1/$f" "$2" && echo "GOT $1 $f $(stat -c %s "$T/dl/$1/$f") bytes" || { echo "FAIL $1 $2"; rm -f "$T/dl/$1/$f"; return 1; }
}

# --- 1. Python venv on Python 3.11. A FINAL release is preferred: on a release candidate (Ubuntu 22.04's python3.11 is
#        3.11.0rc1) every tool installs, but current torch, and so the voice models, will not import.
#        PYTHON=/path/to/python3.11 picks the interpreter; else the first final 3.11 found below, else python3.11 as is.
py311() { "$1" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else 1)' >/dev/null 2>&1; }
py_final() { "$1" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) and sys.version_info.releaselevel == "final" else 1)' >/dev/null 2>&1; }
if [ -z "${PYTHON:-}" ]; then
  for c in python3.11 /usr/local/bin/python3.11 "$HOME"/.pyenv/versions/3.11*/bin/python3.11 "$HOME"/.local/bin/python3.11; do
    if py_final "$c"; then PYTHON=$c; break; fi
  done
  PYTHON=${PYTHON:-python3.11}
fi
VPY="$T/venv/py311/bin/python"
if [ ! -x "$VPY" ]; then
  if py311 "$PYTHON"; then
    "$PYTHON" -m venv "$T/venv/py311" || echo "FAIL venv (install python3.11-venv)"
  else
    echo "FAIL venv: no Python 3.11 ($PYTHON: $("$PYTHON" -V 2>/dev/null || echo missing)); install one and pass PYTHON=/path/to/python3.11"
  fi
fi
PYFINAL=1
if [ -x "$VPY" ] && ! py_final "$VPY"; then
  PYFINAL=0
  echo "WARN venv: $T/venv/py311 runs $("$VPY" -V 2>&1), not a final 3.11 release: the tools install and work, torch-based voices will not. For voices: install a final 3.11 (deadsnakes, pyenv or uv), move the venv aside and re-run with PYTHON=<it>"
fi
if [ -x "$VPY" ]; then
  "$T/venv/py311/bin/pip" -q install --upgrade pip && \
  "$T/venv/py311/bin/pip" -q install coacd trimesh numpy scipy rtree pedalboard soundfile pyloudnorm matplotlib \
    opencv-python-headless pillow pyarrow shapely && echo "PIP ok" || echo "FAIL pip"
  if [ "${INSTALL_VOICE:-0}" = 1 ]; then
    if [ "$PYFINAL" = 1 ]; then "$T/venv/py311/bin/pip" -q install kokoro && echo "PIP kokoro ok" || echo "FAIL pip kokoro"
    else echo "FAIL pip kokoro: the venv is not on a final Python 3.11 (see the WARN above)"; fi
  fi
fi

# --- 2. Blender (portable): tools/blender -> tools/blender-<version>/
B="blender-$BLENDER_VERSION-linux-x64"
get blender "https://download.blender.org/release/Blender${BLENDER_VERSION%.*}/$B.tar.xz"
if [ ! -x "$T/tools/$B/blender" ] && [ -s "$T/dl/blender/$B.tar.xz" ]; then
  tar -xJf "$T/dl/blender/$B.tar.xz" -C "$T/tools" && echo "UNPACK blender"
fi
[ -x "$T/tools/$B/blender" ] && ln -sfn "$B" "$T/tools/blender"

# --- 3. Blender extensions in the tools' own Blender user folder (scripts using them run with BLENDER_USER_RESOURCES set;
#        ue-game-setup's ue_env.sh sets it). MPFB makes MakeHuman bodies; Sapling grows trees.
export BLENDER_USER_RESOURCES="$T/blender_user"
if [ -x "$T/tools/blender/blender" ]; then
  "$T/tools/blender/blender" --online-mode -c extension sync > /dev/null 2>&1 || echo "FAIL blender extension sync"
  for x in mpfb sapling_tree_gen; do
    if [ -n "$(ls -d "$BLENDER_USER_RESOURCES"/extensions/*/"$x" 2>/dev/null)" ]; then echo "HAVE extension $x"
    else "$T/tools/blender/blender" --online-mode -c extension install -s --enable "$x" > /dev/null 2>&1 && echo "EXTENSION $x" || echo "FAIL extension $x"; fi
  done
  # MakeHuman's CC0 system assets into MPFB's user data folder
  D="$BLENDER_USER_RESOURCES/extensions/.user/blender_org/mpfb/data"
  if [ "${NO_MH_ASSETS:-0}" != 1 ] && [ ! -d "$D/skins" ]; then
    get makehuman "https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip" && \
      mkdir -p "$D" && unzip -q -o "$T/dl/makehuman/makehuman_system_assets_cc0.zip" -d "$D" && echo "UNPACK makehuman assets"
  fi
fi

# --- 4. Surge XT: the x86-64 .deb, unpacked (no install): tools/surge/usr/lib/vst3/Surge XT.vst3 + usr/share/surge-xt/patches_factory
get surge "https://github.com/surge-synthesizer/releases-xt/releases/download/$SURGE_VERSION/surge-xt-linux-x64-$SURGE_VERSION.deb"
get surge "https://raw.githubusercontent.com/surge-synthesizer/surge/main/LICENSE" LICENSE.txt
if [ ! -d "$T/tools/surge/usr/lib/vst3/Surge XT.vst3" ]; then
  mkdir -p "$T/tools/surge" && dpkg-deb -x "$T/dl/surge/surge-xt-linux-x64-$SURGE_VERSION.deb" "$T/tools/surge" && echo "UNPACK surge"
fi

# --- 5. Instant Meshes (BSD-3): tools/instantmeshes/"Instant Meshes"
get instantmeshes "https://instant-meshes.s3.eu-central-1.amazonaws.com/instant-meshes-linux.zip"
get instantmeshes "https://raw.githubusercontent.com/wjakob/instant-meshes/master/LICENSE.txt" LICENSE.txt
if [ ! -x "$T/tools/instantmeshes/Instant Meshes" ]; then
  mkdir -p "$T/tools/instantmeshes" && unzip -q -o "$T/dl/instantmeshes/instant-meshes-linux.zip" -d "$T/tools/instantmeshes" && echo "UNPACK instantmeshes"
fi

# --- 6. Audacity: the x86-64 AppImage (an unpinned pattern can pick the ARM build, which cannot run), extracted: squashfs-root/AppRun
A="audacity-linux-$AUDACITY_VERSION-x64-22.04.AppImage"
get audacity "https://github.com/audacity/audacity/releases/download/Audacity-$AUDACITY_VERSION/$A"
if [ ! -x "$T/tools/audacity/squashfs-root/AppRun" ] && [ -s "$T/dl/audacity/$A" ]; then
  mkdir -p "$T/tools/audacity" && chmod +x "$T/dl/audacity/$A" && (cd "$T/tools/audacity" && "$T/dl/audacity/$A" --appimage-extract > /dev/null) && echo "UNPACK audacity"
fi

# --- 7. Material Maker (MIT): tools/materialmaker/<release>/material_maker.x86_64; it needs a GPU-backed display to run
M="material_maker_${MM_VERSION//./_}_linux.tar.gz"
get materialmaker "https://github.com/RodZill4/material-maker/releases/download/$MM_VERSION/$M"
if [ -z "$(ls "$T"/tools/materialmaker/*/material_maker* 2>/dev/null | head -1)" ] && [ -s "$T/dl/materialmaker/$M" ]; then
  mkdir -p "$T/tools/materialmaker" && tar -xzf "$T/dl/materialmaker/$M" -C "$T/tools/materialmaker" && echo "UNPACK materialmaker"
fi

# --- 8. check
echo "--- check"
"$T/venv/py311/bin/python" -c "import coacd, trimesh, rtree, pedalboard, soundfile, pyloudnorm, scipy, cv2, PIL, pyarrow, shapely; print('IMPORT ok')" || echo "FAIL imports"
[ -x "$T/tools/blender/blender" ] && echo "BLENDER ok $("$T/tools/blender/blender" --version 2>/dev/null | head -1)" || echo "FAIL blender"
for x in mpfb sapling_tree_gen; do [ -n "$(ls -d "$BLENDER_USER_RESOURCES"/extensions/*/"$x" 2>/dev/null)" ] && echo "EXTENSION ok $x" || echo "FAIL extension $x"; done
[ -d "$BLENDER_USER_RESOURCES/extensions/.user/blender_org/mpfb/data/skins" ] && echo "MAKEHUMAN ASSETS ok" || echo "NO makehuman assets"
[ -d "$T/tools/surge/usr/lib/vst3/Surge XT.vst3" ] && echo "SURGE ok $(find "$T/tools/surge/usr/share/surge-xt/patches_factory" -name '*.fxp' | wc -l) factory patches" || echo "FAIL surge"
[ -x "$T/tools/instantmeshes/Instant Meshes" ] && echo "INSTANTMESHES ok" || echo "FAIL instantmeshes"
[ -x "$T/tools/audacity/squashfs-root/AppRun" ] && echo "AUDACITY ok" || echo "FAIL audacity"
[ -n "$(ls "$T"/tools/materialmaker/*/material_maker* 2>/dev/null | head -1)" ] && echo "MATERIALMAKER ok (needs a display to run)" || echo "FAIL materialmaker"
for c in ffmpeg ffprobe xvfb-run; do command -v $c > /dev/null && echo "HAVE $c" || echo "MISSING $c (install it with your package manager)"; done
echo "export TOOLS_DIR=$T BLENDER=$T/tools/blender/blender BLENDER_USER_RESOURCES=$T/blender_user SURGE_VST=\"$T/tools/surge/usr/lib/vst3/Surge XT.vst3\" SURGE_PATCHES=$T/tools/surge/usr/share/surge-xt/patches_factory INSTANT_MESHES=\"$T/tools/instantmeshes/Instant Meshes\""
echo "=== END $(date -u +%FT%T)"
