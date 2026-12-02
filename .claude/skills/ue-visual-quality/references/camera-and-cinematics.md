# Camera and cinematics

> If `ue-lighting-and-cinematics` is loaded too, its `camera-motion-and-cuts.md` and `shots-and-framing.md` cover sections
> 1, 3, 5, 6 and 8 here nearly line for line: read only sections 2, 4 and 7 here.
Contents
1. Springs and followers: the maths that keeps a lens smooth
2. The chase or play lens
3. Boom collision and clearance
4. Close-ups and faces
5. Cuts
6. Staging intros, endings and tableaux
7. Captions, voice and shots
8. Measuring the camera

## 1. Springs and followers

Almost every "camera weird" note came from a target fed raw, or a smoother used wrongly.

- Follow eased targets on critically damped springs stepped exactly:
  `x0 = x - want, j = v + w*x0, e = exp(-w*dt); x = want + (x0 + j*dt)*e; v = (v - w*j*dt)*e`.
  Explicit Euler explodes once w x dt passes ~1 (stills on a loaded server flung bones 13 cm).
- Never use an exponential ease on a lens: it starts at full speed (7-14 cm jolts).
- A spring's acceleration steps whenever its target steps. Where a target can step, use an acceleration-limited
  follower, and brake by the motion: a boom moving in fast must brake at the fast rate even when its target jumped out
  (braking at the slow "out" rate ran the lens through the subject).
- Never write a blended output back into a spring's state (a 0.34-0.43 m jolt at every phase change).
- Never hold a moving lens by making its current position the spring target: glide it, damping its speed.
- A spring on a world position trails a moving subject by about 2v/w (2.5 m at 8 m/s): carry the rig by the subject's
  own velocity (itself on a spring) and spring only the offset.
- Ease every framing switch and blend weight; a wide shot whose weight switched 0 to 1 stepped its target 40 m.
- Smooth the rendered camera apart from the gameplay facing: put rendered yaw, pitch and anchor on springs; never touch
  the facing the rules read (easing it cost a run 22 s). A second critically damped spring gives continuous acceleration.
- Order each tick: simulate, pose, camera, effects, HUD. A camera that reads the vehicle before its pose rides a frame behind.
- A camera that reacts to a flickering answer jitters: hold the nearest answer for a few tenths of a second.

## 2. The chase or play lens

- Hold the offset in the subject's own frame; a world-space spring lags metres behind at speed.
- `SetFieldOfView` is the horizontal angle.
- Test framings with stills before changing the chase camera, from the board's numbers (where the subject sits, how big).
- Cap turn rates (90-100 deg/s, 180 deg/s2); take a reversal round the side with more room; a look-back that whips 140
  degrees swings the boom into walls.
- Line the lens up with each doorway as it passes; a centred lens on a doorway shows every diagonal, so steer the subject
  onto the axis.
- A chase-camera lift needs a ceiling under overhead dressing, and an autoplay check for the lens above it.
- Frame chasers by rising a little, not by pulling back into where overtakers drive.
- Keep the lens inside the corridor (bound - 0.7 m to 1.1 m); widen it where it must come closer.
- Pack visibility is a camera matter too: measure rivals in the real lens (`pack_in_view`, `car_view=`) and stage them where
  the lens sees them, or the race looks run alone.
- Iso and top-down lenses keep the subject centred: centre cards cover it; anchor cards to a side.
- In an iso lens an opponent "up-screen" overlaps the hero's upper body with no 3D contact: take spots beside each other
  as the lens sees them, and swing the lens round a fight that still lines up.
- Things that rise toward the lens (a hunting drone) must not pull the look off the subject: clamp the look within ~12
  degrees of the body and check the subject stays inside 90 % of the frame (`subject_off_frame`).
- Side-on and diorama games: lens closer and a little above, a few degrees of yaw while tracking, a foreground layer,
  real shadows; never solid foreground pieces between the lens and the lane.

## 3. Boom collision and clearance

- Test the line from the subject to the lens against spheres along every big prop and character each frame; detect a
  metre early and shorten on a critically damped spring.
- Test both candidate heights, ease to the low one before an overhang, and predict shelters ahead along the run.
- Test a look-ahead where the lens can be (2 m inside the street), not at the subject's side offset (every point fell
  inside the margin and the boom snapped to its minimum).
- Test the boom where the segment crosses each wall face, not only at sample points (a slanted boom passed a partition).
- Sweep with a sphere small enough not to catch ribs a metre away; lift only part of the shortfall.
- Search yaw offsets when the wall at the subject's back blocks the boom; keep the choice unless another wins clearly.
- Constraints applied straight to the target jump at speed: sum every pull and follow the sum on its own spring. Prove
  the clearance checks (`hoop_lens`, `lens_in_solid`) fire with the pull switched off.
