# Clip checks

Checks for a filmed game clip: cut reasons, exposure, camera jumps, near-plane pass-through, focus, shadows and colour,
plus `run_all.sh` to run them all and print one table. Each was tested on real event-shot clips and has a self-test.

## Before the first film: make the game write the clip logs

The checks read what the game logs, so add the logs from the first build. Without them, only the frame scans one
folder up can run. Per clip, the game writes four files next to each other (the format is under "Input format" below):
- the video;
- a director log of events and cuts;
- a per-frame track of the camera and the subject's screen box;
- a small meta file (sun direction, a calibration pole).

When a log is missing, `run_all.sh` never passes a check on no evidence: a gate that reads it FAILs naming the file
(`cut_reasons`, `cam_jumps`), the other checks print N/A, and the run ends with a `CHECKS_NOT_RUN` line.
A game that has its own recorder adds the files in the format below (the columns are read by name).

The director log is also what makes "every cut has a game reason" checkable. `../reference/FilmRecorder.h/.cpp`
writes all four, and every frame as a PNG: copy it into the game.

## The checks

Each check takes a clip **prefix** (`<project>/Saved/clips/clip<N>`, or the `.mp4` path) and prints one line,
`<CHECK> PASS|FAIL|N/A <summary>`. It exits 0 on PASS or N/A and 1 on FAIL; N/A means nothing was measurable. It also
writes `<prefix>_<check>.json`, and has `--help` and `--selftest` (a planted fault caught and a clean case passing).

Requirements:
- Python 3 with NumPy, OpenCV and Pillow (the tools venv from `install_tools.sh` has them).
- `build_fresh.py` needs only the standard library.
- `check_cut_reasons.py` and `check_cam_jumps.py` need only NumPy.
- Shared readers and the camera projection are in `check_common.py`.

**Role** comes from ue-visual-quality `references/review-loop.md` §10:
- **gate:** blocks a take;
- **inform:** prints numbers for the eye to weigh, and never blocks or starts a refilm;
- **drop-until-fixed:** kept but not used;
- **optional:** runs only where it fits.

Judge by eye against the target look first, then read these. A check that fails the take the eye prefers is a broken
check, not a target.

