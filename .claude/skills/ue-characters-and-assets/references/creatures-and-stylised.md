# Creatures, generated models, non-human enemies and stylised looks

Contents
1. Animals from Rocketbox
2. Creature motion
3. Generated characters and creatures (Meshy, Tripo)
4. Non-human enemies from scanned humans
5. Stylised looks: toon, voxel, clay, felt
6. Holograms, ghosts and see-through characters
7. Review for a creature or stylised figure

## 1. Animals from Rocketbox

- Rocketbox animal scans (MIT) carry no animations: gaits, IK and life are ours.
- A hero animal from a library scan gets its own look (coat colour, markings, shape: `ue-asset-modifier`), so it
  never repeats another game's.
- Prepare them like humans: scale to the plan, round silhouettes, slots, bones without spaces, a root bone.

## 2. Creature motion

- **Four-legged animals: write the locomotion yourself** (turn-limited steering, the drawn yaw carried by the body's
  turn, strides from measured reach windows, every step on the stride clock, planted paws). The movement component's
  crouch, capsule, friction steering and swimming, and Physics Control left on, each caused a visible fault on a wolf
  and her pups: `ue-character-locomotion` `references/animals.md`.
- **Plant feet in the world and step by distance**: a gait of fixed swing angles slides the feet. Swing on an arc to a
  predicted landing (lift first, toes curled, then reach and open flat on the slope), forced steps when a foot falls out
  of reach, settling steps on stopping or turning in place.
- **Quadrupeds trot by distance**: diagonal pairs swing in turn, the stride from the speed, each foot landing a little
  ahead of its hip; a planted paw sweeps back at the running speed, so at a run it is down for under a frame, and the
  swing carries the read (trail back, fold under, reach forward).
- **Cap the stride rate** (under ~4 Hz on a 30 fps film, ~4.5 Hz at 60) and lengthen the stride instead.
- **Two-bone IK with explicit vectors and an explicit pole**, legs kept a little bent (near straight, every cm of drop
  swings the knee tens of degrees).
- **Neckless bodies** (a muzzle skinned half to the head, half to the chest): the head takes only a few degrees of any
  turn, the chest and spine carry the rest, or the nose stretches.
- **Read the checks behind a creature's poses before blaming the animation**: a wing-room box that always touched the
  back row folded the wings every frame. Test the real wing pieces; fly in on a diagonal from the front.
- **Winged mounts against their riders**: measure the wings over their whole range against the rider's legs mesh against
  mesh; fold the hand at the wrist rather than the whole wing over the thighs.
- **A creature rising beside a structure** is measured against it every frame and moved out by the overlap.
- **Backdrop creatures stand where their whole height fits the frame** (distance >= height / tan(half vertical field)),
  three-quarter on, lit for where they stand, tracking the player only partly.

## 3. Generated characters and creatures (Meshy, Tripo)

Only where the user chose them, with the cost stated first (sourcing-and-licences.md section 6).

- **Design image first**: a T-pose for a character, limbs clear of the body (touching limbs fuse in the voxel remesh and
  can never move), fists if the game never poses fingers; side-on for a vehicle.
- **Rename the bones to the game's**, bake the 0.01 scale and the turn into mesh and bones (turning only the armature left
  the skin 90 degrees off), and name the objects (the importer names assets after them).
- **Auto-rig and text-to-motion take humanoid skeletons only**: a bird or animal needs our own rig and gaits.
- **Check weights by dominant bone** (plot the mesh side and front): weights copied from a sculpt put a heron's belly on
  its thighs and every step dragged the body. Weight legs by the mesh's own geometry.
- **Build what the model only painted**: folded wings painted on the body (build real wings, modelled spread and put in
  the bind pose by the inverse of the spread), sunglasses painted into the face (model them, paint the old texels plain).
- **Rigs without finger bones show T-pose claws**: sculpt a relaxed curl into the rest mesh.
- **Never push cloth off a generated body along its face normals** (undercuts and windings face inward and pull dents in):
  push out from the spine's line, with an outward ray to tell inside from outside.