- Forget solids that are gone (a smashed stone's block kept flagging the lens).
- Run the clearance checks under every lens, the intro's too (a gate shot dollied through a brazier).
- Lowering a lens finds new obstacles: test every solid list (houses, posts, the plan's boxes) when choosing a lens.
- Hide pennants and props at the lens; hung decoration placed by rejection against every lens path (7 m clear).
- Lamps and props on faces that line a path must not stick into it.

## 4. Close-ups and faces

- Frame a close-up from at least about 1.2 m, eyes on the upper third. Never aim at a bone every frame: aim through a
  critically damped follow (about 0.4 s, reset at each cut) that takes only part (~55 %) of the head's own motion.
- Give each face shot its own follow share (a 55 % share of a head dip crowded the caption).
- Focus on the subject along the view axis every frame and stop down until what shares the frame reads (f/8); a fixed
  focus on a pushing lens left the face soft.
- Light the face where it really is (see lighting file); measure lit side, eye sockets and background per face shot.
- Never put a flame, particles or glare between the lens and a face. Never film a face through a tinted pane.
- Check every close-up as a still for halos, heads touching the letterbox, props inside the lens.
- Don't cut to a close-up of a moving vehicle under a low sun (a pole's shadow covered the pilot for one frame).
- Voxel and toon faces read at three-quarter, knees up; a long beak pointed at the lens hides the eye: shoot ~60 degrees off.
- Nothing large near the lens: a 1.5 m object at 2 m covers 37 degrees either side; test by angular size, not centre angle.
- Stage close shots for what stands behind the subject: an additive shaft before a bright window is a white wall.

## 5. Cuts

- Call `PlayerCameraManager->SetGameCameraCutThisFrame()` on every cut, and turn motion blur off in the post settings for
  three frames after it. A cut flag raised at a shot's end must survive to the next step.
- Pose the subjects for the shot the camera cuts to this frame (`ShotT + Dt > Len` means the next index), or the first
  frame shows an empty set.
- A phase switch that shows a new set sets that set's first shot on the same tick; labels tied to the old set vanish on
  the cut.
- Hide every interior component while the lens is outside (and the reverse), switched on the cut frame.
- Lights that ride the lens are placed after the camera step, or the cut frame lights the old view.
- Never cut between near-identical angles; glide in from the live lens instead (`BlendIn`), carrying the lens's motion.
- Check every shot plays: count cuts in the film against the shot list in the code. A `//` comment once swallowed
  `AddShot(B)`, and later `Shots.Add(Cl)`. Run `scripts/check_comment_code.py` before every build, and gate the build on it (`&&`).
- A shot that never played was never checked: film it before restoring it.

## 6. Staging intros, endings and tableaux

- Intro, endings (win and each loss) and key moments are shot lists in the Director. Slow motion sparingly.
- **Solve closing framings numerically**: project heads, hands, feet and landmarks through candidate lenses with the
  letterbox and the result panel's rect as limits; all subjects inside 80 % of the frame, the key figure on a third. Then
  check a still (`end=<s>`, `endshot=`) for halos and heads touching the letterbox.
- Stage the closing tableau: rivals finish and drive kinematically onto places beside the winner, on the side no ending
  camera looks across. Place the team on the cut frame on a spot the lens was authored for.
- After moving any character for a play fix, re-stage every shot that sees them in stills.
- End the intro's last shot exactly on the play lens's pose (place, yaw, pitch, lens) in the play lens's own frame, so play
  begins without a cut. Swing a hand-off round the subject (angle, radius, height eased, aim kept on him until late), not a
  straight line that films the floor.
- Refilm every cinematic shot after a dressing kit lands, and after moving a seat or prop the lenses pass.
- A title figure needs depth behind him, not a wall; keep him clear of the logo. Compose the title against the board.
- Backdrop giants and landmarks must be seen from the lenses that play (title, intro, chase): check elevation against the
  nearest wall top; light them for where they stand.
- The last set piece may need its own low lens with a world built for it (sky texels for the low sky, city rings low
  enough to leave sky above).
- A celebration is an action with a cause (a real leap on a ballistic arc), staged for its lens.
- Never let the play HUD share the screen with the ending: hold the play view until the HUD has faded, then cut.
- Result screens: over a live drifting scene, never a black cut; frame the subject in the space the panel and buttons leave.
- Count, then show: the result card's stats count up; the score in one place only.

## 7. Captions, voice and shots

- Key every caption to its shot, never to an absolute time (a shot added in front moved every line onto the wrong picture).
- One narrator at a time: queue lines, each timed from the end of the one before; size shots to hold their lines; a line
  still playing at its cut is a problem (`voice_over_cut`), a dropped intro line too.
- A dialogue box must not outlive its shot: size shots to the line plus the box's fade.

## 8. Measuring the camera

- Log the lens every frame (`-camlog`) with the state beside it, and run `scripts/cam_smooth.py`; jerk is the second difference.
- In autoplay, `camera_jump` on the lens's second difference (restart at cuts, skip three frames round a cut), with the
  worst value in the result line (`cam_jerk=`). Prove it on a known snap.
- For a filmed shot, phase correlation on the background (px a frame and its second difference).
- Elevation and distance of the rendered lens over a run (frames over 40 degrees fell from 82 to 39 once the boom swung
  to the side instead of craning).
- Judge the rendered lens, not the internal boom: a turn lens or cinematic may own the view.
