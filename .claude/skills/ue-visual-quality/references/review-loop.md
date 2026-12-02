# The review loop: stills, films, scans, probes

Contents
1. Stills first
2. Filming a take
3. Scanning the frames
4. Looking at the frames (by eye against the target look first, then the checks)
5. Finding the cause: probes and switches
6. Per-frame checks and proving them
7. When to refilm
8. The final video
9. Where the tools are
10. Which checks gate a take, and which only inform

## 1. Stills first

Decide framing, materials and light on stills, then film.

- Run the game's stills mode on a shot file (its path must be absolute). Line kinds per game: `title`, `chase p hud`,
  `near p off look fov`, `head`, `world`, `end`, `intro=`.
- Build keys into the stills mode early, so one run compares many looks:
  - `grade=` / `ev=`: grade and exposure overrides per line;
  - `light=<name>,<scale>`, per light group switches (`street=0`): find which light does what;
  - `mat=MI_X,Param,r,g,b`: material parameters through dynamic instances (`SetVectorParameterValueEditorOnly`
    asserts in `-game`);
  - `lens=`, `dof=`, `fov=`: lens and depth of field;
  - `hide=<mesh>` / `hidebody`: find a mystery object one piece at a time;
  - `end=<s>`, `endshot=<i>,<f>`, `intro=`: stage a cinematic at a moment without a full take;
  - `probe`: list what stands between the lens and the subject;
  - character keys (`lid=`, `gait=<phase>`, `arm=pitch,roll`, `headyaw=`, `fpclip=Reap,0.26`): freeze a pose to judge it.
- Check what a key really does before choosing from it (a `dist=` that added to the play distance made 44 m look like 24 m;
  a stills `street=0` never reached a lamp the thunder code set every frame).
- Stills must run the same exposure step as play, or they hide exactly the faults play shows.
- Wait for shaders before the first frame (`GShaderCompilingManager->FinishAllCompilation()`), or stills open on checker
  walls and white hands.
- Capture stills like the film (`OnScreenshotCaptured`, a worker writes the PNG); the engine's own save path lost the GPU.
- A stills mode that fast-forwards the rules must reset draw interpolation (`SimPrevP`), and an `intro=` fast-forward
  must stop short by the settle time, or the still shows another moment.
- Stills can lie: a posed still put a character where the lights were aimed while the film had him 40 cm off. Judge
  close-up lighting and anything that moves on a short filmed probe of the real shot.
- Mac Metal and server Vulkan differ (darks darker, violet shadows vanish, shafts band). Judge and film the look where it
  was tuned; compare the same stills on both before trusting a server film.

## 2. Filming a take

- Command: the game's autoplay film mode with `-RenderOffscreen -nosound`, keeping the machine awake for a long take
  (`caffeinate -dims` on a Mac). Always offscreen and muted; never lock the mouse in autoplay.
