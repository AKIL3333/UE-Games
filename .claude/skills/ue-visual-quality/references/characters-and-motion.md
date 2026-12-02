# Characters and motion

People and creatures are where viewers look first and forgive least. The full human pipeline is in the
`ue-characters-and-assets` skill; this file keeps what decides how they look and move on screen.

Contents
1. Casting and source
2. Body, clothes and paint
3. Hair
4. Faces that live
5. Animation that never looks frozen or stiff
6. Feet, gaits and ground
7. Hands, grips and held props
8. Keep-outs: limbs against bodies, cloth and props
9. Pops, jitter and timing traps
10. Creatures, Meshy and Tripo
11. Enemies and cast entrances
12. Review checklist for a character

## 1. Casting and source

- Humans are realistic people from the preferred sources (MetaHuman where the project allows it, MakeHuman and Anny
  bodies; Rocketbox scans as the fallback: see `ue-characters-and-assets`), never primitives, toys or SDF figures. AI-generated humans are fine after those once the face passes a close portrait (a
  generated face has fewer pixels and no face rig).
- Never reuse a hero's face from an earlier game; viewers spot it at once. Make every hero face new: a MetaHuman
  blend of presets, a MakeHuman or Anny face from its own settings; Rocketbox's fixed faces stay in crowds and the
  background (`ue-characters-and-assets`). Child scans may be reused.
- A large face must pass a beauty test beside the reference, not merely "not uncanny". Render a lit close portrait in
  Blender before import (`ue-characters-and-assets/scripts/blender/render_portrait.py`) and look at it.
- Crowds are posed and baked scanned avatars facing the action, never primitive figures ("plain mannequin dolls").

## 2. Body, clothes and paint

- Quads plus one level of Catmull-Clark so faces, ears, hands and shoulders have round silhouettes; eyeballs back on their
  radius; decimate only what no camera gets near.
- **Never paint skin over a scan's clothes to fake a bare body** ("plastic dolls"). Show bare skin only where the scan has
  it. For different clothes, swap the body for one already wearing the garment (professions share one skeleton; join at
  the neck seam), or author one garment and delete the clothed body under it.
- Paint out logos, badges and prints in colour, normal and specular, or they ghost back under light. Find a print by what
  differs (brighter or off-hue), dilate past its outline, fill coarse to fine from the plain cloth, add the knit grain back.
- A scan that wore a hat carries the hat in its texture: the brim's baked shadow (lift each row to the colour above the
  brows), a smeared island edge, and a dome that must leave the cut along the forehead's slope.
- Paint garment details per texel from 3D position, normal and skin weights (a hi-vis vest, knee pads, a shirt V), never as
  offset shells (shells fold into faceted flaps; rigid pads stand off bent knees). Find collars by UV island.
- Garment borders painted per face zig-zag like torn paper: cut the mesh along the region function's border first.
- Costume pieces are closed solids a few mm proud, built in layer order (sleeve outside robe, beard outside belt), never
  coplanar. Shade every authored piece smooth (faceted pieces read as "origami").
- Cloth that is not part of a sleeve follows the chest: jacket panels skinned to the upper arms rose into a pointed flap
  on every reach. Render with every part shown (review renders that hide parts hide this).
- A short-sleeved scan recoloured as a sleeve keeps its arm hair and pores: paint flat cloth, wrist taken from weights.
- Match the hands' colour to the face (scan hands can be paler and pinker).
- A rigid shell cannot become soft clothing; a silhouette coat is a metaball envelope over the posed body.
- Place a garment piece by a ray from where it is seen (a tie cast level onto the chest), never by the nearest surface to a
  point in front (it wrapped onto the chin). Bind accessories rigidly to the bone they hang from.
- Weight new vertices in bmesh before writing the mesh, never by index afterwards (a crown kept no weights and tore into a
  fin when the head bowed). Judge new geometry in posed clips, not at rest; print a mesh's longest edge after every
  deforming pass.
- Pieces added to a scanned character take the scan's UV layer name before the join, or their UVs export as TEXCOORD_1
  and draw at (0,0) (invisible hair cards). Parse every GLB and fail on a constant TEXCOORD_0.

## 3. Hair

- Hair is cards with a strand texture (fine strands, staggered roots, tapered tips), layered and fanned, edge hairs along
  the hairline, a few strays. Never tubes: they read as grey worms.
- Bleed hair colour into empty texels (`ue-characters-and-assets/scripts/fix_hair_bleed.py`), or mipmaps give every card a white
  fringe.
- Paint the scalp under the cards hair-coloured through a baked scalp mask, and keep skin subsurface off it, or the crown
  reads bald from every lens above.
