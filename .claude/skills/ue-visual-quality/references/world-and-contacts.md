# World, set dressing and contacts

Contents
1. Assets that read premium
2. Kit review before import
3. Solid from every side, facing the right way
4. Overlap audits: nothing inside anything
5. Floating and sinking: the ground the camera sees
6. The drawn set must match the rules' shapes
7. Dress for the lens, and fill the world
8. Coordinate and data traps

## 1. Assets that read premium

- Never build the world from code-made boxes and ellipsoids, even on a short deadline: they read as low effort. Use CC0 scans wherever they exist (ambientCG and Poly Haven materials, Poly Haven models and HDRIs, Kenney for
  simple props), and model the rest in Blender at real sizes with bevels, wear and baked AO. If the time box cannot hold
  that, say so and take the time.
- Budgets: about 60k triangles per hero object, 5k per small prop, textures 2k at most; static scans drawn as Nanite
  are exempt from the triangle cap, skinned and moving meshes keep it. Without Nanite, decimate Poly Haven trees (1-2M
  triangles halved the frame rate). Poly Haven props are big at set scale (a can was 1.7 m): scale them.
- Heroes get the triangles their colour edges need (26k zig-zagged at 1.5 cm; 56k did not).
- Vehicles from real dimensions and three views (side, plan, section) intersected, edges bevelled, arches, windows and
  lamps cut in with a dark floor. Lofting one cross-section along the length looked "weird".
- A figure of one fused mesh cannot be animated: split it into parts with pivots in the kit data.
- A vehicle that departs must be built to depart: struts and doors as separate meshes, and detail on the tail, belly and
  far side.
- Long faces that carry a vertex bake are gridded (~1 m), or two long triangles show two tones as a light sweeps them.
- Tiling textures: every wobble term takes whole periods over the tile, or each repeat draws a seam.
- Painted pictures and signs get explicit UVs (Blender's UV origin is the image's bottom left); map lettering on its own
  quad; size a sign to read from the lens that shows it. Decide a UV flip from a still, one axis at a time.
- Seed generators with crc32, not Python's `hash(str)`, so images reproduce.

## 2. Kit review before import

Agents render their pieces in Blender and look at them before reporting; the lead opens the key renders and lists
numbered faults against the board. Accept nothing on a report alone. Then run, on every kit (the scripts are in
`ue-characters-and-assets/scripts/`):

- `blender/check_overlap.py` (z-fighting; see [flicker.md](flicker.md) section 1);
- `blender/check_floating.py` (parts linked by touching triangles must reach the ground or their wall: it found a floating canopy,
  tea hovering in its tank, towels with gaps, fruit over a bowl);
- `blender/probe_normals.py` (mean normal per material slot: floors face up; closed pieces not inside out);
- GLB parsing: POSITION min and max, root scale, a non-constant TEXCOORD_0, no TEXCOORD_1, COLOR accessors, mesh nodes at
  their pivots (`glbcheck.py`: a review layout once shifted pieces 51-60 m);
- a render from the play lens, from behind and below, and with every part shown.

## 3. Solid from every side, facing the right way

- Modular interior kit walls dress only one face (+X in one sci-fi kit): turn them for exterior facades and check one
  still first, or the buildings read as inside-out cages.
- Stairs are blocks with risers, sides and rock under them, never paper treads with risers wound away from the camera.
- Raised slabs have sides down to the floor they stand on. Things stand up on a hinge or grow on top of the floor, never
  slide up through it.
- Underground routes and tunnels: solid backing behind every face; ray-cast a tunnel's cross-section bay by bay and film
  the descent looking up (kit floors are one-sided and seams showed lit stone beyond).
- Every flat patch gets an explicit facing. Blender's `recalc_face_normals` guesses on open discs, annuli and strips: whole
  courts, bridges, a lane and a roof came out facing down and were invisible from above. Pass `want=`, keep strips' own
  normals (`merge(keep_normals=True)`), and make the ground grid builder fail on any face-down ground face.
