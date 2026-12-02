---
name: ue-tool-frame-exact-filming
description: >-
  Gameplay films with no skipped or repeated frames from Unreal Engine 5, even on a busy or shared GPU: a capture switch
  that waits for the GPU and sleeps every frame under a fixed time step, a three-grey corner marker, any screen recorder,
  then exact.py, which keeps each game frame once, reports skips, removes the marker and lays a real-time sound take
  under the picture. Setup, a walkthrough, traps and scripts included. Use it for any film where motion is judged
  (hands, walks, pickups, camera moves, before/after comparisons) and whenever a recording shows judder, stutter or
  repeated frames that may not be in the game.
---

# Frame-exact filming

## Index: read only what the task needs

| Task | Read |
|---|---|
| Decide whether a film needs it | "Use it, skip it" |
| The game already films offscreen, frame by frame | "When the game already films offscreen", then "Done when" |
| A film still judders or skips | "Traps" |
| Add it to a game from scratch | "Quick start", references/setup.md, references/walkthrough.md |

## What it fixes

A real-time recording captures whatever the game managed to draw. When the game drops below the recording's frame rate
(a shared GPU, another job running, a heavy scene), the recorder repeats frames. The film then judders, even though the
game's motion is smooth. Judging hands, walks or camera moves from such a film is impossible.

Frame-exact filming makes the game advance exactly 1/60 s of game time per frame, however slowly it really renders, and
marks each frame. A script keeps every game frame exactly once.

**Target:** `EXACT ok ... skips=0`; `ffprobe` shows 1920×1080 at 60 fps with an audio stream; the sound is aligned along
the whole film.

## Use it, skip it

| Use | Skip |
|---|---|
| Any film where motion must be judged | The machine is idle and the real-time recording already has ~94 %+ unique frames |
| Recording on a shared or busy GPU, or a game that cannot hold the frame rate | |
| Before/after comparisons of motion fixes | |

## Quick start

1. Add the capture switch and the corner marker to the game. This is about 20 lines: `scripts/frame_cap.cpp`, with
   `"RenderCore", "RHI"` in `Build.cs`.
2. Run the game with `-cap=14 -UseFixedTimeStep -FPS=60` and record the screen at 1920×1080 at 60 fps with any recorder.
3. Record one normal real-time take of the same deterministic run for the sound.
4. `python3 scripts/exact.py capped.mp4 out.mp4 --audio realtime.mp4`.

Setup: [references/setup.md](references/setup.md). Step by step, and the sound: [references/walkthrough.md](references/walkthrough.md).

## When the game already films offscreen

- **A game made from `ue-game-setup`'s template already does**: its `FilmRecorder` writes every fixed-step frame as a PNG
  and `film_clip.sh` checks that the PNGs, `frames.csv`, the track and the video agree. Use this skill there only for its
  Traps, or to film something the recorder does not (a screen recording, another game's build).
- If the game's autoplay saves every fixed-step frame itself (a `-film=<dir>` writer: fixed step of 1/fps, every frame
  rendered offscreen to `f_%06d.png` however slow the GPU is), there is no recorder to drop frames: skip the `-cap` sleep,
  the GPU wait and the real-time sound take. The marker is then only the proof: draw it when `-film` is set and run
  `exact.py` straight on the PNG pattern (a removed frame reports `skips=1`). Also check the PNG count equals the frame
  log's rows (a gap of exactly 3 frames hides from the marker).
- A `-filmfps=30` hard-coded in a launch script wins over one passed later (`FParse::Value` takes the first match).
- **Proving it under load:** a second instance of the same project as GPU load needs its own log dir and lock; one
  uncapped load run spends ~15 s of every ~40 s starting up, so stagger two load loops and log `nvidia-smi` per second to
  show the overlap.
- **Camera-cut holds:** a writer that drops the frame drawn on a cut and films the next one twice makes the marker report
  one skip per cut. Pass those slots to `exact.py --holds a,b,...` (each cut frame minus 1): they count as holds, both
  slots are kept so the film keeps its length, and any skip not on the list is a real drop.
- **A film with no player** (an environment or cinematic): the Movie Render Queue started from game code gives every
  frame exactly once, with temporal anti-aliasing samples and no live capture. Use `UMoviePipelineQueueEngineSubsystem`
  `AllocateJob` on a level sequence, set output, anti-aliasing and game overrides, write PNGs, then `RenderJob`.
  `FCGameMode.cpp` in `ue-game-tools/scripts/reference/environment/` does this from a `-fcrender=<dir>` switch.
- **Marker in a Slate-painted UI** (no AHUD): draw it as the last box of the root widget's OnPaint, above any fade layer.

## Done when

- `EXACT ok ... skips=0`. A single skip at the very first frame, inside a title that is trimmed, is harmless. Any skip
  in play means a re-take.
- `ffprobe out.mp4`: 1920×1080, 60 fps, audio present.
- The picture and sound line up at several scene cuts along the film, not only the first.
- The sound checks (crackle, clicks) were run on the final file (`ue-tool-surge-xt`).

## Traps

- **A sleep alone is not enough on a busy GPU.** Each frame must wait for the GPU to go idle, then sleep.
- **Sleep every frame.** A conditional sleep ("only if the frame was fast") lets the frame after a hitch flash by unseen.
- A capture rate that is too high (e.g. `-cap=22`) still loses frames on a busy GPU. 14 is a safe value.
- `t.MaxFPS` is ignored under a fixed step: use the capture's sleep.
- The game must be deterministic (a seeded simulation on a fixed step, a scripted or self-playing run). Otherwise the
  sound take is a different run.
- At a fixed step, frame 6 is only 0.1 s in. Anything captured from the pose in the first frames must wait for blends to
  settle.
- Recorders that decide the game is "up" from its log need a heartbeat log line every ~30 frames on the title screen.
  Otherwise recording starts late.

## Scripts

| Script | What it does |
|---|---|
| `scripts/frame_cap.cpp` | The capture switch (GPU wait + sleep every frame) and the three-grey corner marker, for a game mode and HUD |
| `scripts/exact.py` | Keeps one sample per game frame by reading the marker (from a recording or a PNG pattern), reports skips (and listed cut `--holds`), blacks the marker out, writes 60 fps and aligns a real-time take's sound at the first scene cut |
