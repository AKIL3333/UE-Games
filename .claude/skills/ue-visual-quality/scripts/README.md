# Review scripts

The tools of the review loop. Each script's header has the full usage, what it reads, what it prints and the fault that
made it necessary. Python 3.9+; install the packages with `pip install numpy pillow opencv-python soundfile`. ffmpeg on
PATH (or `FFMPEG=/path/to/ffmpeg`) for the two that read or write video.

Films are folders of one image per frame named so they sort in order (`f_000000.png` ...), as the game's autoplay writes them,
optionally with a `frames.csv` (one row per frame).

| Script | Finds | Run |
|---|---|---|
| `scan_frames.py` | single-frame glitches: a frame unlike both neighbours while they agree | `python3 scan_frames.py <frames> [--top 12] [--bar 6]` |
| `altscan.py` | a strobe as against motion: 40 px blocks whose brightness flips up-down-up frame to frame (z-fighting, reflection pops, one-frame flashes, a pose flipping), per half second; `run_all.sh` prints it as the `strobe` row | `python3 altscan.py <clip.mp4> [--range A,B] [--json out.json]` (`--selftest`) |
| `flicker_scan.py` | local flicker even while the camera moves (optical-flow warp, brighter or darker than both neighbours); `--thin 5` for rain and window grids | `python3 flicker_scan.py <frames> [first last] --mask x0,y0,x1,y1 ... [--block 8] [--thin 5] [--maps out/] [--json out.json]` (masks in the film's pixels; `--selftest`) |
| `sheet.py` | a contact sheet of chosen frames, each labelled with its time | `python3 sheet.py <frames> out.jpg 4 320 0 120 240 -1`, or `--every <secs> [--rows n]` |
| `crop_grid.py` | 16 consecutive close-up crops, to judge fingers, feet and cloth edges frame by frame | `python3 crop_grid.py <frames or mp4> <first> x0,y0,x1,y1 out.jpg` |
| `check_cuts.py` | a shot whose first frame differs from its second (a light, pose or visibility set a frame late) | `python3 check_cuts.py film.mp4 [--band 0.11,0.80]` |
| `cam_smooth.py` | lens jolts and rotation jolts from a per-frame camera log, cuts left out | `python3 cam_smooth.py play.log [--tag CAM]` |
| `pose_check.py` | twitches (out and back), snaps and sliding planted feet from a per-frame bone log | `python3 pose_check.py play.log [--tag POSE] [--who hero]` |
| `probe_ab.py` | which switch removes a one-spot strobe: the same box scored across probe films | `python3 probe_ab.py x0,y0,x1,y1 base=dir1 noshadow=dir2 ...` |
| `check_comment_code.py` | C++ swallowed by a `//` comment (a lost shot, a lost light setting, a lost brace) | `python3 check_comment_code.py Source && <build>` |
| `make_video.py` | the final encode: two-pass x264 filling a size cap; refuses a take that is too long or dropped a frame | `python3 make_video.py <frames> out.mp4 [--audio mix.wav] [--preset slow]` |

## Log lines the game writes

Behind a flag (`-camlog`, `-poselog`, ...), one line per rendered frame, after the camera step:

```
CAM <x> <y> <z> ry=<yaw deg> rp=<pitch deg> fov=<deg> cut=<0|1> ph=<phase> shot=<shot>          (cam_smooth.py)
POSE f=<frame> who=<name> ph=<phase> act=<action> Pelvis=x,y,z Head=x,y,z L_Hand=x,y,z L_Foot=x,y,z ...   (pose_check.py)
FACE shot=<id> frame=<n> eyes=<x>,<y> chin=<x>,<y>            (ue-lighting-and-cinematics/scripts/face_light.py)
```

Positions in Unreal units from the camera and the pose actually drawn that frame (never an internal value a cinematic may be
overriding). The tag can sit inside a normal log line. Prove each check fires on the old code before trusting its zero.

## Elsewhere

- `checks/`: the clip checks (`build_fresh`, `check_cut_reasons`, `exposure_curve`, `check_cam_jumps`,
  `passthrough_check`, `focus_check`, `shadow_check`, `look_color`, `rim_ratio`, `run_all.sh`) and a one-pass Blender
  `check_geo`, with the logs the game must write for them, what each found and whether it gates a take or only informs.
- Geometry and asset checks (`check_overlap`, `check_floating`, `probe_normals`, `probe_box`, `render_portrait --probe`,
  `glbcheck`, `make_ground_grid`, `check_path_clear`, `check_footprints`, `kitdata`): `ue-characters-and-assets/scripts/`.
- Light on faces and the flame preview: `ue-lighting-and-cinematics/scripts/`.
- Not shipped, because each game writes its own: the build-and-run wrapper (build, commandlets, autoplay modes, stills, `-filmfrom/
  -filmto` probe windows), `plan.py`, and the sound mixer that rebuilds a film's soundtrack from the game's sound event log.
