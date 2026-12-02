# Kits, the asset brief and GLB export

Contents
1. One source of truth: the plan and the kit data
2. The asset brief
3. Splitting work into kits
4. Blender scripting traps
5. GLB export rules
6. Validate every GLB before import
7. materials.json and engine materials
8. Review renders
9. Into Unreal

## 1. One source of truth: the plan and the kit data

- `Tools/plan.py` holds every number: routes, arenas, placements with world transforms, sizes of vehicles,
  characters and props, the cast and timings. It writes `Docs/plan.json` for the asset builders and `<P>PlanData.h`
  for C++, so art and code can never disagree. The plan also writes every footprint for
  `scripts/check_footprints.py`, which fails on overlaps and `--draw`s a top view to check.
- `Tools/kitdata.py` (`scripts/kitdata.py` does it for any kit) turns each kit's `anchors.json` and `clips.json` into `<P>KitData.h`: bone names, sockets, grips,
  hand poses, hit capsules, wheel centres, gait timings. The game reads no loose data files.
- A kit rebuild must regenerate its headers, and the build must refuse stale ones (`kitdata.py --check`): two candles
  moved in a kit, the header did not follow, and their flames burned in mid-air.
- Every kit has a contract (names, bones, sockets, clips, slots, json schema), so two kits can stand in for each other
  behind one switch. Kit data carries gameplay too (reach, grab points, capsules): a swap needs the win modes rerun.
- Kit data the C++ reads by path ships in `Content/Data`, and the packager refuses a stale copy.
- Measured facts go into the kit data from the mesh, never typed by hand: a held prop's grip band, a head's ellipsoid,
  a torso's sections, a frame's depth and canvas plane, a table's real top.

## 2. The asset brief

`Docs/AssetBrief.md` (copy the newest game's) is the rulebook every builder follows:

- the licence rule;
- folders: write only inside your own kit (`RawAssets/generated/<kit>/{glb,tex}/` plus `materials.json`);
- frames and units: the plan in metres, +X forward; Blender at (x, -y, z); Unreal = plan x 100. The glTF import turns
  Blender's y back, so flip y only once (a second flip mirrored every code-placed thing against the meshes);
- the GLB export rules (section 5);
- the `materials.json` format, with each field's unset value stated (section 7);
- triangle budgets (about 60k per hero object, 5k per small prop, textures 2k) and LOD expectations;
- review renders (section 8), under the game's own key and fill colours.

## 3. Splitting work into kits

- Kits: characters, animals, vehicle, world shell or terrain, props and ruins, set pieces, environment, UI, audio.
- Brief each builder with the brief, its kit folder, exactly what to deliver, and an order to render its pieces and
  look at them before reporting.
- Builders never run Unreal and never touch `Source/` or another kit's folder.
- The lead accepts nothing on a report: open the key render, list numbered faults against the board, send a second pass.
- Builders keep `Docs/handoff/<package>.md` so a dropped session resumes from disk; before re-briefing, check what is
  already there.

## 4. Blender scripting traps

- **Give every open patch an explicit facing.** `recalc_face_normals` guesses on open discs, annuli, strips and roof
  slopes: whole courts, bridges, a lane, lane lines and a museum's roof came out facing down and were invisible from
  above. Pass `want=`, keep strips' own normals, and make the builder turn any floor-material face that points down.
- **Weight new vertices inside bmesh**, through the deform layer, before writing the mesh. Weighting "the last N
  indices" after `to_mesh` missed some, which stayed at rest when the head bowed and tore into a fin.
- **Seed generators with crc32**, never Python's `hash(str)`, which changes every run.
- **A helper that takes a centre and a base height must read only the centre's x and y**; a builder that shapes a unit
  cube must add the piece's own x and y (four obelisk shafts were built stacked at the origin while their caps went to
  the anchors). Probe a kit for geometry where none belongs (`scripts/blender/probe_box.py -- x0 y0 z0 x1 y1 z1 <glbs>`).
- **A BOX rigid-body shape is centred on the object's origin**: set each passive box's origin to its geometry; centre
  copies on the mesh data's own bounds, not world bounds.
- **A smoothstep must handle a falling edge** (`Smooth(A, B, x)` with A > B turned into a hard step).
- **Tiling textures take whole periods** (`sin(2*pi*k*v + 2*pi*m*u)`), or every repeat draws a seam.
- **Scripted edits:** assert a replace matched exactly once, never open a file for writing before the new text is
  checked, diff every block replacement for lines it removed, and never append `# note` mid-line (it swallows the rest).
- **Blender review sheen washes dark colours** (a black hat rendered pale): keep review sheen low and judge colour in
  the engine.

## 5. GLB export rules

- **UVs:** every piece joined to a body takes the body's UV layer name first (`UVChannel_1`, not bmesh's `UVMap`), or
  its UVs export as TEXCOORD_1 and Unreal draws them at (0,0): invisible hair cards, flat costumes, a mane that never
  showed.
