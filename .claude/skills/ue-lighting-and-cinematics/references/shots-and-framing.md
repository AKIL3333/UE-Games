# Shots and framing

Contents
1. The shot list
2. Title screens
3. Intros
4. Endings, tableaux and result screens
5. Close-ups
6. Framing solved numerically
7. Lenses and depth of field
8. Staging rules that save takes

## 1. The shot list

- **Intro, endings (win and each loss), and key moments are shot lists in the Director.** Each shot follows a subject,
  looks at a world point or another subject, and has its own FOV, length, exposure and lights. Slow motion sparingly.
- **Size shots to their lines**: a voice line and its caption start a moment into the shot they name and end before the cut.
- **Every shot actually plays**: count the cuts in the film against the shot list in the code (a `//` comment once
  swallowed `AddShot(B)`, and later `Shots.Add(Cl)`). A shot that never played was never checked: film it before
  restoring it.
- **A look point in a subject's own frame turns with the subject**: a world target (an altar) belongs in world space.
- **Refilm every cinematic shot after a dressing kit lands**, after moving a seat or prop the lenses pass, and after moving
  any character for a play fix.

## 2. Title screens

- **Compose the title from stills against the board** before the first full take.
- **A title figure needs depth behind him, not a wall**: receding arches, a gate, candlelit niches; centre right, clear
  of the logo; lit from beyond and the side.
- **Solve the title lens** so the subject and the landmark both read beside the logo (a lens at the dog's head height had to
  tilt 13 degrees to reach a sign and cut the dog to a fragment; a 0.3 m lens 2 m behind him, aimed by a small grid
  search, framed both).
- **Live, not frozen**: idle sways inside the range where nothing hidden shows, practicals breathing, life in the scene.
- **A set piece one phase hides starts hidden**, never fading out from its defaults on the title.

## 3. Intros

- **End the intro's last shot exactly on the play lens's pose** (place, yaw, pitch, lens) in the play lens's own frame,
  so play begins without a cut.
- **Swing a hand-off round the subject** (angle, radius and height eased, the aim kept on him until late), lifted over what
  stands beside him; a straight line from in front to behind filmed the floor.
- **One narrator at a time**, every caption keyed to its shot, never to an absolute time.
- **The intro cue runs through the countdown** with a hit on each number and cuts on "Go".
- **Dress the ground behind a start**: an intro's gate lens looked into black at a walled dead end.
- **Don't swing a fast orbit round a subject** in snow or particles under depth of field.

## 4. Endings, tableaux and result screens

- **The play HUD fades out completely over the player's own view before the first ending shot**; hold the play view
  until it has faded, then cut. The score shows once.
- **Stage the closing tableau**: rivals finish and drive onto places beside the winner on the side no ending camera looks
  across; place the team on the cut frame on a spot the lens was authored for (a lens aimed at the cast's centroid filmed
  an empty planter).
- **Author the closing shot for that tableau** and solve its framing numerically (section 6).
- **A celebration is an action with a cause**: a real leap on a ballistic arc, landing, a step round to the lens, a wag,
  never a body bouncing on a timer.
- **Big-headed figures cheer with arms out to the sides**, turned to the lens.
- **Result screens sit over a live drifting scene, never a black cut**; frame the subject in the space the panel and
  buttons leave; stats count up.
- **Keep the closing word or landmark intact** (a collapse that dropped sign sections left "CA I O").

## 5. Close-ups

- **Frame from at least about 1.2 m, eyes on the upper third.** Never aim at a bone every frame: aim through a critically
  damped follow (~0.4 s, reset at each cut) that takes only part (~55 %) of the head's motion, and give each face shot its
  own share.
- **Three-quarter, knees up** for stylised faces (a voxel face is a flat mask in a tight close-up); a long beak pointed at
  the lens hides the eye: shoot about 60 degrees off the facing.
- **Frame a seated or four-legged character from its posed height**, not its length.
- **Light the face where it is** (character-lighting.md) and focus on it every frame.
- **Nothing between lens and face**: no flame, particles, glare, tinted glass, hand or prop.
- **A first-person hand reaching toward a face** is hidden under the cinematic lens.

## 6. Framing solved numerically

- **Project heads, faces, hands, feet and landmarks through candidate lenses**, with the letterbox (bars hide about 10 %
  top and bottom) and the result card's or caption's rect as limits.
- **All subjects inside 80 % of the frame, the key figure on a third**; search the lens position and aim for the board's
  layout, then check a still for halos and heads touching the letterbox.
- **Model subjects by their real bounds** (a 1.5x hero drone is a 1.5 m sphere, not a point) and **test the line from
  the lens to each subject against every footprint**: a solved lens had a whole building between it and the hero, and a
  point-subject solve cut the hero at the frame edge. A ~100-line grid search (route eval, projection, score against
  thirds or a box, occlusion, facing angle) found every lens of a 10-shot cut in one pass.
