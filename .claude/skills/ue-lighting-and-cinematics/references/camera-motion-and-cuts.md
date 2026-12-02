# Camera motion and cuts

Contents
1. The maths: springs and followers
2. The play or chase lens
3. Boom collision and clearance
4. Cinematic moves and glides
4b. Camera moves on the spring
4c. Event shots in a game: the camera answering the event; lens height per event
5. Cuts
6. Slow motion
7. Captions, voice and HUD across shots
8. Measuring the camera

## 1. The maths: springs and followers

- **Critically damped springs, stepped exactly**:
  `x0 = x - want, j = v + w*x0, e = exp(-w*dt); x = want + (x0 + j*dt)*e; v = (v - w*j*dt)*e`.
  Explicit Euler explodes once w x dt passes ~1 (a loaded machine at 0.1 s a frame flung bones 13 cm).
- **Never an exponential ease on a lens**: it starts at full speed (7-14 cm jolts).
- **A spring's acceleration steps whenever its target steps**: where the target can step, use an acceleration-limited
  follower, and brake by the motion (moving in fast, brake at the fast rate even if the target jumped out).
- **Never write a blended output back into a spring's state** (a 0.34-0.43 m jolt at every phase change).
- **Never hold a moving lens by making its current position the target**: glide it, damping its speed; when a run ends,
  let the lens glide to rest on its own momentum.
- **An aim follower on a moving subject trails it by 2v/w too**: feed the subject's velocity forward (target
  `subj + v*2/w`, and set the follower's velocity to `v` at the cut).
- **A world-space spring trails a moving subject by about 2v/w**: carry the rig (lens and look) by the subject's own
  velocity, itself on a spring, and spring only the offset round the subject.
- **Ease every framing switch and blend weight**; switching a lens kind in one frame stepped the target 4 m.
- **A camera that reacts to a flickering answer jitters**: hold an answer for a few tenths of a second.

## 2. The play or chase lens

- **Hold the offset in the subject's own frame.**
- **Smooth the rendered camera apart from the gameplay facing**: rendered yaw, pitch and anchor on springs, gentle while a
  bot films and tight under a player's mouse; never ease the facing the rules read.
- **Cap turn rates** (90-100 deg/s, 180 deg/s2); take a reversal round the side with more room; turn a footstep bob or a
  rattle into a slow sway.
- **Order each tick**: simulate, pose, camera, effects, HUD; anything placed from the camera comes after the camera step.
- **Keep the lens inside the corridor** (1.1 m inside every street edge) and test look-aheads where the lens can be.
- **A lens weight driven by "a feature is ahead" holds through the move it frames**, or the film never shows the move.
- **Pack and pursuers in view**: measure rivals projected through the real camera and stage them where it sees them.
- **A height anchor on a stiff spring** absorbs a jump's vertical flip (w ~22).
- **The subject stays inside ~90 % of the frame**, and the look never leaves it by more than ~12 degrees to show a threat.

## 3. Boom collision and clearance

- **Test the line from subject to lens against spheres along every big prop and character each frame**; detect a metre
  early and shorten on a critically damped spring.
- **Test where the boom crosses each wall face**, not only at sample points.
- **Solve blocking in order**: crane up a little, swing round the subject (up to ~60 degrees), shorten last; keep the choice
  unless another wins clearly.
- **Under overhangs**: test both lens heights every frame, ease to the low one before it would hit, predict shelters ahead.
- **Sum every pull** (hoops, roadside solids) and follow the sum on its own spring; a constraint applied straight to the
  target jumps at speed.
