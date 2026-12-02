# Lighting, look and materials

Contents
1. Measure the look against the board
2. Light like a show
3. Characters' light
4. Exposure and grade
5. Sky, backdrops and fog
6. Fire, flames and steam
7. Materials: setup traps
8. Materials: values that read right
9. Colour traps

## 1. Measure the look against the board

"Dull and bland" and "too much white light" were measurable every time. Before tuning, measure the board's own
pixels and the take's key frames with the same four or five numbers:

- mean or median luma and p90 (one game's navy wash: median 23-30 against the board's 74-82);
- saturation (.26 against the board's .31);
- share of near-white pixels, luma over .85 and saturation under .15 (20 % against 2 %);
- channel ratios (blue twice the red against the board's 1.3).

Keep every light, fog and grade number in one function the stills can override per line (`ApplyLook`, `grade=`,
`ev=`, `mat=`), and tune on side-by-side stills of the play, title and ending views before the next take.

## 2. Light like a show

- **Low-key does not mean dark and empty.** Subjects must read at a glance; get the mood from many visible fixtures,
  signage and reflections. A dark video with colour washes on blank walls read as dull and bland.
- **A global fill is not lighting.** One unshadowed sky fill lit a whole abbey flat blue. Cut it to a breath and light
  each room from things you can see: a shadowed cone and shaft mesh per window, one warm light per candle mass, plus a
  broad unshadowed bounce with `specular_scale` 0 (an unshadowed fill with a highlight mirrors as a coloured disc).
- Practical lights should be visible: braziers, lamps, lanterns, sconces. Every fire or glow the game draws needs a mount
  in the kit (a bowl, a corbel), sized to the effect.
- Light what the outside shots look at: faces only an exterior lens sees get a light group for that shot.
- Light floating set pieces and backdrops on their own lighting channel with a soft key from the lens side, and cut their
  self-light; lit only by a room's low key, their sides went black.
- On a dark, saturated floor any architectural shadow reads as a black stain: room shells, partitions and door leaves
  cast no shadow from the key, people and props still do; a steep key keeps a hovering subject's shadow under it.
- Shadows should be lavender rather than black; keep the shadow grade near neutral.
- A light that suits a prop can blow out a character landing beside it: dim it with the character's distance.
- A night toon set needs dark values: sky light down (0.35), exposure down, practicals up, saturation moderate; a warm
  close-lit ending wants gentler saturation or it goes brown.
- Volumetric fog at default extinction washed the frame lavender; at a quarter, with a darker albedo, it keeps depth and
  still throws shafts and halos. A/B fog on stills (`vfog=0`).

## 3. Characters' light

- A warm fill behind characters who face away from the key.
- Give heroes their own lighting channel with a key and fill set for skin and cloth: real cloth albedo clipped to white
  under a hot night exposure and ignored every material change.
- A fill that tops up: a soft warm light above, about 30 degrees off the lens line, whose strength raises the light on the
  lens-facing side of the head to a target, never above it. Measure with a facing weight (a total at the head stayed
  high for a lamp behind him and left the face black).
- Keep local coloured lights off characters: a purple glow 40 cm from the hands turned one hand lavender, the other
  cream. Give a face its glow with a soft cone that stops short of the hands.
- A broad bounce beside a lamp flat-lit faces to white (red 253-254 over most of the face): put the cast on a channel the
  bounces skip. A floor lamp between the lens and a face did the same.
- Close-up lights ride the measured eyes every frame. Lights aimed at a fixed point missed a face 40 cm away in the film,
  so raising them changed nothing.
- First-person hands: their own channel and a key whose colour and strength follow the lights round the player (pulled
  half way to plain skin light). A prop leaving the hand goes back to the world's channel at once.
- Signature-coloured props (an orange box under a mint wash went olive): own channel that only the key reaches, plus a
  warm inner glow.
- A big character under overhead work lights blows out: keep those lights off it by channel.
- Find the light that does it with a per-light stills switch (`light=<name>,<scale>`), then crop the faces; a colour mask
  for skin also catches warm wallpaper.

## 4. Exposure and grade

- Manual exposure needs `AutoExposureApplyPhysicalCameraExposure = false`, or Unreal exposes for a daylight camera and a
  candle-lit room renders black. The EV then depends on the lamps' candela and distance: one candela rig (key ~60 lux,
  lamps ~20 lux close, fill ~10 lux) sat near -3 EV, a lamp-lit club needed about +0.5 to +0.9 EV. Measure the board
  first and bracket stills against it; never start from a number.
- Ease exposure over time; give close shots under stage lights their own exposure, switched at their cut (`Ev` per
  shot). Never switch a look, exposure or lighting channel inside a shot.
- Scale a local effect light by the exposure so it keeps one on-screen level across scenes (a night heat blew parked
  steam out to glowing clouds).
- Build the grade in C++ on a `UPostProcessComponent`, never a PostProcessVolume (its brush references an engine material).
  One grade may not fit both a long play lens and low lenses: switch on a cut and give shots offsets.
- Bloom kept under control; motion blur light (except fast racers).
- **No dark overlays.** A CRT barrel border, vignettes, scanlines, rounded corners, grain and title veils read as a dark film layer over
  the picture (title mean 43 to 63 without them). Get a style through light, palette and UI art.
- In a monochrome grade, design textures by luminance (planned grey values per colour, detail at several scales), and keep
  red only on marked evidence by custom stencil, with a brightness floor.

## 5. Sky, backdrops and fog

- SkyAtmosphere with a low sun and a real-time sky light. Volumetric clouds black out the frame here; a hand-shaded cloud
  mesh works: light that wraps, lavender shadows, billows at several scales, an edge lining, haze with distance.
- A cloud plane in perspective: curve it like a dome (ray / (height + 0.09)) and melt it into the horizon haze over the
  last ~8 degrees; clamping at the horizon smeared one texel row into vertical streaks.
- A painted sky is judged after the tonemapper against the board's pixels: a saturated violet emissive lost its green in
  ACES and filmed as one flat hue. Desaturate toward the texture's luminance in the material and set the gain so median
  and p90 match the board.
- Emissive reds pushed past ~0.25 x the exposure swing yellow (a rose dawn read lemon): paint skies, suns and glows as
  textures and tune their gain on the shot.
- Keep a sky texel square (stars stretched 4.4x read as falling snow; stars 2 x 2 texels at least). Fourier-resample a
  panorama across azimuth so it has no seam; thin cloud banks raggedly toward the horizon.
- A sky light captures the dome's colour: a brighter violet nebula turned all stone violet. Tint the sky light against
  the dome's average hue, and test by switching it off on stills.
- A dome that does not cover every pixel draws the engine's warning text: draw it as a full unlit sphere inside the fog
  cut-off. Set `FogCutoffDistance` short of far domes. Fog settings reach the renderer a frame late.
- A window or doorway onto "outside" as a flat glow card reads as a lit wall: put a photograph (a CC0 HDRI, cropped and
  graded) on a dome section centred on the lens that looks through, with ground at the threshold.
- Window glass: 2 % opacity with low specular, or open (5 % with specular 0.7 hazed everything behind it).
- Close every exterior to the horizon (a quay that stopped short left sky below the horizon), and hide the interior set
  while the lens is outside.

## 6. Fire, flames and steam

- Flames are translucent, never additive (additive only lightens a bright sky or robe). Camera-facing cards that also tilt
  toward a camera above them; a fixed card is a sliver from the side.
- Calibrate as final emissive: an on-screen pixel is about sRGB(ACES(emissive)) at exposure ~1, and sRGB lifts mids, so
  anything short of strongly red-heavy reads cream. Vivid orange (255, 140, 30) needs about (2.6, 0.26, 0.012); warm
  white only at the root, about (4.5, 1.6, 0.5). `ue-lighting-and-cinematics/scripts/flame_preview.py` renders the
  maths offline.
- Keep the card's top quarter empty and fade the tip before the edge; carve tongues from rising noise in the upper half;
  gentle churn at the tip, anchored root.
- Set-piece fire: a seed per card in vertex colour, cards just in front of the structure, drawn back to front, coloured by
  height (white-gold root, deep red-orange tips), slow churn.
- Keep fire inside its bowl: clamp in world space below the rim along the card's own horizontal axis, measured from the
  card's real origin (local zero transformed), not `ObjectPositionWS` (the bounds centre hid the whole fire).
- Never put flame, particles or glare between the lens and a face. Flames dissolve near a lens (vertex alpha).
- "After Motion Blur" translucency loses the depth test here: leave flames in the normal pass.
- Steam: shed with the emitter's velocity, rate proportional to speed, lit translucency with an authored lobe, an ambient
  lift from `SkyAtmosphereViewLuminance`, fade before the lens. Tune it parked and at night too: a parked emitter piles one
  glowing column.
- Smoke as soft translucent billboards: dim emissive cubes render black.

## 7. Materials: setup traps

- Build materials in Python from basic nodes (`M_Surface`, `M_Cloth`, `M_Cutout`, `M_Skin`, `M_Glow`), one instance per
  slot from `materials.json`; tune slots that look wrong in game light through an `OVERRIDES` table.
- `new_material` clears the graph but keeps properties: set every property explicitly on every build.
- Set `used_with_instanced_static_meshes` (and other usage flags) in every new material. After every material rebuild grep
  the play log for `Default Material will be used in game`; it must be zero, and the film should fail on it
  (`bad_materials`). When a tint change does nothing on screen, suspect the material.
- The material check (`ue-characters-and-assets/scripts/unreal/check_materials.py`) lists the materials from the folder, not a copied list (a copy from another game never
  compiled this game's masters, and a failed one drew the engine grid for ten takes). The commandlet has no renderer; check
  in the editor.
- Every texture parameter's default must match the sampler of the textures set at run time; a mismatch turns the material
  grey. A texture sample's default output is RGB (alpha from "A"); the mip-bias pin connects only as `"Bias"`.
- Palettes and pixel art: import uncompressed (`TC_EDITOR_ICON`), nearest, no mips; block compression turned face colours
  magenta. Then fix the sampler type.
- A missing map must mean "off" for its channel: a slot without an ARM map got default white, fully metallic, and filmed
  black (thirteen slots, every picture frame).
- "Zero" in `materials.json` must mean off, per field (an all-zero emissive rendered lit signs black; `wet_level` 0 made
  mirror puddles of garments). State each field's unset value in the brief.
- Material instances named by slot are shared by every kit: give shared slot names one spec and log `SLOT_CLASH`.
- A hidden slot still needs a project material, or it falls back to the engine default.
- Skinned-mesh materials are applied in C++ by slot name; Python assignment does not stick.

## 8. Materials: values that read right

- Fully metallic surfaces read black under spotlights and without reflections: keep Metallic about 0.2-0.6.
- Broad fill lights need `specular_scale` 0.
- **Large flat glossy surfaces go mirror-like at grazing angles** under Lumen reflections: big leaves read as a dark
  pool, and photo snow turns to glass. Floor the roughness (foliage ~0.55, snow ~0.78) and keep plants at real sizes.
- Big rock and marble masses: world-aligned triplanar mapping. Floors and decks: shade from a near-vertical normal plus
  texture detail (`M_Deck`); faintly non-planar quads under a low sun read as quilted pillows.
- Skin: subsurface per character (`subsurface`, `ss_opacity`); scale the subsurface colour by the texel's own brightness
  (a constant colour glowed peach through dark hair paint and cap pieces). Tune it down in warm low sun or arms turn
  orange; pale or undead skin gets its own tint.
- Subsurface opacity is thickness: 0.02 let a wick light glow through "black" wax; 0.07 wrapped a face flat; 0.18 made
  clay pale; 0.5 held its modelling. Black wax is opaque and glossy.
- Mannequin faces were a material problem first: per-slot gloss floors and wetness (matte fabric, skin about 0.6
  roughness), not one glossy value everywhere.
- Sun-facing signs: lower gain and matte; big letters with a dark rim (a thin light rim melts into the strokes).
- Off lamp lenses: a dark glassy tint (0.2); at night 0.5 read as white paper.
- Glass that falls back to an opaque master with a near-white glow is a white blob: dark tint and a coloured inner glow.
- Unlit emissive surfaces need a fresnel blend from core to rim, or they go flat.
- A saturated orange emissive at bloom strength tonemaps yellow: take green and blue well down (1, 0.24, 0.012).
- Check what a tint multiplies: a purple texture tinted purple read magenta.

## 9. Colour traps

- glTF vertex colours arrive linear and the `VertexColor` node reads them as they are; decoding again with pow 2.2 turned
  an orange corgi red and mauve clay magenta. Measure a mid-tone against the authored hex before trusting any decode.
- From C++, write vertex colours with `ToFColor(false)`; `ToFColor(true)` sRGB-encodes them (pink confetti filmed white).
- Skeletal imports need `vertex_color_import_option = IVCIO_REPLACE` or colours are dropped.
- Blender 4.5's glTF exporter writes an all-white COLOR_0 beside your layer: export by name
  (`export_vertex_color="NAME"`, `export_all_vertex_colors=False`) and read the GLB's COLOR accessors once.
- Bake AO per vertex, never per face corner (corner bakes drew a checkerboard inside tubes); 64+ samples, smoothed once.
- Blender review renders lie about colour (sheen at 0.6 washed a black hat grey): judge colour in the engine.