- **Vertex colours:** Blender 4.5 writes an all-white COLOR_0 beside your layer with `export_vertex_color="ACTIVE"`.
  Export by name (`export_vertex_color="NAME"`, `export_vertex_color_name="Col"`, `export_all_vertex_colors=False`).
  glTF colours arrive linear: never decode them again in the material.
- **AO:** bake into vertex colour per vertex, never per face corner (corner bakes drew a checkerboard inside tubes),
  with 64+ samples, smoothed once.
- **FBX sources:** clear `animation_data` on the armature and mesh and delete every action right after importing a
  Rocketbox FBX; its one-frame take keyed the 0.01 scale and the exported body came out a 4 mm point.
- **Pivots:** export each piece at its origin. A review layout that shifted pieces after export left 51-60 m node offsets
  in the GLBs and the scones were never drawn.
- **Names:** two kits must not share a mesh name; load parts by their kit path. Name objects as the importer will name
  assets (every Meshy mesh came in as "char1").
- **Renamed outputs** leave the old GLBs beside the new ones: move stale outputs aside after any rebuild that renames.
- **Every generated file is reproducible** from its script; review renders and `.blend` working scenes are intermediates
  (leading underscore or a `review/` folder), not shipped sources.

## 6. Validate every GLB before import

Parse the GLB, never trust the scene in Blender. Fail on:

- a constant or missing TEXCOORD_0, or any TEXCOORD_1;
- COLOR_0 that is all white when the kit bakes colours (read min and max);
- POSITION min and max that do not match the plan's size, or a root scale that is not 1;
- any mesh node moved off its pivot (`scripts/glbcheck.py`);
- joint names with spaces, slot names without the kit prefix;
- a missing clip or a wrong clip length; face bones missing from the skin;
- the longest edge after a deforming pass (a spike means a pass went wrong).

## 7. materials.json and engine materials

- One instance per slot, `MI_<slot>`, from every kit's `materials.json`, on a few masters built in Python from basic
  nodes (`M_Surface`, `M_Cloth`, `M_Cutout`, `M_Skin`, `M_Glow`, and special ones such as `M_Deck`, `M_SurfaceFade`).
- **"Zero" must mean "off", checked per field**: an all-zero emissive rendered lit signs black, a `wet_level` of 0 made
  garments mirror puddles. State each field's unset value in the brief.
- **A missing map means "off" for its channel**: a slot without an ARM map got default white, fully metallic, and filmed
  black (thirteen slots).
- **Shared slot names are one spec**: instances are named by slot and shared by every kit, so two kits disagreeing about
  `Stone` silently replace each other. Log `SLOT_CLASH`.
- **Import textures with the right compression**: colour, normal (GL or DX), masks; palettes and pixel art uncompressed
  with nearest filtering; scans on a realistic game with the default filter (a framework forked from a retro game
  imported every texture with `TF_NEAREST`). Every texture parameter's default matches the sampler of what is set at run
  time, or the material goes grey.
- **Usage flags in every new material** (`used_with_instanced_static_meshes`, skeletal), and set every property
  explicitly each build (`new_material` keeps old properties).
- **Check materials compile in the editor**, listing them from `/Game/Materials` (a copied list checked nothing), and fail
  on `Default Material will be used in game` in the log.
- **Tune in game light through an `OVERRIDES` table** (gain, tint, normal strength, subsurface, roughness floor), not by
  editing textures blind. Values that read right are in `ue-visual-quality` (lighting and materials).
- **Skinned-mesh materials are applied in C++ by slot name**; Python assignment does not stick.

## 8. Review renders

- Cycles at a small size, stand-in materials built from the same table that writes `materials.json`, under the game's
  key and fill colours.
- Sheets per kit: every piece from the front and three-quarter, from the lens the game uses, and from behind and below
  where the game ever shows those sides.
- Characters: face, expressions, hands, the standing figure, every clip, and the character in place (seated, holding,
  in its vehicle). A lit close portrait for every face; a flat silhouette and a front-lit render for hooded or robed
  figures; hair from directly above with the body hidden.
- Render with every part shown: review renders that hid parts hid a jacket panel that rose into a flap on every reach.
- Look at them before reporting, then compare with the board side by side.

## 9. Into Unreal

- `build_assets.py` (a shipped game's whole one is in `scripts/unreal/reference/`) runs in stages (`textures,materials,kits,chars,audio,ui`): import textures with the right
  compression, author masters, build instances from every kit's `materials.json`, import static and skeletal meshes,
  then animations.
- After a character import, count the AnimSequences and fail on zero or on a missing clip. A re-import onto an
  existing folder silently lost clips twice: move the folder's `.uasset` files aside in a shell step before Unreal
  starts, then import clean.
- Imported skeletal meshes get automatic LODs: force LOD 0 on code-posed characters (the lips vanished at 4 m).
- Complex collision for big pieces the game traces against; but never depend on physics traces for set dressing (use a
  height grid of the drawn ground).
- Stage new pieces in stills from the play, title and cinematic lenses before the next take.
