# Environment, props, vehicles and textures

Contents
1. Start real, model the rest properly
2. Props
3. Buildings and interiors
4. Vehicles and moving set pieces
5. Terrain, ground and water
6. Skies, backdrops and views through openings
7. Signs, pictures and lettering
8. Textures made by script
9. Life and dressing for the lens

## 1. Start real, model the rest properly

- Use CC0 scans wherever they exist: ambientCG and Poly Haven surfaces, Poly Haven models and HDRIs. A short deadline is
  no reason to build from code-made boxes and ellipsoids: they read as low effort at once.
- Model the rest in Blender at real sizes, with bevels, wear and baked AO. Leave bevels off far set pieces (1 cm bevels
  at distance become sub-pixel strips that sparkle).
- Decimate scans to budget (a 1-2M-triangle tree halves the frame rate), and scale Poly Haven props to the set (they
  come in big: a watering can was 1.7 m).
- Give heroes the triangles their colour edges need (26k zig-zagged at 1.5 cm; 56k did not).
- Grid long faces that carry a vertex bake (~1 m cells): a 30 m wall of four corners showed two tones split along its
  diagonal as a light swept it.
- A figure or prop that must move is built in parts with pivots in the kit data; a fused, voxel-remeshed piece cannot
  be animated.

## 2. Props

- **Stand every prop on the real top of what it stands on**, read from the mesh or a height grid of the drawn ground,
  never z 0 or the plan height (props at z 0 sat half a centimetre inside scanned planks and shimmered along their base).
- **Place each prop from what it belongs to**: a cup toward its guest's chair inside the table top less its own radius,
  a lamp on its parapet's centre line, furniture at half its measured depth plus ~6 cm for the skirting, a bench by its
  model's long axis read from its bounds.
- **Audit every pair of props at build**: circles, oriented boxes and rope segments for every footprint, failing on any
  overlap past 2-3 cm (it found ropes through bins and benches in columns at once).
- **Poly Haven traps:** picture frames carry a cover glass and a dark panel a fraction of a millimetre in front of the
  canvas (black rectangles and z-fighting); a deep frame hung like a shallow one puts its canvas inside the wall; the
  importer renames slots (`PH_<name>_<n>`), so a name test for "glass" never matches. Probe each slot's plane and depth.
- **A prop the game hides must still get a project material** (a hidden flame slot fell back to the engine grid).
- **Every fire, glow or effect the game draws from an anchor needs its mount in the kit** (a bowl and corbel under a
  brazier fire), sized to the effect.
- **Loose papers are a stack**: each sheet rests on what is under it, curls only where free, and heavy things rest on
  the stack's top. Things lying on a rug sit on its top.
- **Clue props are rendered from the play lens and read** before they are called placed (a pocket watch lay face down
  for eight takes).
- **Glass that falls back to an opaque master reads as a white blob**: give it a dark tint and a coloured inner glow.

## 3. Buildings and interiors

- **Every face a lens can see is solid from that side.** Stairs are blocks with risers, sides and rock under them, never
  paper treads; a raised slab has sides down to its floor; underground routes have backing behind every face; tunnels
  are ray-cast bay by bay before dressing.
- **A wall with openings is one closed slab on a shared grid**, not abutting boxes (every join became a sparkling groove).
- **Run walls a few cm past their corners**, behind the wall they meet; a corner where two walls meet exactly leaves a
  crack that jitter opens and shuts.
- **Build frames edge to edge** (rails between stiles, mullions between rails), sit casings 2 cm into their openings,
  sills and reveals never in one plane, doorway floors 8 mm up or dropped.
- **Backing boxes stay 5-10 mm behind** the faces they back; push apart different parts that share a plane (1.5 mm).
- **Doors in thick walls** hinge on the wall's outer face so the leaf clears the reveal at any angle; sliding doors run
  in a pocket behind the wall's face with slotted reveals; gaps between leaves get door stops behind them.
- **A doorway or window onto "outside" needs a world**: a lit room beyond, or a photograph mapped on a dome section
  centred on the lens that looks through it, with ground at the threshold. A glow card reads as a lit wall; an open
  gate onto a dark box reads as a void.
- **An exterior set must not see the interior set** built beside it; close every exterior to the horizon.
- **Repeated bars, rails and balusters** are drawn in a texture on one masked panel (opacity = coverage / max(|N.V|,
  0.15)), and walkways are one deck mesh with the planks in the texture, never hundreds of separate pieces with gaps.
- **Thin details sized for their distance**: neon tubes, wires and rails at least 2 px wide where the lens sees them.
- **Wall dressing goes where the facade's own layout leaves a clear patch**, sized to the pier and floor it hangs on, and
  is checked against the real facade triangles; a banner hangs on its rod and its free swing is measured at build.
- **Run `scripts/blender/check_overlap.py`, `check_floating.py` and `probe_normals.py` on every kit**: shell, props, buildings and dressing.

## 4. Vehicles and moving set pieces

- **Build a car from its three views**, not by sliding one cross-section along it: real dimensions per body (wheelbase,
  overhangs, tyre size, windscreen rake, belt, roof and bonnet heights) as the intersection of a filleted side elevation,
  plan and section; every hard edge bevelled; arches, windows, lamps and plate recesses cut in with a dark floor and the
  glass 1 cm inside. Put axles, tyre radius and lamp heights in the plan.