- **Test every solid list** (houses, posts, the plan's boxes, camera-only occluders for drawn art the rules leave open),
  and forget solids that are gone.
- **Run the clearance checks under every lens**, the intro's and the ending's too; check every cinematic path against the
  same solids before filming.
- **Hide or dissolve props at the lens** (pennants, flames); dressing near the lens path is placed by rejection.
  Particles too: snow, ash or leaves within ~1.2 m of the lens shrink to nothing, or one flake fills the frame.

## 4. Cinematic moves and glides

- **Glide into a shot from the live lens** (about 0.9 s, carrying the lens's own motion) rather than cutting between
  near-identical angles.
- **A shot may move for part of its length and hold after** (`MoveAt`/`MoveLen`).
- **Authored camera beats in slow motion** get the freeze's real length: fly in about 1 s on an arc, hold, reveal with a
  small pan; a 2.4 s fly-in, swing and fly-back showed a different view every frame.
- **Push an authored lens 1.4 m clear** of every pole, lantern and tree it passes.
- **A crash or event lens** stands where the event began and aims at a body bone, not riding with a vehicle that swings.
- **A cut-in picks its side once** at the cut, never every frame.
- **A kill or strike cam** blends its target by the hold weight and caps its turn rate (a target switch whipped 150 degrees).
- **Never fly a fast lens past repeated lit trusses**: keep near repeats under half their spacing per frame.

## 4b. Camera moves on the spring

Each move is an authored path whose progress is a C2 smootherstep `u = s*s*s*(s*(6s-15)+10)` (zero speed and acceleration at
both ends, so it eases in and out), and the lens rides that path on the critically damped spring of §1 with the path's
velocity fed forward (target `path + v*2/w`, w ~6, reset at the cut with the path's velocity). The aim stays on its own
follower. Measured on a 54 s test run: worst jerk 0.42 cm/frame², worst turn 86 deg/s, cut count = code.

- **Push-in**: distance (or a dolly toward the look point) eased over the shot; 10-20 % of the distance reads, more loses
  the frame. A locked-off event wide may push only as far as every event source stays in frame (a power-cut wave: 17 % = ~13 m kept
  all 7 dying fixtures; 25 % lost one) - check it in the solver, not on a still.
- **Pull-out reveal / crane**: distance and height on the same eased progress; the aim keeps the subject on its screen point,
  so the reveal is the world opening round a fixed subject.
- **Orbit**: azimuth on the same progress; keep it under ~15 deg in a 4 s shot unless the orbit is the beat.
- **Settled move** (a descending landing): the move ends early (75 % of the shot) and holds, so the shot lands before the cut.
- **Long-lens opening**: a far subject entering a shot reads small; open at a long FOV (a landing: 38 deg) and widen to the
  shot's FOV on the same smootherstep over ~3.5 s (under 0.5 % FOV a frame); the widening reveals the set and the figure,
  so the framing check must only require them after the widening.
- **Lead and follow-through on a turn**: drive the look point from the route's heading 0.5-0.7 s ahead (on its own spring,
  w ~4) and a long look distance (8 m; 3 m was hidden by the trailing lens and gave no visible lead), while the lens offset
  trails on the slower yaw spring (w ~2.2): the frame swings into the turn first, the lens comes round after it.
- **Motivated shake only**: seeded sum of 2-3 incommensurate sines (e.g. 1.7, 3.1, 5.3 Hz, weights .6/.3/.1, phases from
  `FRandomStream(seed)`), applied to the look's yaw and pitch only (never the lens position, which would trip jerk checks),
  at most ~0.5 deg; its weight follows the cause (downwash: drone moving within ~4 m over a pad and within ~6-22 m of the lens)
  on a critically damped spring (w ~3) so it eases in and out. Peak angular acceleration stays ~100-150 deg/s².
- **Never write a move's blended output back into its spring**; a glide onto a chase blends after the spring.
- **Log the subject the shot hands to**: across a no-cut glide, blend the logged frame-width subject too, or `check_cuts.py`
  reads a 20 % "zoom jump" at the shot boundary that is not on screen.

## 4c. Event shots in a game: the camera answering the event

A common note on a first cut is "a movie with cuts, the shots had no reason". A shot triggered by a game event must read
as the game camera reacting, not as an edit:
- **Leave from and land on the live lens**: the shot starts on the chase lens's pose at the cut (glide, §4) and its last
  0.8-1 s blends back onto the live chase lens on a smootherstep, so the return has no cut. Use the live lens's pose at
  the cut, not a stored one.
- **The motion comes from the event**: dodge away from the hazard on a near miss, duck low at the tunnel mouth, crane up
  when a route opens, hold a tripod when the car crosses a line. No move that the event does not cause.
- **The event's own object is in frame on the event frame** (the arch, the ramp, the finish line, the truck), and the
  world answers it: a light that flares on the event (a teal flare on the checkpoint arch, 0.15 s rise, 2 s fade), the
  lamps striking toward the lens, a HUD callout ("DRIFT", "REPLAY") on the cut frame. Keep HUD flash text off the
  shot's subject (a "GO" sat over the start lights).
- **Slow motion** eases in after the cut and back to full speed before the return.
- **End the shot on the game state, not on a clip-time window**: a replay shot that ended a frame before the game cleared
  its replay flag showed one frame of the chase lens on the replay car (`ue-visual-quality/scripts/checks/exposure_curve.py`
  flagged it as a one-frame flash). Check frames cut-1, cut, cut+1 of every shot end.
- **Overhead "map" shot** (a route opened): crane from the chase to ~24 m over 0.95 s, aim 2.5 m ahead of the car (6 m
  put it on the bottom edge), hold, ease back over 0.9 s.
- **Hood / bonnet cam**: mount it in the car's frame from the drawn mesh's bounds (front of the roof, looking over the
  hood), keep the hood's edge in the bottom part of the frame as the anchor, shake on the look only (§4b), and hold it
  through the event it is for (the tunnel exit).
- **Broadcast / tripod cams** (a replay): a fixed lens on a trackside anchor, the pan on a spring (§1) with velocity fed
  forward, the zoom holding the car's frame width; switch at the moment the car leaves one camera's best angle.
  **Test every anchor's sight line** for occluders (poles, gantry legs on the line's extension, a grandstand) by
  projecting the car's path before stills; one test found two blocked lenses only on stills.
- **Prove the lens values apply**: log the camera manager's final FOV and position, not the shot's variables (an
  `Out.Fov = ...` swallowed into a comment passed every still by eye; `ue-visual-quality/scripts/check_comment_code.py`
  finds those).
- `ue-visual-quality/scripts/checks/check_cam_jumps.py` lists a fast smooth move (a 24 m crane in 0.8 s, a dodge at 37 m/s)
  as FAST_MOVE, not a jump. A CAMERA_JUMP is a single-frame spike: fix it.

**Lens height and angle per event.** The event is answered by where the lens stands, not only by the cut. A jump shot
at chase height met every rule above and still read as a chase. Heights are lens above the road for a ~1.4 m car (roof
= 1.4 m); scale with the car's height. The chase lens for reference: roof +0.6-1.2 m, 5-7 m behind, tilt down 5-10 deg.

| Event | Lens height | Angle and lens | Framing |
|---|---|---|---|
| Jump | 0.2-0.4 m (under the car's flight path), 6-12 m past the lip, to the side | tilt up 10-25 deg, 24-35 mm | the car crosses sky at the apex with its underside visible, upper third; the ramp lip in the bottom third |
| Near miss | 0.5-1.0 m (door height, under the roof), on the far side of the gap or on the obstacle | level to +5 deg, 35-50 mm | the obstacle's edge as a soft foreground wedge on one side (20-35 % of the width); the car passes within 1-2 m of the lens, through the gap |
| Finish (photo) | 0.3-0.6 m, on the line's extension outside the track | level, square to the line, 85-135 mm | the line a vertical stripe at frame centre; the car crosses it side-on, nose on the line on the finish frame |
| Finish (gantry) | 6-8 m, on the gantry | 50-70 deg down, 24-35 mm | the line across the lower third, the car entering from the top |
| Replay broadcast | 1.5-2.5 m (tripod) or 4-8 m (scaffold, stand); one 15-30 m crane for the wide | tilt down 2-8 deg (30-45 deg for the crane), 70-200 mm, 30-80 m from the apex | zoom holds the car at 25-40 % of the width; one lens per corner, switched when the car leaves its best angle |
| Drift | 0.4-0.8 m, outside the corner, 6-10 m ahead of the apex | level, 24-35 mm, aimed back at the car | nose and side both visible (30-45 deg off its heading) so the slip angle reads; the corner's exit in the empty side of the frame |
| Checkpoint | 2.5-4 m (arch's lower beam), 3-6 m beyond the arch | tilt down 0-5 deg, 35-50 mm, facing the car | the arch frames the shot (70-90 % of the width), the car approaching head-on through it on the event frame |
| Tunnel entry | 0.3-0.6 m, 5-10 m inside the mouth, looking out | level, 24-35 mm, exposure for the outside | the portal a dark frame round the bright opening, the car entering backlit; or the chase lens dips to roof +0.2 m through the mouth |

Check the height on the event frame of a still before filming: a lens above the roof on a jump or a near miss is the
chase lens with a cut, not an answer.

## 5. Cuts

- **Call `PlayerCameraManager->SetGameCameraCutThisFrame()`** on every cut, and keep the flag alive to the step that needs it.
- **Turn motion blur off in the post settings for three frames after every cut**; a flagged cut still smeared. (Moot
  when the grade's motion blur is already 0.)
- **Pose for the shot being cut to this frame**, and set a new set's first shot on the same tick a phase switch shows it.
- **Log the cut in the same tick that moves the camera, before the frame is recorded** (`Film.Cut()` then the camera
  update, then `Film.Frame()`): a cut logged one tick early or late leaves a one-frame snap on the play camera that
  `cam_jumps` fails on the frame after the cut.
- **The chase share is a pacing rule too**: `check_cut_reasons.py` wants the play camera on at least 80 % of frames, and
  title, intro and result screens logged as their own shots count against it.
- **Switch looks, exposure, channels and hidden sets only on the cut frame.**
- **Start a new clip without a blend on a camera cut.**
- **Jump checks restart at every cut** and skip the three frames round it.
- **Check every shot's first frame against its second and third** (`ue-visual-quality/scripts/check_cuts.py`).

## 6. Slow motion

- **The rules step on some frames only in slow motion**: draw the subject between the last two rule steps (or carried on
  by the unspent part of a step), eased in and out, so the lens following it and the walls behind do not stutter.
- **Use slow motion sparingly**, for moments that earn it.

## 7. Captions, voice and HUD across shots

- **Key every caption to its shot**, never to an absolute time (a shot added in front moved every line onto the wrong picture).
- **One narrator at a time by construction**: queue lines, each timed from the end of the one before; a line still playing
  at its cut is a problem, a dropped line too.
- **A dialogue box must not outlive its shot.**
- **Music ducks under every voice line**, by what a layer plays, not by its name.
- **The HUD fades out before any cinematic cut**, and any UI tied to a set vanishes on the cut, never fading over the next
  shot.
- **A trailing lens moves every projected UI anchor**: check prompts and tags still clear captions.

## 8. Measuring the camera

- **Log the lens every frame** (`-camlog`) with the state beside it, and run `ue-visual-quality/scripts/cam_smooth.py`: jerk is the second
  difference; look for alternating second differences.

  Log the frame width at the **subject**, not at an aim follower: a lagging follower made `check_cuts.py` report 17 false
  zoom jumps.
- **In autoplay, `camera_jump`** on the lens's second difference, with the run's worst value in the result line
  (`cam_jerk=`), proved on a known snap.
- **For a filmed shot without a log**, phase correlation on the background (px a frame and its second difference); for a
  subject's shake, track its silhouette's centroid.
- **Judge the rendered lens, not the internal boom**: a turn lens or a cinematic may own the view.
- **Elevation and distance of the rendered lens** over a run show cranes that went too high (over 40 degrees down) or too close.
