# Setup: Surge XT, pedalboard, the checks, Audacity

## 1. Surge XT

- **Linux (no root):** download `surge-xt-linux-x64-<version>.deb` from github.com/surge-synthesizer/releases-xt/releases
  and unpack it without installing:
  ```bash
  dpkg-deb -x surge-xt-linux-x64-1.3.4.deb $TOOLS_DIR/tools/surge
  export SURGE_VST="$TOOLS_DIR/tools/surge/usr/lib/vst3/Surge XT.vst3"
  export SURGE_PATCHES="$TOOLS_DIR/tools/surge/usr/share/surge-xt/patches_factory"
  ```
  The factory patches (several hundred `.fxp` files in category folders such as FX, Pads, Plucks and Percussion) come with
  it.
- **Windows / macOS:** run the installer. Then point `SURGE_VST` at the installed `Surge XT.vst3`, and `SURGE_PATCHES` at
  the factory patch folder (under the Surge XT data folder).
- The shared install script (`ue-game-tools/scripts/install_tools.sh`) does the Linux steps.

## 2. pedalboard and the Python packages

```bash
$TOOLS_DIR/venv/py311/bin/pip install pedalboard soundfile numpy scipy pyloudnorm
```
`pedalboard` loads VST3 plugins and renders them offline, with no audio device. `pyloudnorm` measures loudness for
`master.py`. ffmpeg must be on PATH for the checks (they read any audio or video file through it).

## 3. Verify

```bash
$TOOLS_DIR/venv/py311/bin/python -c "import os, pedalboard; p = pedalboard.load_plugin(os.environ['SURGE_VST']); print('SURGE', p.name)"
cd /tmp && $TOOLS_DIR/venv/py311/bin/python <skill>/scripts/surge_render.py && $TOOLS_DIR/venv/py311/bin/python <skill>/scripts/crackle.py out/*.wav
```
The render prints one `SURGE <name> patch=<category>/<patch>.fxp peak=... rms=...` line per job, and the crackle check
prints `bursts 0` for a clean patch.

## 4. Audacity (optional, for editing by ear)

Nothing in this skill needs Audacity: `master.py` levels sounds, and `ffmpeg -i f.wav -af ebur128 -f null -` gives a
second loudness reading. If `xdotool` is missing on a server, skip Audacity rather than installing system packages
without asking.

- Any OS: the normal installer. Linux: the **x86-64** AppImage (`audacity-linux-<ver>-x64-*.AppImage`; an ARM build will
  not run). Extract it with `--appimage-extract` if FUSE is not available.
- Scripting (`scripts/aud_master.py`) needs:
  - mod-script-pipe enabled in Preferences > Modules;
  - a display (`Xvfb :93 &` on a server);
  - `xdotool` to dismiss its first-run dialog;
  - no other Audacity instance running (single-instance lock).

## Setup problems and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| `load_plugin` fails | Wrong path, or the .vst3 bundle folder was not passed | Pass the `.vst3` folder itself |
| Renders are silent | Notes played right after the patch change | Render ~1 s of silence first (the script does) |
| Renders all sound like the default patch | The patch chunk did not reach the state | Check that the `.fxp` chunk at offset 60 starts with `sub3`, and that `<IComponent>` was replaced |
| Audacity scripting hangs | A modal dialog is open on the virtual display | Screenshot the display, dismiss the dialog with `xdotool` |
| "cannot execute binary file" for Audacity | An ARM AppImage on x86-64 | Download the x64 asset |