| Script | Role | Rule | What it found in testing |
|---|---|---|---|
| `build_fresh.py <project> [--since EPOCH]` | gate | the module is newer than every source file and than the build start; no `Makefile.bin` / `*.target` naming a sibling project | "Result: Succeeded" builds that compiled another project's tree from a copied `Intermediate/` |
| `check_cut_reasons.py` | gate | every non-chase cut has an event at [cut-6, cut]; chase >= 80 % of frames. Title, intro and result screens logged as their own shots count against the chase share: keep them short, or show them over the live play camera (logged as chase) | the answer to "a movie with cuts"; never false-failed |
| `exposure_curve.py [--range A,B]` | gate | median / p90 luma per frame; a clipped share over 5 % for more than 0.5 s fails; no 1-2 frame flashes; PNG plot | every fail a real flash or hot step, e.g. one frame of the wrong lens at a replay's end; a 0.27 s tunnel-exit white-out passes |
| `check_cam_jumps.py <take dir> [--v1]` | gate | an over-limit camera step is a CAMERA_JUMP only as a spike (> 2.5x the median of the 3 steps either side); smooth over-limit steps print as FAST_MOVE and pass | the older rule counted 11-37 "jumps" per clip that were one smooth move each; this one 0 on those, and still caught real one-frame jumps |
| `passthrough_check.py [--range A,B]` | gate, only for shots that pass through or under something | in non-chase shots: one-frame pops, and new flat areas over 25 % of the frame (near-plane clipping) | near-plane clips on a pass-through shot |
| `focus_check.py [--rack A,B] [--mask ...]` | inform, with the builder's own rack window | chase: subject / background sharpness (texture-independent edge metric) median >= 0.8, <= 10 % of frames under 0.6; a rack lands (the change held 10 frames) within A-3..B+3 | an older metric read flat-shaded subjects in focus as soft (.40-.74), this one .85-.93; a wide window gave a false PASS, the builder's narrow one caught dead racks |
| `../flicker_scan.py --thin K` | inform (`worst`, `worst_raw`, one map) | `--thin 5` drops residual shapes thinner than 5 px (rain streaks, window-grid edges) and prints `worst_raw` beside `worst` | rain clip: windows over 3 went 4 -> 1 and over 1.5 14 -> 7; it still fails fast content past the lens, the eye's winners included |
| `look_color.py --frames a-b [--sat-min] [--hue-spread-min] [--palette] [--palette-tol]` | inform: read saturation and hue spread as floors, never gate | mean HSV saturation over pixels with luma > 16; hue spread = circular std of saturated hues (S >= .25), deg; palette share within delta E76 `--palette-tol` (default 20) of each hex, met at >= 0.5x the target | saturation moved with the eye (neon .31 to .61); the palette shares failed every take. Arguments per look: ue-lighting-and-cinematics `references/looks.md` |
| `rim_ratio.py --frames a-b [--box track\|x,y,w,h] [--rim-fill-min R]` | drop-until-fixed: kept for reference, needs a silhouette mask | linear light on the subject box: rim = mean of the top 5 % of the Canny edge band, fill = median of the box shrunk 20 % a side | the box ranked the weaker rim higher and read dimmed head lamps against signs as +7 stops |
| `shadow_check.py [--step 10] [--range A,B]` | optional (noon or a hard sun) | a calibration pole's shadow azimuth and elevation within 3 deg of the sun; a contact shadow under the subject in >= 85 % of chase frames; night, a sun under 12 deg or a pole in building shade report "not measurable" (N/A) | an older version failed clips that were night, low sun or a pole in shade; this one N/A or PASS |
| `blender/check_geo.py` | before import | one Blender pass over a kit: coplanar overlap, floating parts, normals per slot (the same checks as `ue-characters-and-assets/scripts/blender/check_overlap.py`, `check_floating.py` and `probe_normals.py`, in one run) | 87 coplanar pairs before welding, 3 real after; 3 bad pieces dropped |
| `framing_check.py [--margin 0.03] [--off-max 0.05] [--edge-max 0.10]` | inform | over chase frames, from the logged subject box: off screen at most 5 %, against the frame's outer 3 % at most 10 %; lists the worst runs; N/A until the game logs its subject | a player off screen in corners and steep aims that every other check passed |
| `zfight_audit.py <kit dir or .glb>` | before import | coplanar overlapping faces inside one mesh between different material slots (`blender/check_geo.py` covers pairs between separate parts); exit 1 on any; needs shapely | the strobe at one moment of a film: a chrome frame coplanar with its panel, flipping every frame under TSR jitter |
| `check_common.py` | library | the readers; `--frames-csv <prefix> <out_dir>` writes the `frames.csv` that `check_cam_jumps.py` reads | - |
| `run_all.sh <project_dir> <N>` | - | the checks above on `clip<N>`, then a `check / status / summary` table; exit 1 on a gate FAIL or any ERROR | - |

`look_color.py` and `rim_ratio.py` also take a frames dir (`f_000123.jpg`, index = trailing number; `rim_ratio.py` then
needs `--box x,y,w,h`).

One folder up, for any film (no clip logs needed):
- `scan_frames.py`: single-frame glitches.
- `flicker_scan.py`: local flicker, with `--thin`.
- `altscan.py`: blocks that flip up-down-up frame to frame (z-fighting, reflection pops, one-frame flashes, a pose
  flipping), as against motion. `run_all.sh` prints it as the `strobe` row: a flicker_scan window over 3 with no
  strobe window at that time is motion past the lens, not flicker.
- `sheet.py`: contact sheets, `--every` for one frame per N seconds.
- `check_cuts.py`: a shot's first frame that differs from its second (a light or pose set a frame late).
- `cam_smooth.py`: lens jolts from a `-camlog`.

### Input format (one clip, written by the game)

- **`clip<N>.mp4`:** 1920x1080, 60 fps. Video frame i = director / track frame i, 0-based.
- **`clip<N>_director.csv`:** `kind,frame,name` rows, either `event,<f>,<event>` or `cut,<f>,<shot_id>`.
  - `cut,<f>,chase` returns to the chase (live play) lens.
  - Frames before the first cut count as chase.
  - A header row is optional.
  - Log each event on the frame the game raises it, and each cut on its first frame.