- **Never take an accessory's orientation from a fit to the model's paint**: give it a fixed, mirrored frame.
- **Don't split glow by colour** (whole faces lit white); measure holes and openings by ray casts on the exported GLB and
  line them (a den's tunnel ended inside the bank).
- **Hair seen from behind** reads as a black ball: repaint per texel by 3D position.
- **Retarget mocap onto the generated rig** with the rest-swing step (characters-motion-and-fit.md section 2).
- **Fit hard-surface pieces** inside the plan's box, seated on z 0, exported under the names the game already loads, with
  the script-built kit as the fallback behind one switch.

## 4. Non-human enemies from scanned humans

For non-human enemies (revenants, the undead), this worked:

- Keep the scan's skeleton, clips and clothes. Take the head off above mid-neck (capped) and seat a real skull scan on the
  neck, sized from eye spacing (a width across the temples read framing hair as head), its orbits found by ray casting and
  set on the eye bones, its mandible on the Jaw bone so the clips open it, embers deep in the orbits.
- Lengthen forearms, hands, fingers and neck on the skin weights before fitting clothes (each bone stretches its own
  vertices and carries everything below it, then the edit bones move); fingers about 1.1x with the thumbs left alone,
  gentle curls, a hand that follows the forearm's line.
- Ashen skin needs desaturation, not a dark tint (tinted, bare arms read as tanned people).
- Test bone names case-blind (a skirt-tuck pass that skipped "Arm" missed "L_Forearm" and pulled wrists into the skirt),
  and print a mesh's longest edge after every deforming pass.
- Give every enemy its own movement and a pose made for waiting; enemies never appear from nothing.

## 5. Stylised looks: toon, voxel, clay, felt

The human rule still holds (humans are realistic people, preferred sources first: see sourcing-and-licences.md)
unless a game's design says otherwise. Where a
stylised cast or world is the design:

- **Big-headed figures**: the head hides a raised arm, so cheers go out to the sides; bags and props sit by the head's
  measured back; a held prop is placed from the hand every frame.
- **Voxel**: colour from an uncompressed 16x16 palette with nearest filtering (block compression turned faces magenta);
  snap voxel centres with floor (round-half-to-even merged columns of a glyph); a voxel face is a flat mask in a tight
  close-up, so frame it three-quarter, knees up; build terrain from voxels too, not a smooth heightfield.
- **Clay**: vertex colours arrive linear (never decode again); a metaball's visible surface sits inside its radius
  (0.575 of it at threshold 0.6), so measure the shrink and scale; hair blobs sampled evenly on faces, not at vertices;
  a mouth cut takes the skin with a dark-red back wall, teeth and a tongue; no per-face blush paint (it draws as a rash);
  heroes get the triangles their colour edges need; subsurface opacity around 0.5 keeps clay modelled.
- **Felt and fur**: coarser strands with a soft edge read as plush; thin shells read as plastic. A vine or tendril is
  one continuous rope sampled along its path, growing at its tip, from a visible place it comes out of.
- **Chibi or toy proportions**: check every pose against the head's size; split fused figures into parts with pivots.
- **A hood or robe** is judged as a flat silhouette and front-lit, beside another character under the same light, and the
  cloth must stay dark at the game's exposure (a pale pointed hood over a robe is a shape with an ugly real meaning).

## 6. Holograms, ghosts and see-through characters

- **A see-through copy of a mesh shows every shell inside it** (a cap disk in the neck, mouth linings, fin cards): draw
  only its front-most surface. A hidden copy writes custom depth only, and the ghost material keeps pixels within a few
  mm of that depth.
- **Then fix what the filter exposes**: open capped lofts, tuck shells that lie in one plane.
- **Afterimages**: translucency with the custom-depth copy; dithered copies read as grain and solid ones as mannequins.

## 7. Review for a creature or stylised figure

- [ ] Rendered beside the board and beside the hero, under the game's light, from the play lens.
- [ ] Weights plotted by dominant bone; every limb moves free of the body.
- [ ] Feet planted and stepping by distance; no fixed swing angles left.
- [ ] Painted-on parts rebuilt as geometry where they must move or read up close.
- [ ] Generated models: records stripped of signed links, ledgered with the provider's terms, fallback kit kept.
- [ ] Silhouette and front-lit checks for hooded or robed shapes.