- Procedural meshes: wind every face from its normal with one helper (`SolidQuad`, `GFlipWinding`). P2U mirrors y, so a
  plan-space counter-clockwise quad is a back face in Unreal. Look at the first still from above.
- A broken bridge keeps its standing halves; close cuts with rough masonry; look at a bridge from below.
- Doors in thick walls hinge on the wall's outer face so the leaf clears the reveal at any angle.
- A doorway or gate onto a dark box reads as a void: build the space behind it.
- An exterior set built beside the interior must not see it; close every exterior to the horizon.
- Terrain: land taken from the nearest route point grows vertical walls where zones meet; slope-limit and blur the far
  field. Far ridges are rounded hills that taper into the ground, never curtains ending in a cut.
- Branch routes need a mouth computed from both routes, or walls stand on the main road.

## 4. Overlap audits: nothing inside anything

Every "merging" fault seen on film passed some check. Each audit below found faults the eye and the old checks missed.

- **Props against props**: an audit at world build of every pair of fitted shapes (circles, oriented boxes, rope segments)
  interpenetrating by more than 2-3 cm (`-sfpropaudit`; the plan writes every footprint for
  `ue-characters-and-assets/scripts/check_footprints.py`). It found ropes through bins and
  benches in columns at once.
- **Dressing against walls and posts**: in plan space by separating axes (`check_footprints.py`, with designed joints allowed per
  group pair: 75 on the old layout, 0 after). Columns beside a parapet stand on their own pedestals beyond the wall; end posts are decided in the plan once.
- **Wall dressing against the real facade**: place each piece as the game does and test it on the real triangles
  (`blender/check_overlap.py --placed`, plus clearance from the drivable edge). Moving banners to "the right houses" still left 60 of 61 overlapping. Hang dressing only where the
  builder's own facade layout leaves a clear patch.
- **Moving pieces in every pose they take**: a turning piece in a grid sweeps its corners past its cell (lift, turn, set
  down; `tray_overlap`); a gate leaf's swing in 10 degree steps against what stands beside it; a banner's free swing about
  its rod measured at build time.
- **Nested pieces** turn only as far as their real play allows (2.6 degrees, not 7).
- **Characters against the set in 3D**: protruding parts (ears, tails, held toys) against a 3D signed distance of the built
  set, not a 2D circle (`part_in_set`, `hero_in_set`).
- **Characters against each other**: rectangles by separating axes, never rows of circles (box corners stood 0.4 m outside
  the circles, and the check sharing those circles reported 0-1 cm).
- **Placement by coordinates typed by hand runs into things**: a pot inside a bucket, a dispenser in a wall. Place each
  piece from the thing it belongs to (a cup toward its guest's chair, inside the table top less its radius).
- Furniture stands at half its measured depth plus ~6 cm from the wall for the skirting; read a model's long axis from its
  bounds before placing it.
- Fit a wall ornament to the panel the mouldings really leave (read the profiles from the builder).
- Re-measure every placed thing when the room changes; positions written for the old room float or collide.

## 5. Floating and sinking: the ground the camera sees

- **Never stand set dressing on physics traces.** Imported terrain often has no cooked collision: 1,196 of 1,196 traces
  missed and everything sat at a fallback height (bushes floating, trees sunk). Use a height grid rasterised from the
  drawn ground meshes (`ue-characters-and-assets/scripts/make_ground_grid.py`: 1 m everywhere, 0.25 m tiles near the street, self-checked against the
  triangles, `--check` refusing a grid older than the kit), shipped in `Content/Data`.
- Seat each piece on the lowest ground under its footprint (from the mesh bounds); step it away from walls and steep banks;
  refuse spots that would bury a fifth of it. Tilt flat things (blankets) to the plane fitted under their corners, or give
  the terrain a level pad under them.
- Audit every ground-standing mesh at build (`dressing_floating`: 83 to 0 of 822).
- Build the walkable surface exactly on the height the rules use (no lift, no crown), or the rules use the same formula.
- Stand every prop on the real top of the surface under it (placed at z 0, props sat 0.35-0.5 cm inside scanned planks).
- Ray-cast table tops under each item (consoles 0.823 against a guessed 0.86). Imported furniture often has no trace
  collision either: a downward trace misses the table and the prop drops to the floor (78 cm down in one game). Measure
  each support's top in Blender (a ray-cast on the mesh) and keep the heights with the asset (its plan row's Notes).