- **Dressing seeded along edges sits where ground lenses go**: check each authored lens's first still for foliage at the
  lens (a landing lens sat inside a pine), and move the lens or clear the dressing round it.
- **Test nearby objects by angular size, not centre angle**: a 1.5 m object 2 m from the lens covers 37 degrees either
  side of its centre.
- **A centred lens on a doorway** shows every diagonal; solve the field of view first (holding a seated dog and a whole
  doorway needed 83-95 degrees), and steer the subject onto the axis.
- **A backdrop creature or landmark** stands where its whole height fits (distance >= height / tan(half vertical field)),
  and clears the nearest wall top from the low lenses.
- **A questioned subject off centre** shifts the look point sideways (a yaw offset barely moves a subject the lens looks
  down on), and tags are placed by its projected bounds.

## 7. Lenses and depth of field

- **`SetFieldOfView` is the horizontal angle.**
- **Long, nearly isometric lenses** read a tactics board; **low wide lenses** (5 degrees down, 50 degrees wide) make a
  cinematic final frame across a set piece; side-on lenses sit close and a little above, yawing a few degrees as they track.
- **Depth of field focused on the subject along the view axis every frame**, stopped down until what shares the frame reads
  (f/7-8 at 36 mm; a fixed focus on a pushing lens left the face soft at both ends).
- **A miniature look** comes from a large sensor and a wide aperture (150 mm at f/1.4 gave a tilt-shift softness).
- **Depth of field also hides far shimmer** behind a close-up (6.5 to 1.2 on a flicker scan).
- **Shutter per shot**: standing lenses on crossing vehicles get a short one.
- **First prove depth of field renders**: `r.DepthOfFieldQuality=0` in the project's Config makes every focus setting a
  no-op (exposure-grade-and-atmosphere.md §4). One still at f/1.4 with a near focus shows it in a second.
- **Rack focus recipe**: focus distance eased on a smootherstep between the two subjects' distances along the view axis
  (not the straight-line distance), over 0.3-0.7 s, starting a beat after the trigger; a large sensor (60 mm) at f/2.8
  made a 10 m to 23 m pull read on a racing lens. Plan the landing frame window and check it with
  `ue-visual-quality/scripts/checks/focus_check.py --rack first,last` (it holds the landing for 10 frames, so the
  subject leaving frame later does not move it). A rack onto a reflection focuses on the water's depth (light-rigs.md §6b).
- **A photo-finish rack**: lens locked off on the line, clear of the gantry's own legs on the line's extension (they
  filled the frame twice), slow motion eased in, focus from the line marker to the car.

## 8. Staging rules that save takes

- **Write the beat sheet before the shot list** (`Docs/BEATS.md`): per phase what the viewer must feel, the subject and
  the reveal or turn; per shot its beat, a foreground, a subject and a background layer, the blocking for that lens and
  the move (static, push-in, pull-out reveal, crane, orbit, lead, follow-through). A correct-but-flat cut came from
  framing each shot with no beat (one test game's first pass: one chase for 14 s, every subject centred).
- **Stage an event on a locked-off wide that sees it travel**: search the lens for the most event sources in frame and
  unoccluded and the widest spread of their trigger times, and penalise frames walled by a near facade (a power-cut wave: a
  street-axis lens saw 4 fixtures over 0.58 s with a wall over 38 % of the frame; a side-on lens 34 m up saw 7 over 0.87 s).
  Put a beat of nothing between the event and the answer (the drone's lamps 0.8 s after the dark reached it).
- **A foreground layer is placed for the lens, not seeded**: project a screen point at a depth to the ground, size it by
  its real bounds, and test it as a blocker of every subject line. A lamp column 2.5 m from a low lens filled 40 % of
  the frame and hid the drone; kit props are much larger than their names suggest (a "crate" at scale 1 is 1.6 m).
- **Sight lines keep 1-2.5 m off every footprint**: corner columns and roof kit overhang the slot; a 0.3 m margin passed
  three lenses whose subject sat behind a corner column on the still.
- **Keep the shot table in one parsable place** and have the checker read the code, so the cut count and every framing
  are checked against what plays, not a copy.
- **Stage in stills first**: keys that run to a moment (`intro=`, `end=<s>`, `endshot=<i>,<f>`, `roof=jump jumpt=<s>`),
  stopping an `intro=` fast-forward short by the settle time.
- **Pose subjects for the shot the camera cuts to this frame** (`ShotT + Dt > Len` means the next index), or the first
  frame shows an empty set.
- **A waiting figure needs a pose made to be seen at rest**; enemies never appear from nothing.
- **Signature moves must be followable** (a blink at 20-37 m/s vanished under motion blur; a 0.6 s glide reads).
- **Frame a strike or event on the target and where it lands**, wider the farther apart; show each one, not only the first.
- **Hide every interior component while the lens is outside**, switched on the cut frame.
- **Lights for the shot**: exteriors only one shot sees get their own lights; close shots under stage lights their own
  exposure, switched at the cut.