- Gate the film on the build: check for `Result: Succeeded` first. Never pipe a gate (`check | tail -1 && film` carries on
  after a failure; a remote pipeline returns grep's status).
- **"Succeeded" is not proof**: note the time before the build (`T=$(date +%s)`), then
  `python scripts/checks/build_fresh.py <project> --since $T` must pass. It catches a module older than your source
  (another agent's file broke a shared build while the shared log said Succeeded) and an
  `Intermediate/Build/**/Makefile.bin` copied from another project (UBT then builds that project's tree; move it aside
  and build again). Give each parallel builder its own log dir so builds don't overwrite each other's log.
- The recorder: `scripts/reference/FilmRecorder.h/.cpp`, copied into the game. It binds
  `UGameViewportClient::OnScreenshotCaptured()`, keeps a FIFO of file names, compresses PNGs on worker threads, caps
  frames in flight (64), writes the director, track and meta logs the clip checks read, and before `RequestExit` waits
  until every frame is on disk and logs `FILM written=N failed=M`. Letting the engine save the frames itself was
  measured 4.3x slower. A screen recording also works once it is made frame-exact (`ue-tool-frame-exact-filming`); the
  recorder then writes the logs only.
- Check the PNG count against `frames.csv` after every take.
- Disk: a 2-minute take is ~3.7 GB of PNGs. Check `df` first and hold a take under 20 GB free; on a full shared server,
  film into `/dev/shm` through a symlinked take folder rather than deleting anything without the user's OK.
- Probe a window instead of a whole take: `-filmfrom=<s> -filmto=<s>`.
- Review encodes: x264 `-preset medium`. The final encode: `slow`.
- Long takes: launch in their own session (`start_new_session=True`) so they survive this session ending. Stop only PIDs
  you started.

## 3. Scanning the frames

Run the fault scans before hunting faults, so you know where to look. The look itself is judged by eye first (§4).

- **Whole-frame glitches:** `python3 scripts/scan_frames.py <dir> [--top N]` lists frames that differ sharply from both
  neighbours while the neighbours agree.
- **Local flicker while the camera moves:**
  `python3 scripts/flicker_scan.py <dir> [first last] --mask x0,y0,x1,y1 ... --maps <out>` (mask rectangles in the
  film's own pixels).
  - It warps both neighbours onto each frame with DIS optical flow and keeps what is brighter or darker than both.
  - Read it: a block under 1.5 is clean, 1.5-3 is visible on a big screen if it persists, over 3 is a defect. `fired`
    tells persistence (15/15 is a shimmer, 1/15 a pop).
  - Mask only the real HUD rectangles (one `--mask` per panel, or `--mask-file`). A broad mask blanked the top 76 px, and a
    user found flickering bolts there.
  - Scan again with `--block 8`: thin 1 px edges average away in 32 px blocks (a lantern's sparkling edges read 1.6 at 32
    px and 7.6 at 8 px).
  - A hit at the frame edge (x or y under 32) while the lens skims a wall is near-lens parallax the flow cannot follow,
    not flicker: look at six frames of that strip before fixing anything.
  - Scan only one shot's own frames when judging a shot: windows that run across a cut read as flicker.
  - **Rain and facades under a moving lens** (worst 3-5 on every such clip in testing, all motion by eye): use
    `scripts/flicker_scan.py --thin 5`, which drops residual shapes thinner than 5 px (rain streaks,
    window-grid edges the flow cannot follow) and prints `worst_raw` beside `worst`. A high `worst_raw` with a low `worst`
    is thin lines only; look at one map before calling it rain, since thin-geometry shimmer is thin too. A near-lens
    streak over a bright edge can still fire one frame.
- **Event, focus, exposure and pass-through checks** (`scripts/checks/`; its README lists each one's arguments and the logs the game must write):
  `focus_check.py` (sharpness is texture-independent, so a flat-shaded car is not "soft"; a rack lands when the change
  holds 10 frames), `exposure_curve.py` (clipped-share runs and one-frame flashes), `check_cut_reasons.py` (every cut has
  an event), `passthrough_check.py` (near-plane clips), `shadow_check.py` (night, a sun under 12 deg or a pole in
  building shade report "not measurable", status N/A, never FAIL). `run_all.sh` runs them all; §10 says which gate.
- **Brightness steps:** check every frame's mean brightness against the last (a jump over ~40 levels). It found a hit wash
  and a white-to-black snap that the block scores ranked low.
- **Cuts:** `scripts/check_cuts.py <film.mp4>` compares each shot's first frame with its second and third (a light switched on by
  `ShotT > 0`, a set posed a frame late, motion blur carrying the last shot). `scripts/checks/check_cam_jumps.py` tells a
  smooth fast move (FAST_MOVE, not a fault) from a one-frame spike (CAMERA_JUMP: fix it).
- **Camera smoothness:** log the lens every frame (`-camlog`) and run `scripts/cam_smooth.py` (its header gives the
  log line); look for alternating
  second differences. For a filmed shot without a log, phase correlation on the background gives px per frame and its
  second difference.
- **Shake of one subject:** track its silhouette's centroid over the shot; compare the back-and-forth path with the net drift.

## 4. Looking at the frames

**Order: by eye against the target look first, then the checks.**
1. Put the contact sheet (or the shot's key stills) beside the target: the board, or the look's section in
   ue-lighting-and-cinematics `references/looks.md` (intent line, palette, what must glow, darks).
2. Write one line per shot before running any check: does it read as that look? Name what is missing (no second hue,
   no rim, a sky lighter than the street, a hidden sun).
3. Then run the look's own `look_color.py` arguments (written at the end of each look) and the other checks. A "no" by
   eye stays a fault when every check passes; a check fail with a "yes" by eye is looked at on a crop before anything
   is changed.

- `scripts/sheet.py <frames_dir> <out.jpg> <cols> <width> i j k ...`: contact sheets of every phase. Look at them beside the
  reference board.
- Full-size frames and zoomed crops of faces, hands, props, feet and every contact point. Review close stills at the
  user's zoom, not only the play camera.
- Hand and finger motion: 16-frame close-up grids of the film (`scripts/crop_grid.py <frames|mp4> <first> <box> <out>`); a zig-zag metric
  alone also fires on a fast swing's turn.
- For flicker you have found: print the worst block's colour frame by frame (a steady swing of 15-25 levels is real),
  and look at difference images to see its shape.
- **Find the user's screenshot in the film** with multi-scale `cv2.matchTemplate` over downscaled frames (scores
  0.86-0.93 are typical). Their crops may come from an older video; check before fixing.
- **Name what a blob is** by projecting logged bones and positions through the logged camera onto that frame (a white
  blob turned out to be a holder's own hands in front of her own face, not the body overlap everyone guessed).

## 5. Finding the cause: probes and switches

Guesses have failed so often that the rule is: switch things off until the fault goes, then fix that thing.

- Film the fault's frame window once per switch (the game's autoplay takes `-filmfrom/-filmto`), each into its own folder,
  and score the same box across them with `scripts/probe_ab.py <box> name=dir ...`:
  - feature switches: `-<p>no<thing>` (`-csnoglow`, `-ttnospray`, `-ppnobeam`);
  - mesh and material switches: `hide=mesh:SM_House_S1`, `flat:Iron`;
  - show flags one at a time; per-light overrides.
- **A strobe that survives every light and translucency switch is geometry** (coplanar faces, edge-on repeats).
- Pick a pixel: list every mesh whose box covers it (`-mrpick=x,y,t`), or ray-cast a render pixel in Blender to its mesh,
  material and UV (`ue-characters-and-assets/scripts/blender/render_portrait.py --probe x,y`).
- Per-frame logs behind flags (`-camlog`, `-poselog`, `-handlog`, `-techlog`): log the state beside the value (boom,
  wanted boom, speed, hard limit), then read it. A per-frame log of the drawn body showed a "sink" happening 30 times a
  match, not the twice anyone had noticed.
- cvars: test with `-ini:Engine:[SystemSettings]:r.Name=value`. zsh splits an `-ExecCmds=r.Name 0` held in a variable
  into two arguments and silently changes nothing.
- When a filmed detail looks worse than the game, A/B the film-only cvars first (texture streaming froze a banner at a low
  mip in every take).
- A/B any render setting on a still-camera stretch, with OpenCV scoring the same frames.
- Compare two takes on the same block across the same frames (decode the mp4s if the frames are gone).

## 6. Per-frame checks and proving them

Each fault the user finds should become a check, so it cannot come back unseen.

- Run in autoplay on the drawn result, every frame (or every other frame for CPU skinning). Log
  `<P>_PROBLEM <name>` with the worst value, the bone or slot, and what the character was doing.
- Print the run's worst value in the result line (`cam_jerk=`, `ovl=`, `car_view=`).
- **Prove it on the old behaviour** behind a switch (`-<p>old<thing>`), and write down both numbers ("77 cm before, 0.0
  after"; "401 frames up to 45 cm, then 0").
- A second difference needs three different frames: read history where it moves on, or "this - 2 x last + before" is the
  speed. Restart jump checks at every cut and skip three frames round it. Measure velocity change over a fixed 30 fps frame
  in real-input runs (two rule steps in one frame read as a snap).
- Tell motion from glitches: a zig-zag reverses on consecutive frames; a pop leaves stillness and comes straight back;
  a 4.5 Hz swing turns every third frame and is right; a hand sliding along a body turns sharply and is right.
- Count every trace you depend on. 1,196 of 1,196 ground traces missed silently and everything was placed at a fallback.
- The checks we already have (names to reuse): `camera_jump`, `lens_in_solid`, `lens_in_wall`, `lens_blocked`,
  `cart_jump`, `wheel_ground`, `wheel_blur`, `pose_jitter`, `hand_pop`, `body_stutter`, `rider_pop`, `foot_in_ground`,
  `boot_in_floor`, `char_ground`, `hand_in_head`, `prop_in_head`, `body_hand_inside`, `hand_through_cape`, `scarf_in_arm`,
  `hands_merge`, `hero_in_set`, `part_in_set`, `dressing_floating`, `banner_in_solid`, `tray_overlap`, `body_overlap`,
  `racer_overlap`, `racer_crab`, `ui_text_on_text`, `ui_text_over_panel_edge`, `ui_panel_cuts_panel`, `ui_image_over_text`,
  `ui_image_cuts_panel`, `ui_hud_over_result`, `ui_hud_over_cine`, `ui_tag_over_subject`, `bad_materials`.

## 7. When to refilm

- After any change to the set, the cast, lighting or dressing: refilm every cinematic shot that sees it. New pews put
  three lenses inside props; a moved chair put the intro's glide through a hood.
- After a seed change: review the new take as if it were the first.
- After a rules or contact change: everything reshuffles; re-pick the film's seed by measures (in-view share, overlaps,
  jumps), not by habit.
- After a rebuild of a kit: regenerate its headers (`ue-characters-and-assets/scripts/kitdata.py --check`), move renamed stale outputs aside, then film.
- When the user names an earlier take as final, take the code back to it and prove the result line matches.

## 8. The final video

- Starts at the main menu, shows one race or level continuously from start to finish, then the result.
- The length and size the brief asks for (`scripts/make_video.py` two-pass fills `--maxmb` and refuses a take over
  `--maxsec`: set both from the brief).
- A film script refuses a run longer than its limit rather than trimming it (a trim once cut off the ending). Make the
  run itself shorter: time each phase from the take and cut repeated non-play phases.
- No credits screen, no menu cursor, no dark overlays.

## 9. The scripts

Every tool named here ships with the skills; each script's header says how to run it, what it reads and what it prints.

| Script | Use |
|---|---|
| `scripts/scan_frames.py` | single-frame whole-frame glitches |
| `scripts/flicker_scan.py` | local flicker under camera motion (`--mask`, `--mask-file`, `--block 8`, `--thin 5`, `--maps`, `--roi`, `--json`) |
| `scripts/sheet.py` | contact sheets |
| `scripts/crop_grid.py` | consecutive close-up crops (fingers, feet, cloth edges) frame by frame |
| `scripts/check_cuts.py` | first frames of every shot |
| `scripts/cam_smooth.py` | lens jolts from a per-frame camera log |
| `scripts/pose_check.py` | zig-zags, pops and foot skate from a per-frame bone log |
| `scripts/probe_ab.py` | one strobing box scored across probe films, one per switch |
| `scripts/check_comment_code.py` | code swallowed by a `//` comment (lost shots, lost light settings, a lost brace) |
| `scripts/make_video.py` | the final encode under a size cap; refuses a take that is too long or dropped a frame |
| `scripts/checks/check_cam_jumps.py` | camera jumps from the camera track: FAST_MOVE (a smooth fast move) apart from CAMERA_JUMP (a one-frame spike) |
| `scripts/checks/build_fresh.py` | the build really rebuilt this project's module (`--since`, copied makefiles) |
| `scripts/checks/check_cut_reasons.py` | every camera cut has an event behind it |
| `scripts/checks/exposure_curve.py` | clipped-share runs and one-frame flashes across a clip (tunnels, replays) |
| `scripts/checks/passthrough_check.py` | the lens clipping through near geometry on a pass-through shot |
| `scripts/checks/focus_check.py` | chase sharpness and where a rack focus lands (`--rack first,last`) |
| `scripts/checks/shadow_check.py` | contact shadows under the subject at noon or a hard sun |
| `scripts/checks/look_color.py` | saturation, hue spread and palette share against a target look (arguments per look in ue-lighting-and-cinematics `references/looks.md`) |
| `scripts/checks/rim_ratio.py` | rim:fill on a subject box; kept for reference, needs a silhouette mask |
| `scripts/checks/run_all.sh` | all of the above on one clip, then a table |
| `ue-characters-and-assets/scripts/blender/check_overlap.py` | z-fighting by true triangle overlap, any orientation, inside one object too |
| `ue-characters-and-assets/scripts/blender/check_floating.py` | parts that reach neither the ground nor their wall |
| `ue-characters-and-assets/scripts/blender/probe_normals.py` | facing, mean normal and plane depth per material slot; inside-out pieces |
| `ue-characters-and-assets/scripts/blender/probe_box.py` | which file and slot has geometry in a box |
| `ue-characters-and-assets/scripts/blender/render_portrait.py` | lit close portraits; `--probe` names the mesh, slot and UV under a pixel |
| `ue-characters-and-assets/scripts/glbcheck.py` | UVs, colour layers, collapsed bodies and moved pivots in a GLB |
| `ue-characters-and-assets/scripts/make_ground_grid.py` | height grid of the drawn ground from the GLBs |
| `ue-characters-and-assets/scripts/check_path_clear.py` | a body's whole path against the drawn triangles |
| `ue-characters-and-assets/scripts/check_footprints.py` | every placed footprint against every other, by separating axes; a top view |
| `ue-lighting-and-cinematics/scripts/face_light.py` | light on the faces of a film, shot by shot |
| `ue-lighting-and-cinematics/scripts/flame_preview.py` | offline flame material maths |

Not shipped, because each game writes its own: the build-and-run wrapper (it builds, runs commandlets, plays autoplay
modes and takes stills), `Tools/plan.py` (every number of the game) and the game's sound mixer that rebuilds a film's
soundtrack from its sound event log.

## 10. Which checks gate a take, and which only inform

A check that fails the take the eye prefers costs more than it saves: agents chase it. In testing, the side
with more checks spent about three times the tokens and still lost by eye. Use a check as a **gate** only if it finds a fault that
stills miss and it rarely fails a good take. Everything else prints numbers for the eye to weigh; it never blocks a take
and never starts a refilm on its own. The scripts are in `scripts/checks/` (the flicker scan one folder up).

| Check | Role | Why (test evidence) |
|---|---|---|
| `build_fresh.py` | **Gate**, before any look | Caught a makefile copied from another project, which made "Succeeded" builds compile that project's tree, in 4 of 7 builds. Seconds to run. |
| `check_cut_reasons.py` | **Gate** | The rule that answers "a movie with cuts": every cut has an event. Never false-failed. |
| `exposure_curve.py` | **Gate** | Every fail was a real flash or hot step, invisible on 3 stills. |
| `check_cam_jumps.py` (FAST_MOVE) | **Gate** | Caught real one-frame jumps in three clips. The older rule false-failed smooth fast moves; use this one. |
| `passthrough_check.py` | **Gate, only for shots that pass through or under something** | Caught near-plane clips. Skip it for other shots. |
| DoF on (`r.DepthOfFieldQuality` > 0 in the running config) and a full-size crop of the rack's near subject | **Gate before filming any rack** | Racks failed in two clips in both test rounds because DoF was off; a config read costs nothing, a refilm costs a whole round. |
| `focus_check.py` | **Inform**, run with the builder's own rack window | A wide window gave a false PASS; the narrow window caught the real dead racks. Read `landed`, don't gate on the label. |
| `flicker_scan.py` | **Inform** (raw `worst` and `worst_raw`, plus one map) | It cut real flicker about 3x (worst 13.5 down to about 5), so run it, but it failed all nine takes of one round, including the eye's winners, on rain and lenses whipping past geometry. Gate only on a block over 3 that you have looked at and called shimmer. |
| `look_color.py` | **Inform** (saturation and hue spread as floors) | Its numbers moved with the eye (neon saturation .31 to .61), but its pass/fail failed every take: the accent palette shares could not be reached on the test stages. Read "each accent hue above ~1 %" and the saturation floor. Never gate. |
| `rim_ratio.py` | **Drop until it uses a silhouette mask** | The box version ranked the weaker rim higher and read dimmed head lamps against signs as +7 stops. One true hit in 9 takes. |
| `motion_checks.py` (`ue-character-locomotion`) | **Inform** (slide, float, sink, shake, yaw steps, crab per actor) | Its measures moved with every walking and animal fault reviews named (skating feet, a jittering back, paws drifting, bodies sliding sideways), and found causes stills could not. Prove each on the old behaviour behind a switch before trusting a zero. |
| `contact_check.py` (`ue-tool-control-rig-grips`), on every kind of hold the camera sees; `run_all.sh` reads it from `clip<N>_grips.txt` | **Inform** (targets: `CONTACT_RESULT` gap_max_cm and inside_max_cm at most 0.1; `HANDS_RESULT` frames_through 0) | Bone capsules read "touching" while a thumb's skin was 3 mm off, and a game's own solver read 0.3 mm while the skin was 1-2.7 cm off; stills of the hold missed both. But no game has met the targets yet (skin up to 0.9 cm inside, fingers up to 1.5 cm off), so as a gate it would fail every take with a hold. They are the grip work's own targets (`ue-tool-control-rig-grips` "Done when"); at review, look at the holds it names, from the game camera. Make it a gate once games meet it. |
| The drawn arm in a person's joint ranges (`GRIP_JOINTS` `joint_over_max_deg`) | **Inform** (target 0 on every frame of a hold) | The twisted wrists reviews named: a starter grip had every frame past range (worst ~132 degrees); the rebuilt grip still had 56 of 8,028 frames past (worst ~9 degrees) that nobody saw. Look at frames past ~20 degrees. |
| Rigify `RIG RESULT` and `RIG2SKEL RESULT` (`ue-tool-rigify`) | **Gate** before import | Fused little fingers (no skin of their own) passed every other check at a coarse voxel. |
| `framing_check.py` | **Inform** (off screen at most 5 %, at the frame's edge at most 10 % of play-camera frames) | Found a player off screen in corners and steep aims that every other check passed. A subject leaving on purpose (an exit, a reveal) is fine: look at the runs it lists. N/A until the game logs its subject's screen box. |
| `altscan.py` (`strobe` in `run_all.sh`) | **Inform**, read beside `flicker_scan.py` | Tells a strobe (z-fighting, a one-frame flash, a pose flipping every frame) from motion: flicker_scan's top windows were all motion past the lens in two games, and altscan's windows led to the real faults. Open every window it lists. |
| `zfight_audit.py` | **Inform, before import**: fix every hit you can see | Found the coplanar chrome-on-panel faces behind a strobe. A hit on faces buried inside the model is never seen: look where it is before fixing. |
| `shadow_check.py` | **Optional**, noon or a hard-sun scene only | N/A or PASS on every take but one; its one FAIL (in a tunnel) wasn't a fault anyone could see. |

**What this costs:** the token cost of a check comes from the
agent reading its output and acting on it; a false FAIL usually costs a tuning round (one clip took 5). So: run the
gates, glance at the informing numbers, and spend rounds only on what the eye or a gate found.