- Lay crown cards straight back as well as sideways; comb from a point in front of the brow (a fixed direction hung front
  cards over the eyebrows).
- Check hair from directly above and from the play lens with the body hidden, and in the game's light.
- A full head of dark hair seen from behind reads as a black ball: repaint the back per texel, face untouched.

## 4. Faces that live

- Rocketbox heads carry lid, eye, jaw and brow bones: use them. Re-pivot the lid bones on the eyeball's centre so a blink
  is a pure rotation (about 50 degrees shut; further opens the eye again). Check closures in close stills (`lid=`).
- Eyes lead the head and make small saccades (40-60 ms) between fixations; upper lids follow the eyes' pitch.
- Look-at whoever speaks, through a critically damped follow; add only the remainder when a clip already turns the head;
  check a point in front of the face, not the head bone.
- A head look whose share changes by state snaps the head between states: keep the look on its own follow.
- Hold blinks across a cut. Talk, listen and expressions as small translations of face bones.
- Teeth as one continuous strip with soft grooves, following the lip that lifts over it; a mouth cut takes the skin, with a
  dark-red back wall deep inside, teeth and a tongue.
- Frame the face as part of the intro once it moves.

## 5. Animation that never looks frozen or stiff

- **Never freeze a pose.** After a one-shot (victory, bow, reach), blend back to a breathing idle. A waiting figure needs a
  pose made to be seen at rest, never a clip's first frame held.
- Clips are functions of time that give a target, passed through damped springs per bone group (heavier parts slower,
  read a little later down each chain): anticipation, lag, overshoot, settle, offset timing. Nothing linear, nothing pops.
- Loops: simulated over three periods, seam error spread. One-shots start on their base pose and ease back over 0.3 s.
- Breathing and micro-motion: sums of sines at whole multiples of the loop rate, under 6 Hz. Held poses take one slow sine;
  stacked wanders made a head "shake".
- Smooth everything visual that follows input: steering, leans, turns eased over a few tenths of a second.
- Keep driving every racer and character during cutscenes; finished rivals park on staged places, not wherever they run out.
- An upper and lower body split: pelvis and legs toward the travel, chest toward the aim. A body facing 44 degrees off its
  travel read as "slanted at 45 degrees".
- Running arms when nothing is near; lean into acceleration; a head held against the shoulders' swing.
- A walk that reads as shuffling is usually a short-stride clip sped up: measure each clip's speed and stride and pick one at
  or above the character's pace.
- Cheers on big-headed figures: arms out to the sides, one fist above the shoulder (straight-up arms vanish behind the head);
  turn the figure to the lens. Forward raises keep palms in; a straight-up raise turns palms out.
- Give combat and actions weight: hit-stop, reels through real steps, distinct moves per enemy, and pay off every score with
  a character action, not only a number.