- **`clip<N>_track.csv`:** one row per frame, read by header name; extra columns are ignored.
  - `frame`.
  - The subject's screen box: `car_x0,car_y0,car_x1,car_y1`, or `subject_x0..y1`. Screen px; empty or zero-size means
    the subject is not on screen.
  - Camera: `cam_x,cam_y,cam_z` (world cm), `cam_pitch,cam_yaw,cam_roll` (deg, UE), `cam_fov` (horizontal deg),
    `focus_dist` (cm), `exposure`.
  - Aliases are in `check_common.COLS`.
- **`clip<N>_pose.csv`** (when characters or animals walk or act on camera): one row per actor per frame, the format in
  `ue-character-locomotion` `scripts/motion_checks.py` (`frame,t,actor,yaw,root_x,root_y,root_z`, then `<point>_x/_y/_z`
  for feet or paws, pelvis and head, with `<foot>_gz`, `<foot>_sole` and `<foot>_planted`; `scripts/PoseLog.h` writes
  it). `run_all.sh` adds a `motion` row (INFO).
- **`clip<N>_grips.txt`** (when a hand holds something on camera): the output of `ue-tool-control-rig-grips`
  `scripts/contact_check.py` for each kind of hold in the clip, one after another (dump the pose with the held object
  where it is drawn, rebuild it with `poses_to_glb.py`, check it). `run_all.sh` adds a `grips` row (INFO): PASS when
  every `CONTACT_RESULT` gap_max_cm and inside_max_cm is at most 0.1 (`GRIP_GAP`, `GRIP_INSIDE`) and every
  `HANDS_RESULT` frames_through is 0, the grips skill's targets; INFO with the numbers otherwise.
- **`clip<N>_meta.json`:** other keys are ignored.
  - `"sun": {"az": deg, "el": deg}` or `"sun": [[frame, az, el], ...]`: az is the direction toward the sun, from world
    +X toward +Y; el is the angle above the horizon.
  - `"pole": {"base": [x,y,z], "top": [x,y,z]}`: world cm, vertical, on flat ground at base z.

### run_all.sh

`run_all.sh <project_dir> <N>` runs, then prints the table:
- the five clip checks;
- `check_cam_jumps.py`, on a `frames.csv` that `check_common.py --frames-csv` builds from the track and director logs;
- `framing_check.py` on the logged subject box (N/A until the game logs one);
- `../flicker_scan.py --thin 5`, on frames extracted with ffmpeg; a worst block over 3 is INFO;
- `../altscan.py` as the `strobe` row: blocks flipping frame to frame, read beside the flicker scan;
- the `motion` row from `clip<N>_pose.csv` and the `grips` row from `clip<N>_grips.txt`, when the game writes them.

Gates (FAIL exits 1): cut reasons, exposure, pass-through, camera jumps. Inform only (INFO, never fails the run):
flicker, strobe, framing, focus, shadow, look_color, rim_ratio, motion, grips, as in review-loop.md §10. A gate whose
log is missing FAILs naming the file; the other checks print N/A, and the run ends with `CHECKS_NOT_RUN`.

Options:
- Extra arguments per check by env: `CUT_ARGS FOCUS_ARGS SHADOW_ARGS EXPO_ARGS PASS_ARGS JUMP_ARGS FRAMING_ARGS FLICKER_ARGS ALT_ARGS MOTION_ARGS`.
- `LOOK_ARGS` and `RIM_ARGS` run `look_color.py` and `rim_ratio.py`, only when set.
- `PY` picks the Python (default: the tools venv `$TOOLS_DIR/venv/py311`, else `python3`; it stops with exit 2 when that
  Python lacks NumPy, OpenCV or Pillow, or ffmpeg/ffprobe is missing).

Logs go to `<prefix>_checklogs/`. The flicker scan dominates the time (optical flow on every frame). For example:

    FOCUS_ARGS="--rack 610,640" LOOK_ARGS="--frames 395-634 --sat-min 0.4" bash run_all.sh <project_dir> 1

All self-tests: `for s in build_fresh check_common check_cut_reasons check_cam_jumps exposure_curve passthrough_check
focus_check shadow_check look_color rim_ratio framing_check zfight_audit ../flicker_scan ../altscan; do python -I $s.py
--selftest; done`