- Never place a prop at nearly its support's height: a book 0.1 mm off its shelf z-fights and strobes. Seat it on the
  measured top plus 0.5-1 mm, or clearly into a cloth or a cushion.
- Loose sheets are a stack in world space: each rests on what is under it, curls only where free.
- A height grid stands things on surfaces the camera may not draw: a face-down ground mesh put pots 15 cm in the air; the
  "detached band" under them was their shadow on the real ground.
- Seat buildings by their four corners and skip lots that fall too far across.
- Effects emit only on the surface that makes them (sandy dust on a grass lane hung in the air).

## 6. The drawn set must match the rules' shapes

- Everything standing on the ground is a solid in the plan (signs, crates, yard dressing, barrier posts), so route checks
  cover it; a route once ran through a sign's posts.
- Decoration the rules never see must not cross the route (a balcony rail across a crate climb; a parapet drawn solid
  across the rules' opening). Test the bot's per-frame path against drawn-only triangles
  (`ue-characters-and-assets/scripts/check_path_clear.py --box`).
- Measure the hero's real path against the drawn set (`check_path_clear.py --sphere` for a ball): wall runs cut from the whole
  path's mitre, no degenerate corners.
- Things hung over a street clear the tallest vehicle and the lens.
- A prop the rules shrink shrinks on screen: split it into what stays and what is knocked away.
- A rule that sends every character to "in front of the object" stacks them: give later arrivals their own spot.
- Model the check's solids from the kit builder's own formulas, not conservative boxes that report contacts nobody sees.

## 7. Dress for the lens, and fill the world

- Empty scenes read as fake. Add life: cloth that ripples, drifting particles, flocks, lanterns, crowds facing the action,
  small background animals with their own loops, a foreground layer.
- Dress the walls the lens looks at: furniture against walls the play lens looks over never showed. Render the dressed set
  from the play lens in Blender before importing; test new pieces against the title and cinematic lenses (dressing behind
  a title subject hid the stencil; a knot 2 m in front of the ending lens filled it).
- Place tall dressing by projecting it through every play focus; keep trees off a backdrop moon's bearing.
- Give every face a lens can see some dressing (windowless house sides read as dark blocks).
- A side-on game must still read as 3D (see camera file); water translucent so what swims under it shows.
- Repeats along a route are spaced for its speed (see flicker file).
- Signs read from the racing line (see materials file); strings of lanterns stay out of the line to the lettering.
- A backdrop creature stands where its whole height fits in the frame (distance >= height / tan(half vertical field)).
- Props and weed in a narrow channel dither out by camera distance so they do not fill the frame.

## 8. Coordinate and data traps

- Unreal = plan x 100 when kits are built in Blender at (x, -y, z); the glTF import turns y back, so flip only once. Check
  one code-placed marker against a mesh landmark in the first stills.
- A target written in plan metres beside Unreal centimetres aims at the world origin.
- A helper that takes a 3D centre and a separate base height must read only the centre's x and y.
- Per-instance data lives with the instance (a parallel array filled where each instance is made), never a fixed table
  indexed by a list other code appends to.
- A kit rebuild must regenerate the headers made from it (`ue-characters-and-assets/scripts/kitdata.py --check` fails the build on a stale header: two
  candle flames once hung in mid-air).
- Renamed outputs leave the old GLBs and assets beside the new ones; a game that places every mesh in a folder draws both.
- Two kits must not share a mesh name; load a part by its kit's path; fail the build on duplicates.
- Kit data the C++ reads by path must ship in `Content/Data`.
- A scripted block edit can delete lines (a gateway rebuild removed the towers): diff every scripted replacement, assert the
  match count is exactly one, and never open a file for writing before the new text is checked.
