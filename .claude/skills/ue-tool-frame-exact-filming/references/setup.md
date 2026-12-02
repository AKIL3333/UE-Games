# Setup: frame-exact filming

## 1. In the game (~20 lines)

From `scripts/frame_cap.cpp`:
- `Build.cs`: `"RenderCore", "RHI"`.
- **Game mode:**
  - read `-cap=N` once (`FParse::Value(FCommandLine::Get(), TEXT("cap="), Cap)`);
  - in `Tick`, first thing, every frame when `Cap > 0`: `FlushRenderingCommands()`, then an `ENQUEUE_RENDER_COMMAND` that
    calls `RHICmdList.BlockUntilGPUIdle()`, then `FlushRenderingCommands()` again, then
    `FPlatformProcess::Sleep(1.f / Cap)`;
  - count frames (`++FrameIdx`).
- **HUD:** in `DrawHUD`, when `Cap > 0`, draw an 8 px square in the bottom-left corner, grey `{0, 0.22, 1.0}[FrameIdx % 3]`,
  last, over everything. It must never sit under a fade or a menu.
- Run with `-cap=14 -UseFixedTimeStep -FPS=60`.

## 2. A recorder

Anything that records the screen at 1920×1080, 60 fps, with near-lossless quality:
- **Linux with a desktop or a GPU X server:** `ffmpeg -f x11grab -framerate 60 -video_size 1920x1080 -i :0 -c:v h264_nvenc
  -cq 18 capped.mp4` (or `libx264 -crf 14`).
- **Windows:** OBS, or `ffmpeg -f gdigrab -framerate 60 -i desktop ...`.
- The game window must be exactly 1920×1080 and fully visible (`-windowed -ResX=1920 -ResY=1080`, or fullscreen).

Do not record a virtual framebuffer (Xvfb) of a Vulkan game: it can tear or render at the wrong size. Use a real or
GPU-backed display. Check every recording's size with `ffprobe`.

## 3. The script

`scripts/exact.py` needs Python 3 and ffmpeg/ffprobe on PATH. Nothing else: it reads the marker from raw frames piped
from ffmpeg.

## Verify

Record a 10 s capped run and run `exact.py capped.mp4 test.mp4`. Expect:
- `EXACT marker greys [a, b, c]`: three clearly different levels;
- `EXACT recording N frames, M game frames, marker skips 0`, with M ≈ 600 for 10 s of game time;
- `EXACT ok test.mp4 frames=M seconds=... skips=0`.

## Setup problems and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| Marker greys not distinct | The marker is covered, scaled or blurred | Draw it last, 8 px, unscaled; record at native size |
| Many skips | No GPU wait, or the cap is too high | Add the `BlockUntilGPUIdle` wait; use `-cap=14` |
| Skips cluster after loading hitches | A conditional sleep | Sleep every frame |
| The film is 2× or 0.5× speed | No fixed step | `-UseFixedTimeStep -FPS=60` |
| The recording is 888×500 or similar | Recording a virtual framebuffer, or the window was clamped | Use a real or GPU display at 1920×1080; check with `ffprobe` |