- **Look at every vehicle from all six sides** when it is built: a sign flipped in a bevel test carved a shuttle's hull
  into a wedge, unseen until it flew away from the lens.
- **A vehicle that departs is built to depart**: struts and doors as separate meshes, detail on the tail, belly and far
  side, riders carried rigidly by its transform.
- **Moving parts are moved, never revealed by a sliding mask**, and their decoration is tested in every pose they take
  (gate leaves, ribs on a bridge, turning trays lifted clear of their neighbours).
- **Nested pieces turn only as far as their real play allows.**
- **A broken structure keeps its standing halves**: cut out only what lies under the gap and close the cut with rough
  masonry; look at a bridge from below.
- **Generated vehicles (Meshy)**: classify smart-topology islands by position (wheels, steering, cranks), level the model
  on its own contacts, scale it to a real wheelbase, measure grips, seat and pedals into the plan, and render the groups
  coloured before export.

## 5. Terrain, ground and water

- **The rules and the drawing share one height function**, and the walkable surface is built exactly on it (no lift, no
  crown): a road 5 cm up with a 6 cm crown sank every foot and wheel 10 cm.
- **Give the game a height grid of the drawn ground** (`scripts/make_ground_grid.py`: rasterised from the GLBs, finer near the
  route, self-checked against the triangles, refusing a face-down ground face and a grid older than the kit). Never place
  dressing by physics traces: imported terrain often has no cooked collision, and every trace silently misses.
- **Land made from the nearest route point grows walls** where zones with opposite profiles meet: slope-limit and blur
  the far field, keep the corridor exact, ease the land into the sea before the box ends.
- **Far ridges are rounded hills** that taper into the ground, never curtains ending in a vertical cut.
- **Level pads** under buildings and flat things (blankets, plinths); seat buildings by their corners.
- **Clip a ribbon at the line**, never drop whole quads (stair steps at every junction); run roads and kerbs on under the
  next street.
- **Rock in the height function, sand only in flat beds**: a colour rule keyed to one line painted a draining shore as dunes.
- **Water and glass beds stay matte** (roughness ~0.62, specular ~0.18): a glassy bed under a low moon drew a white disc.
- **Effects emit only on the surface that makes them** (dust on grass hung in the air).

## 6. Skies, backdrops and views through openings

- SkyAtmosphere, a sky light, and hand-made sky meshes where engine features fail: a cloud mesh that wraps light,
  lavender shadows, billows at several scales, an edge lining and haze with distance.
- **A sky dome's texture is written in the dome's own UV convention** (a dome packing rows toward the horizon sampled a
  plain equirect and showed a flat grey band); keep texels square; Fourier-resample panoramas across azimuth.
- **Paint skies, suns and glows as textures** and tune their gain on the shot: saturated emissive reds swing yellow in the
  tonemapper.
- **Backdrops stand where the playing lenses see them** (check elevation against the nearest wall top) and are lit for
  where they stand, on their own lighting channel with a soft key from the lens side.
- **A cloud line climbs with the course** under the lowest nearby top, and surfaces fade into the cloud's colour above it.

## 7. Signs, pictures and lettering

- **Map every picture and sign once with explicit UVs** (Blender's UV origin is the image's bottom left: the top gets
  v = 1). Box-projected lettering repeated four times; a default metre UV repeated a window view upside down.
- **Decide a UV flip from a still, one axis at a time** (upside-down is not rotated 180 degrees).
- **Size a sign to read from the lens that shows it**, at the texture's own proportions, with a frame and its own light.
- **Sun-facing signs get a lower gain and a matte finish; big letters get a dark rim.**
- **Lettering never lies in its backing plate's plane**, and letters hang under a shallow truss on rods, not in front of
  a deep one.
- **Text in textures uses the project's own fonts.**

## 8. Textures made by script

- **Paint in 3D**: the painter reads a dump of the mesh (triangles, UVs, rest positions, labels), so every texel knows
  where it is and patterns stay continuous across UV seams.
- **Tile by whole periods**, fill the texture's height (`N // rows` left a sliver course), and search the tile size and
  phase so mortar lines never sit on a geometry edge.
- **Plan values by luminance** when the grade is monochrome or dark (a red rug with ivory rosettes read as white stars).
- **Detail at several scales**: a single noise scale reads as flat paint or as glitter.
- **Palettes and pixel art are uncompressed with nearest filtering**; minified pixel art blends to the filtered sampler.
- **Bleed colour into unused texels**, or mipmaps draw seams and white fringes.
- **Export every generated texture as a file** and keep its script.

## 9. Life and dressing for the lens

- **Empty scenes read as fake**: cloth that ripples, drifting particles, flocks, lanterns, crowds of posed Rocketbox
  avatars facing the action, small background animals with their own loops, a foreground layer.
- **Practical lights are visible fixtures** (braziers, lamps, signage), each on a mount.
- **Dress the walls the lens looks at**: render the dressed set from the play lens before importing. A dressing pass
  against the walls a high lens looks over never showed.
- **Test every new piece against the title and cinematic lenses**: dressing behind a title subject hid the stencil; a
  knot 2 m in front of an ending lens filled it.
- **Re-measure everything placed when the room changes**: positions written for an old layout float or collide.
- **A side-on or diorama game still reads as 3D**: a receding ground plane, a foreground layer, real shadows, water you
  can see into, and life in it.