- Check every sign of a rotation on a still (in component axes the character's left is -Y). Name each rotation by what it does.

## 6. Feet, gaits and ground

- **A walk or run that reads goofy: use motion capture, warp it to the character.** Retarget Rocketbox locomotion clips (MIT)
  by world rotation onto a Rocketbox rig; blend by speed in step on the heel strikes; cadence by the square root of speed (cap ~2.55
  strides/s), stride warped for the rest; short legs at high speed need short stances (travel ~0.95 leg lengths) with one time warp for
  both legs and the pelvis (per-leg warps make a crouched run); plant ankle then ball, the ankle rising with the heel; cap the hips' drop;
  let the arms catch up after a landing's restart; footsteps from the drawn strikes. Judge it on a side-on probe film, not the chase lens.
- **Plant feet in the world.** A gait that sweeps feet by a phase skates (74 m of skating in one run). Step each foot on an
  arc to a landing predicted from a smoothed velocity, time steps by distance walked, force a step when a planted foot falls
  out of reach, settle feet one pair at a time when stopping.
- Shape stride and duty from a speed eased over ~0.1 s; finish a step caught mid-air over a few frames; never snap a foot.
- Hips stand over the lowest planted foot; when holding a foot would sag the hips, that foot steps. Keep IK legs a little
  bent (near straight, every cm of drop swings the knee tens of degrees); give near-straight limbs an explicit pole.
- Cap the stride rate (under ~4 Hz on a 30 fps film, ~4.5 Hz at 60) and lengthen the stride instead: legs at 13-15 Hz strobed.
- Ankles bend inside a real range (about -26..+20 against the shin); keys given against the ground folded ankles 60-100 degrees.
- Measure motion per frame, not only by eye: `ue-character-locomotion` `scripts/motion_checks.py` reads the game's pose
  log (planted-foot slide, floating and sinking feet, trunk shake in the body's frame, yaw steps, sideways crab). It
  informs; prove each number on the old behaviour first.
- Quadrupeds: trot by distance (diagonal pairs in turn), feet landing a little ahead of the hip; a planted paw sweeps back
  at the running speed, so at 10 m/s it is down for under a frame; the swing carries the read.
- Stairs at speed: aim each swing at the highest ground left on its path; the ground under a foot is the highest under heel,
  ball and toe; move the drawn height on an acceleration-limited path.
- Measure feet and bellies against the drawn floor: CPU-skin the body every other frame and test every vertex against a
  height grid of the floor (`foot_in_ground`, `boot_in_floor`, `char_ground`). Lift the body by what its lowest point would sink.
- Stand characters on the visible surface's real top, never z 0 or the plan height (a road ribbon 5 cm up with a crown sank
  every foot 10 cm).

## 7. Hands, grips and held props

(Grips: a measured hand, fingers closed onto their real skin, a Two Bone IK arm inside a person's joint ranges, a
first-person pinch, and holds that never flicker: `ue-tool-control-rig-grips`, after `ue-tool-rigify`. A starter kit's
one-pose grip is a fail.)

- Look at every hold from the game's own camera: the hand and what it holds in view while it happens. A ladle poured
  below the frame read as an invisible hand.
- A character's two hands never go through each other (`contact_check.py` `HANDS_RESULT frames_through=0`): guests
  planned to grab a bowl from 80 cm away knotted both hands.
- Skin and garment materials opaque (only hair, brows and lashes masked): an RGBA skin texture made blocky see-through
  hands.

- **A hand holds a prop with its fingers**: a clamp pose authored round the prop (thumb across the front, fingers behind),
  the grip frame in the hand bone's own space, the prop attached to that bone, a wide pose blended by the prop's thickness.
  Moving a relic about on a closed fist never read as "in hand".
- A held prop sits in the grip, not on top of it: its lower band (2-3.4 cm) behind the curled fingers, no wider than the
  fist; tall props stand on their foot; flat ones loop up, face to the lens. Preview the grip in Blender from the eye.
- A held board stands in front of the whole hand (fingers reach ~18 cm past the wrist bone).
- A carried prop is authored in the pose it is carried in, with the hand closed round it (a mug modelled upright beside a
  hanging arm lay on its side on an open hand once the arm came up).
- Hands on a moving prop ride the prop: hold each hand where the clip grips, carried by the prop's rigid move; IK only the
  swing when the clip already holds the bar; cap the prop's motion before a hand leaves its grip.
- Never blend two IK solutions to move a hand between targets; move one target along a curve.
- Reaches to a prop use the prop's real position in code, not where the clip was authored for.
- Hand on a held thing at the ear: lay the prop on the tangent plane of the measured head ellipsoid, on the ear the lens sees.
- A pointing hand: fold fingers toward the palm (`Dir x PalmN`), turn each segment onto the aim, and from first person aim
  it to cross the view. A glove modelled palm-forward turns skyward on forward reaches: build hands palm-in.
- Crossed arms: each hand on the other upper arm as posed; judge from the play lens against the board, not by a
  penetration count. Hidden penetration nobody can see is not a fault; a pose that does not read is.
- Big-headed figures holding props: keep the prop arm still and pump the free fist beside the helmet.
- An empty hand in a holding pose reads as a claw: lower it when nothing is carried.
- First-person: hide arms and held props under every cinematic lens; give them their own light rig; a hand reaching into the
  scene draws in when an enemy is at arm's length.

## 8. Keep-outs: limbs against bodies, cloth and props

- **Measure contacts on the real skinned mesh** (`ComputeSkinnedPositions`) against the prop's exact shapes, split rigid
  parts (skin, held things) from soft ones (fur, cloth), and log the worst gap per phase with bone, slot and action.
  An 8 cm bounding-box test passed six takes while 4,471 real problems were there.
- Arms against their own body: measure each clip on the skinned mesh (winding numbers for inside, unsigned distance for
  depth); fix proportions before clips (33 cm arms inside a round belly).
- Hands against other bodies: a per-frame keep-out in the anim proxy, after clips and reaches: test wrist, palm, fingertips
  and forearm points against bone-anchored capsules from the GLB; start each frame from last frame's correction, push
  straight out, ease back slowly once nothing has pressed for two frames. A hold is contact: holder and held ignore each
  other's arms.
- Hands against big bellies: measure torso sections from the GLB and push hand targets outside them before and after IK.
- Capes and scarves: interpolate the cape's bone chains at each test point's height and turn the upper arm forward until
  6 cm in front; scarf tails that hang from a collar counter the head's turn at the root. FCSPose caches reads: rotate every
  bone you have read along with the one you turn.
- Skirts: a keep-off swing turns about an axis fixed in the body, runs inside the pose it corrects, holds frame to frame,
  and lets go on the game's clock (`FApp::GetDeltaTime()`; proxies can see a zero delta).
- Props on the body (satchels, panniers): hang them behind the arm's swing or from their top strap, outward only.
- Seated characters: rise forward onto a clear spot, walk round furniture on A*, back in as they lower; a resting hand is a
  reach onto the measured top, palm down; check every skinned vertex against furniture (`fam_in_furniture`).
- Characters against the ground, props and litter from the first take, not only against each other.

## 9. Pops, jitter and timing traps

- A per-frame check over every drawn part (`pose_jitter`): a zig-zag is out-back-out on consecutive frames, a pop is one
  frame out of line; a single fast turn is motion. Video-mode frames went 249 to 1 once the causes below were fixed.
- Fixed-step accumulators: compare with a small slack (`SimAcc >= dt` stepped 1, 2, 3 steps in turn and every body stuttered),
  and draw bodies between the last two rules steps.
- A state that flips for one drawn frame pops the whole pose: keep the state.
- Fade every input that switches; give cloth bones a slower per-layer blend weight (0.2 s) than the body.
- Rate-limit every arm blend (an arm swept 90 degrees in two frames when one state ended before the next began).
- A dodge or dash eases in (0.07 s); a recovery eases all the way home; a step-out ends inside the bounds.
- Drawn yaw on a spring trails fast turns (22 degrees): ease the turn in the rules and draw it exactly.
- A part that comes off (a head) is drawn in its frozen pose on the frame it comes off (snap the copied pose to full weight).
- A gait timer that stops at its limit never passes a later threshold: let timers run on.
- Fingers chosen afresh every frame shake: a rest lane per finger, a smooth cycle by distance, every discrete choice eased.
- Explicit-Euler springs explode once rate x frame time passes ~1 (stills on a loaded server): use the exact step.
- Skeletal meshes: `bEnableUpdateRateOptimizations = false`, `AlwaysTickPoseAndRefreshBones`, forced LOD 0 on code-posed
  characters (automatic LODs dropped the lips at 4 m); `RefreshBoneTransforms()` right after posing a moved poseable mesh.

## 10. Creatures, Meshy and Tripo

- Read the checks behind a creature's poses before blaming the animation (a wing-room box that always touched the back row
  folded the wings every frame).
