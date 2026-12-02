# Character motion, hands, fit checks and export

Contents
1. Clips authored by script
2. Motion capture for locomotion
3. Hands, grips and held props
4. Poses that read
5. Fit and contact checks before export
6. Export and validation
7. In Unreal: the anim instance

For faults found later on film (pops, jitter, skating, hands in bodies), see `ue-visual-quality`,
references/characters-and-motion.md.

## 1. Clips authored by script

- **Every clip is a function of time that gives a target pose**, and the baked pose is not the target: pelvis, spine,
  neck, head, clavicles, legs and face pass through damped springs (frequency and damping per bone group, heavier parts
  slower, read a little later down each chain). Moves anticipate, lag, overshoot and settle; limbs move with offset
  timing; nothing is linear and nothing pops.
- **Eyes are never filtered**: saccades eased over 40-60 ms between fixations.
- **Loops** are simulated over three periods and the last one kept, with the seam error spread over the loop.
- **One-shots** start exactly on their base pose and ease back onto it over their last 0.3 s, then hand back to a
  breathing idle. Never freeze a pose.
- **Breathing, micro-motion and tremors** are sums of sines at whole multiples of the loop rate (seamless), under 6 Hz.
  Held poses take one slow sine; stacked wanders made a head shake.
- **A typical set**: a breathing idle, Blink, Talk, Listen, Look, Reach, Brace, Relief, Resolve, plus the part's own.
- **A run of moves is one curve summed over all of them** (hops timed from each hop's own start cut one dip off where the
  next began), and a curve is never gated by a plan made later than the curve starts.
- **Every one-shot that reaches for a prop is checked against where the game really puts that prop**, and driven there
  with two-bone reaches during the clip (a pickup authored for the floor grabbed air beside a bench).
- **Signs are measured, not read**: in component axes the character's left is -Y; check every rotation on a still.

## 2. Motion capture for locomotion

A procedural walk on a small, fast hero read as "goofy". Locomotion that must look real comes from Rocketbox mocap
clips (MIT: walk, run, fast run, idle), retargeted onto our cast.

- **Retarget Rocketbox to Rocketbox** by copying each bone's world rotation through the change of bone frame (Biped
  frames are shared, so joint angles transfer exactly). Scale the pelvis path by leg length, not hip height.
- **Retarget onto a generated rig** (a Meshy body renamed to our bones): the two rests are different postures (arms down
  against a T), so swing each target bone onto the source bone's rest direction before the delta, match the arm chain's
  twist as well as its direction, and leave the head its own rest.
- **Cut one cycle heel strike to heel strike**, bake component-space deltas into a header, and check the rest in the game.
- **Choose clips by their own stride and speed**: a short-stride walk sped up reads as shuffling; pick one whose own
  speed is at or above the character's.
- **Blend clips by speed, in step on the heel strikes**; cap the cadence at a sprinter's rate and warp the stride for the
  rest; a small figure at jogging speed shows the run, never a stretched walk.
- **Fit the stance to the leg**: a short leg at speed cannot keep a foot down for the capture's share of a cycle, so
  shorten the stance to what the leg reaches, with one time warp for both legs and the pelvis.
- **Plant feet in the world** from heel strike, by the ankle and then the ball; cap the hips' drop for reach.
- **Footsteps play at the drawn heel strikes**, not on a rules timer.
- Judge a gait on a side-on probe film, never only from a chase lens behind a cape.

## 3. Hands, grips and held props

- **A hand holds a prop with its fingers**: a clamp pose authored round the prop (thumb across the front, fingers
  behind), the grip frame written in the hand bone's own space, the prop attached to that bone, a wider finger pose
  blended by the prop's thickness, and thumb gap and penetration measured on the skinned mesh for every prop.
- **A held prop sits in the grip, not on top of it**: its lower band (2-3.4 cm) behind the curled fingers, no wider than
  the fist; tall props stand on their foot, flat ones face the lens. Measure the band from the GLB into the kit data, and
  preview the grip in Blender from the eye.
- **A held board stands in front of the whole hand** (the fingers reach ~18 cm past the wrist bone).
- **A carried prop is authored in the pose it is carried in**, with the hand closed round it in the mesh (a mug modelled
  beside a hanging arm lay on its side on an open hand once the arm came up). Give it base and rim bones so the poser can
  stand it upright, and replicate the game's poser in Blender to measure tilt and contacts before import.
- **A grip is built twice** (the bar and the fist): make both from one axis.
- **Hands on a moving prop ride the prop**: hold each hand where the clip grips, carried and turned by the prop's rigid
  move; IK only the swing when the clip already holds the bar; cap the prop's motion before a hand leaves its grip.
