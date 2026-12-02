# Walkthrough: a frame-exact gameplay film with its own sound

1. **Make the run deterministic.** The game's simulation must be seeded and on a fixed step, and a self-playing or
   scripted run must take the same decisions every time. Check by running twice and comparing a logged result line
   (time of the win, positions at a checkpoint).
2. **Hold the title long enough in both takes.** In the capped take, hold it by frame count, past the point where the
   recorder starts (e.g. ~95 frames). In the real-time take, hold it by real seconds (e.g. 8 s). The sound take then
   always has more title than the picture, and trimming never cuts the picture's title.
3. **Record the picture:** start the recorder, then the game with `-cap=14 -UseFixedTimeStep -FPS=60`. Stop the
   recording when the game quits. It runs ~3× slower than real time.
4. **Record the sound:** one normal real-time take of the same run, with the game's audio captured. Its picture is only
   used for alignment.
   - For best alignment, make the real-time take step the simulation in fixed 1/60 s ticks of real time too (a
     `-fixsim` style switch). Then both takes are the same run, cut for cut.
5. **Build the film:** `python3 scripts/exact.py capped.mp4 out.mp4 --audio realtime.mp4 --bitrate 6900k`.
   - It finds where each film leaves the title (the first big scene change) and trims whichever starts earlier.
   - `--bitrate` sets the size. Pick it for your size limit (about 7 Mb/s keeps a 2-minute 1080p60 film under 100 MB).
6. **Check the sync along the film,** not just at the start. Compare the scene-cut times of `out.mp4` and the real-time take
   every ~12 s. If the offset drifts, the sound take was recorded under load: re-record it while the machine is quieter,
   or use any clean real-time take of the same deterministic run. If the first cut alone is off, align on the offset
   that matches the most cuts.
7. **Check the result:**
   - `ffprobe out.mp4`;
   - the `EXACT ok ... skips=0` line;
   - the sound checks (`crackle.py`, `clicks.py` from `ue-tool-surge-xt`);
   - then watch it, stepping frame by frame through the moments that matter (pickups, cuts, fast moves).