- Write a run of moves (hops) as one curve summed over all of them; never gate a curve by a plan made later than it starts.
- Neckless auto-rigged bodies: the head takes only a few degrees of any turn, the chest and spine carry the rest, or the nose
  stretches.
- Tripo and Meshy only where the user chose them and the brief and build box allow AI-generated models
  (`ue-characters-and-assets`, sourcing-and-licences.md §6). Prompt limbs clear of the body (touching limbs
  fuse and can never move); ask for fists if fingers are never posed.
- Meshy: rename bones, bake the 0.01 scale and turn into mesh and bones, name the objects; weights copied from a sculpt need
  checking by dominant bone (belly on the thighs dragged the body); add real wings where the model painted them folded.
- A pose a limb cannot reach is drawn stretched through whatever lies between: give it a reachable pose.

## 11. Enemies and cast entrances

- Never appear from nothing: make the next one ahead of time, waiting at its spot in a rest pose, turning as its turn begins.
- Every spawn point must be where the rules keep it (inside a solid, it was pushed 1.1 m on the first step).
- Signature moves must be followable: a blink at 20-37 m/s vanished under motion blur; a 0.6 s glide at 4-6 m/s reads.
- Give every enemy its own movement and make sure the film shows it (a signature due seconds in may never fire).
- Vary actions by the moment (strokes, falls) and measure the variety on the film, not in a rules test.

## 12. Review checklist for a character

- [ ] Lit close portrait beside the reference; silhouette and front-lit renders for hooded or robed figures.
- [ ] Hair from above, from behind and from the play lens; scalp not bald; no white fringe.
- [ ] Hands: grips seen in close crops; no fingers through props; colour matches the face.
- [ ] Feet on the visible ground in every phase; no skating; ankles in range.
- [ ] Every clip on the skinned mesh against its own body, its props and its neighbours; cloth and capes clear.
- [ ] Blinks, saccades, look-at; no frozen pose after any one-shot.
- [ ] `pose_jitter` and contact checks at 0 on the film, proved on the old code.