- **Never blend two IK solutions** to move a hand between targets; move one target along a curve.
- **Build hands palm-in**, never palm-forward: a palm-forward glove turned skyward on every forward reach.
- **Hands at the head** (a phone, a receiver): lay the prop on the tangent plane of the head's measured ellipsoid, on the
  ear the lens sees, with a fully oriented hand and laid fingers.
- **A pointing hand** folds its fingers toward the palm (`Dir x PalmN`), turns each segment onto the aim, and from first
  person crosses the view.
- **An empty hand in a holding pose reads as a claw**: lower it when nothing is carried.
- **First-person arms** are authored in the lens's frame, on their own light rig, and hidden under every cinematic lens.

## 4. Poses that read

- **Judge a pose from the play lens against the board**, not by a penetration count: crossed arms that measured zero
  inside read as nothing like folded arms. Each hand grips the other upper arm as posed; tucked hands may sit a little
  inside the elbow, out of every lens's sight.
- **Big-headed figures** cheer with arms out to the sides (straight-up arms vanish behind the head); keep a prop arm still
  and pump the free fist beside the head; turn the figure to the lens.
- **Forward raises keep the palms in**; a straight-up raise turns palms out and fingers back.
- **Claps with curled hands** bring fingers through each other: give cheers that keep the hands apart.
- **A waiting figure needs a pose made to be seen at rest**, never a clip's first frame held.
- **An upper and lower body split** for a figure that aims one way and travels another: pelvis and legs toward the
  travel, chest toward the aim.
- **Never roll the spine for a lean while the hands hold something**; lean the neck and head.
- **Check reach before staging a two-handed move**: narrow shoulders and short arms cannot hold a pair out to one side.
- **Fix proportions before clips**: 33 cm arms set inside a round belly ran every seated clip's forearms through it.

## 5. Fit and contact checks before export

- **Pose each character in the real neighbouring kits** (its seat and sticks, its vehicle, its furniture, the props it
  holds).
- **Skin every mesh every second frame of every clip** and give each vertex near a neighbour surface a signed distance
  (negative is inside), grouped by body region. Use winding numbers for inside and outside and the unsigned distance for
  depth (a nearest-face sign read 4-8 cm "inside" near a jacket's open arm holes).
- **Report expected contacts with their depth** (thighs on the cushion, back on the seat, hands round the grips).
- **Self checks**: costume layers against the posed body, arms against the torso, hands against the head and face.
- **Measure the whole arm against the prop's exact shapes** (mitt, cuff and sleeve, and anything hanging near them), not
  only the wrist: a mitt check passed while the forearms crossed the bar.
- **Stand a held prop where the body leaves room**: a boot "on the knee" stood inside a belly that overhangs the knees.
- **Props on the body** (satchels, panniers) hang behind the arm's swing or from their top strap, outward only, and are
  fitted by measurement against the body and each other.
- **Seated characters**: solve the sit on the meshes (seat top, front edge, the posed legs, any tail), and plan a stand-up
  onto a clear spot.
- **Render the worst frame of each check** and look at it, with every part shown.

## 6. Export and validation

- Export one skinned mesh per character: body, garment, costume and hair joined, every UV layer renamed to the body's
  first before joining (or it exports as TEXCOORD_1 and Unreal draws it at (0,0)).
- Bake ambient occlusion into vertex colour R; one NLA track per clip; the character's sections of `anchors.json` and
  `clips.json` (bones, sockets, grips, capsules, clip timings) for the kit data.
- A validator parses each GLB and fails on a constant TEXCOORD_0 or any TEXCOORD_1; slot names without the kit prefix or
  joint names with spaces; a missing clip or wrong clip length; face bones missing from the skin.
- Review sheets: face, expressions, hands, the standing figure, every clip, and the character in place, under the game's
  key and fill colours, looked at before reporting.

## 7. In Unreal: the anim instance

- **A code-only anim instance**: base-clip cross-fade on the game's clock, two masked overlay slots, constant additive
  layers (leans), look-at shared across neck and head (adding only the remainder), reaches by two-bone IK.
- **Advance clips once per engine frame**: a code-driven instance had its update called twice a frame and ran every
  person at double speed. Log the update count per frame.
- **A clip that starts mid-blend blends from the pose on screen** (a snapshot of the last drawn mix), not from the old
  target; start without a blend on a camera cut.
- **`bEnableUpdateRateOptimizations = false` and `AlwaysTickPoseAndRefreshBones`**, so gameplay and checks never read a
  pose the camera changed; force LOD 0 on code-posed meshes; give poseable meshes posed far from their reference bounds
  (`SetBoundsScale`, never distance culled).
- **Count AnimSequences after every character import** and fail on zero or a missing clip; a missing clip is a game
  problem, not a silent frozen pose.
- **Never freeze a pose**: after a one-shot, blend back to a breathing idle and look at whoever is speaking.
- **Review people in Unreal close-ups at the film's framings**, not only in Blender.
