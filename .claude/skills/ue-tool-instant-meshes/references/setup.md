# Setup: Instant Meshes

## Install

Prebuilt binaries for Linux, Windows and macOS are linked from the project page (github.com/wjakob/instant-meshes).
- Linux: `instant-meshes-linux.zip`. Unzip it into `$TOOLS_DIR/tools/instantmeshes/`. The binary is
  `$TOOLS_DIR/tools/instantmeshes/Instant Meshes`.
- Windows: `Instant Meshes.exe` from the Windows zip.
- macOS: the app bundle; the binary is inside `Contents/MacOS/`.

The shared install script (`ue-game-tools/scripts/install_tools.sh`) does the Linux install. Then:
```bash
export INSTANT_MESHES="$TOOLS_DIR/tools/instantmeshes/Instant Meshes"
```

The colour bake runs in Blender 4.x (Cycles). A GPU is optional, but it makes large bakes much faster.

## Verify

```bash
"$INSTANT_MESHES" -o /tmp/low.obj -f 2000 -d -S 2 some_mesh.obj && grep -c "^f " /tmp/low.obj
```
It prints about 8000: the default output is pure quads, made by splitting each face into four. With `-D`
(quad-dominant) the same command gives about 2000, with a few triangles and pentagons. Given command-line options,
Instant Meshes runs without opening its window. If it complains about a display on Linux, run it under `xvfb-run -a`.

## Setup problems and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| `Instant: command not found` | The name has a space | Quote the path |
| The output has far fewer faces than asked | Many disconnected small parts | Remove junk parts first, or raise `-f` |
| The output has about 4x the faces asked | The default pure-quad mode splits each face into four | Divide `-f` by 4, or add `-D` (quad-dominant) |
| Holes in the remesh of a thin part | An open, zero-thickness shell | Solidify and voxel-remesh it first |
| The model is tiny in Blender or Unreal | The scan is in millimetres | Scale to metres and re-export as glb |
| The bake comes out black | No colour on the high mesh's material, or the ray is too short | Wire the texture or vertex colour into Base Color; raise the ray |
| The bake is slow | Cycles on the CPU | Make the GPU visible to Blender (OPTIX/CUDA), or bake at 1024 first |
