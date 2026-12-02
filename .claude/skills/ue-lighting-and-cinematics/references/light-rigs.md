# Light rigs by scene type

Starting points that held up on film. Tune each one against the board's measured pixels
(exposure-grade-and-atmosphere.md), and always on the real exposure step.

The target each look must reach (palette, saturation, rim:fill, darks and the check arguments) for golden hour /
backlit, neon in rain and night under neon is in [looks.md](looks.md); judge against it before tuning numbers here.

Contents
1. Rules for every rig
2. Low-sun exterior (day, golden hour); 2b. Hard noon sun and shadow quality
3. Dusk exterior; 3b. Time of day changing in a shot; 3c. Streetlights that switch on
4. Moonlit night exterior
5. Interiors lit by practicals (candles, lamps, windows)
6. Neon, sci-fi and stations; 6b. Wet roads, rain and reflections at night (fallback without Lumen or ray tracing); 6c. Water and
   reflections with Lumen and hardware ray tracing
7. Cockpits and first-person views
8. Iso, top-down and diorama sets
9. Toon and stylised night sets
10. Underground, crypts and tunnels
11. Set pieces and exteriors only one shot sees

## 1. Rules for every rig

- **Sources you can see**: every light belongs to a fixture, window, sky or fire in the frame or just off it.
- **Practicals first, key second, bounce third, sky light last** (a breath of it, not the main light).
- **Bounce lights are broad, unshadowed and `specular_scale` 0**: an unshadowed fill with a highlight mirrors in a wet
  floor as a coloured disc at the player's feet, through walls.
- **Keep lights off what they belong to**: a bulb never lights its own shade, a lantern never lights its own posts, a
  heat aura never sits in the body it decorates.
- **Keep washes 1.6 m from any deck or water surface** (fill lights 0.4 m over water burned white discs).
- **Know each light's lux at the subject**: a 480 cd spot hidden in a podium put 300-650 lux on a character lit by
  ~15 lux of stage spots, and every stage-light change did nothing.
- **Shadows lavender, never black**; keep the shadow grade near neutral.
- **Lighting channels**: characters, cockpits, signature props and backdrops each get the lights meant for them.

- **Lights, sky lights and fog spawned in C++ are `SetMobility(Movable)` before `RegisterComponent`**: otherwise
  `SetIntensity`/`SetTemperature` after registering are silently ignored (a sun that had to set in a power cut stayed
  at full through three tuning rounds; a sky light override changed nothing until it was Movable).
- **Test a light by switching it off** on stills (`light=<name>,0`) and check the switch really reaches it (a stills key
  never reached a lamp that other code set every frame).

## 2. Low-sun exterior (day, golden hour)

- **Target look:** golden hour / backlit in [looks.md](looks.md) §2 (rim:fill 3 stops, warm/cool split).
- SkyAtmosphere with a **low sun**, a real-time sky light, manual exposure eased over time.
- **A warm fill behind characters** when they face away from the sun.
- **Skin subsurface tuned down in warm low sun**, or arms turn orange.
- **Sun-facing signs** get a lower gain and a matte finish, big letters a dark rim.
- **No screen-space reflections on big glossy dry floors**: one honed roughness (~0.45), `ScreenSpaceReflectionIntensity` 0.
  A wet scene is the exception (§6b): SSR on, but still one roughness per surface.
- **Numbers that held (a city stage, manual exposure):** sunrise at el 6: sun 8 lux 3500 K, sky light 1.2 tinted
  (.86, .80, 1), EV +1.3, AO .9 (the car drives in building shade; SSAO is its contact). The first guess, sky 2.2 at
  +1 EV, measured median 110-125 and a lavender wash. Golden hour at el 9, backlit: sun 9 lux 3100 K, sky 2.0 tinted
  (.76, .80, 1), EV +1.3.
- **A long low-sun shadow must fit the cascades**: a 3 m pole throws 28.5 m at 6 deg; shadow distance 160 m, 3 cascades,
  distribution exponent 2.2, `ContactShadowLength` .08.
- **A backlit vehicle**: the car on its own channel, a rim spot on the sun side aimed back at it (700 cd, 2900 K, moved
  with the car each tick), and a warm unshadowed fill behind it at ~18 cd with specular 0 (60 cd blew the car's back
  face out). The shadow side should still measure above the night band (median 30+).
- **Lens flare needs a hot pixel above its threshold in frame**: bloom .7 threshold 1.0, `LensFlareIntensity` .9,
  threshold 4, warm tint, bokeh 3, fog `DirectionalInscatteringExponent` 10 for the glow round the sun. With the sun
  disc out of frame the flare is only a small ghost; frame the sun (or a lamp) in the shot that is meant to flare.
- **Fast vehicles**: motion blur at a half-turn shutter (amount 0.5, max 5 %) hides deck patterns that move a period a frame.
- **Don't cut to a close-up of a moving vehicle under a low sun**: a pole's shadow can cover a face for one frame.
- Cloud seas as hand-shaded meshes (volumetric clouds black out the frame here): light that wraps, lavender shadows,
  billows at several scales, an edge lining, haze with distance.

## 2b. Hard noon sun and shadow quality

Tested at a sun elevation of 68 deg (the car always sat on its shadow, no seams seen):
- Sun 6.5 lux 5900 K, sky light 1.1 (.93, .93, 1), EV 0, bloom .25 threshold 1.2, AO .65; shadows still lavender.
- **Cascades**: `r.Shadow.CSM.MaxCascades` 4 (the ini had 3), 4 cascades, a shadow distance that covers the widest lens
  (120 m kept a 28 m crane inside), `CascadeDistributionExponent` 2.8 (texels near the lens), `CascadeTransitionFraction`
  .35 (a dithered blend: no seam line across the road).
- **No detached shadows**: `ShadowBias` .2 and `ShadowSlopeBias` .2, plus contact shadows (`r.ContactShadows` 1,
  `ContactShadowLength` .08) to close the gap under the body; a high bias floats the shadow off the wheels.
- Judge contact on a still where the car is in sun (in a jump the shadow sits apart on the ground; landed, it must
  touch). `ue-visual-quality/scripts/checks/shadow_check.py` (optional): contact share >= 85 % of chase frames.

## 3. Dusk exterior

One dusk scene's "too white" start was a 120 cd porch light 1.5 m from the door and a 420 cd sign lamp under a noon sun.

- A **low warm sun** (around 9 degrees), less exposure, some haze, so the **windows glow**.
- Practicals near surfaces soft: **40-150 cd with a small radius**.
- A **title-only soft fill** to lift a near lawn the low sun leaves black.
- Windows read warm (the boards' windows are warm, sometimes one rose), not violet slabs.

## 3b. Time of day changing in a shot

Tested on a sun going from el 5 to -10 over 32 s (it took 5 tuning rounds without these numbers):
- **Drive every light from one weight** `Day` = smoothstep of the sun's elevation (1 above ~4 deg, 0 below ~-4): sun lux x
  Day, moon x (1 - .9 Day), sky light, fog colour, exposure and saturation all lerp on it, so nothing steps.
- **A real-time sky light goes black after sunset.** Keep a sky with a second atmosphere light as the moon
  (`SetAtmosphereSunLight(true)`, index 1, 7000 K, opposite the sunset, pitch ~-28): 0.5 lux at night EV 2.3 read as a teal
  blue hour; 0.35 was black (median 3), 1.5 read as blue daylight (median 80-120).
- Sky light lerps 2.0 (dusk) to 1.2 (night); exposure eases 1.0 to 2.3 EV with the sun (a fraction of an EV a second);
  night saturation .75; headlights come on with a 1 s rise as the sun drops.
- **Plan a lit practical ahead of the subject for the whole night part**: with no lamp ahead of the car the night middle
  measured median 4-6, far under the 30-50 band. If the plan leaves the road unlit the band cannot be met: say so.

## 3c. Streetlights that switch on

- **Rig per lamp**: an amber spot pointing down from the head (130 cd, attenuation 26 m, volumetric scattering .2), and
  the lamp's lens as an emissive on the same curve (gain 4 at EV 2.3; 14 clipped the lens to white).
- **Switch-on profile** (sodium): 35 % in 0.25 s (the strike), then full by 1.6 s, colour from a pinkish strike
  (1, .45, .36) to amber (1, .50, .18). Never 0 to full in one frame.
- **A sequence must be seen**: schedule `on_t` so the wave runs toward or across the lens, not behind the car. Project
  each lamp head through the logged camera at its `on_t` before filming; one test's wave ran behind the car until the
  checkpoint and was found only on stills.
- Find the lamp head on a kit mesh from its bounds (top of the pole, the arm's end), not by eye.

## 4. Moonlit night exterior

- A moon key, a breath of sky light, and many practicals: lamps, lanterns, lit windows, signage.
- **Never push exposure up to see dark ground**: a 5.6 lux moon at +2.6 EV clipped dark wool coats to white. Light the
  heroes on their own channel instead.
- **Volumetric fog at about a quarter of the default extinction**, a darker albedo and the moon's scattering raised keeps
  depth and still throws moon shafts and halos round every flame; give every practical
  `SetVolumetricScatteringIntensity(0.2)` (a sigil light near the lens bloomed into a white sphere, magenta river lights
  tinted all the haze pink).
- **Matte water and glass beds** (roughness ~0.62, specular ~0.18): a glossy bed drew a white disc under a low moon.
- **Lanterns**: a spot pointing straight down from inside the pole's collar lights the pool; everything above sits outside
  its cone (a point light in the glass lit its own posts as flickering slivers). Wall sconces around 50 cd, not 130.
- **An outside lamp near a wall** needs a small shadow bias (.25, not .5), or it lights thin trim inside the room through
  the wall.
- **A board moon over a lens that looks down**: keep its bearing in the world, set its height per frame from the lens
  (just inside the top of the frame), keep tall trees off its bearing, place it inside the sky dome.

## 5. Interiors lit by practicals (candles, lamps, windows)

An abbey lit by one royal-blue sky fill at +1.3 EV read as "really bad" in every closed room.

- **Cut the sky fill to a breath.**
- **One warm light per candle mass, sized by its wick count**; a shadowed cone and a shaft mesh per window or light well.
- **A broad unshadowed bounce** per room, `specular_scale` 0.
- **A candela rig at the board's levels**: key ~60 lux, lamps ~20 lux close, fill ~10 lux, with
  `AutoExposureApplyPhysicalCameraExposure = false` (without it a candle-lit room renders black).
- **Measure the board first, then find the exposure by bracketing stills against it** (median, p90: `look_measure.py`).
  The EV depends on the lamps' candela and how far they are from what the lens sees, so no number carries over: one
  candle-lit room sat near -3 EV with the levels above; a club lit by table lamps rendered black at -3 EV (median 0.00
  against the board's 0.16) and needed about +0.5 to +0.9 EV with brighter lamps to reach median 0.05-0.08.
- **Lamps beside people**: their broad bounces flat-light faces to white; put the cast on a channel the bounces skip (see
  character-lighting.md).
- **A bulb inside a shade**: the shade on a channel its bulb does not light, every other light given that channel, the
  fabric glowing from its own emissive, a matte foot (a metal foot mirrors the bulb).
- **A paper lantern's own light** blows it white: lift and soften the light, give the paper a red-heavy glow.
- **A closed room needs its own lights and dressing**, and a doorway onto "outside" needs a lit world beyond.
- **Stills must run the same exposure step as play**, or they hide exactly these faults; after any lighting cut, refilm
  everything (a face close-up and three stretches of a walk went black).

## 6. Neon, sci-fi and stations

- **Target look:** neon in rain and night under neon in [looks.md](looks.md) §3-§4 (3+ signs of 2+ hues, sat .5+).
- **Many fixtures, signage, reflections**: a show, never colour washes on blank walls.
- **Neon tubes sized for their distance** (2+ px), coloured cores (a white core reads as a bar), emission faded with
  distance; far city bands filled, never thin outlines.
- **A sky light captures the dome's colour**: a brighter nebula turned all stone violet. Tint it against the dome's
  average hue.
- **Overhead work lights** blow out a tall character's head: channel them off it.
- **Pod or case lights in front of figures** blow them out: a light at the back wall over the head gives a backlit
  silhouette.
- **Warning lamps breathe** (about 2 Hz, never below half), eased in and out.
- **Signs light the street**: per sign, a tube-shaped point light in front of it (source length = the sign's width,
  colour = the sign's, ~60 cd per unit of emissive gain); neon gain 5 read right at night EV .3.

## 6b. Wet roads, rain and reflections at night (fallback without Lumen or ray tracing)

Every number below was found by trial on one wet night street:
- **One roughness per surface**: road .3 with a darker albedo (tint .55), walks .5, walls .6. Mirror slabs beside honed
  ones are what the "no SSR on glossy floors" rule is about, not SSR itself.
- **SSR** in the grade: `ScreenSpaceReflectionIntensity` 100, quality 100, `ScreenSpaceReflectionMaxRoughness` .5. SSR
  only mirrors what is on screen; signs behind the lens need a **sphere reflection capture** over the hero corner
  (influence 60 m, recaptured after the lights are placed; the sky light is black at night, so the rough road has
  nothing else to reflect).
- **Planar reflection only for the puddle shot**: spawn `UPlanarReflectionComponent` when the shot starts and remove it
  after (it renders the scene again). Its `DistanceFromPlaneFadeoutStart/End` are in cm and must be under the gap between
  the water top and the road (.3/.8 cm for a 1 cm gap); the defaults (1.5-4 cm) turned the whole road into a mirror.
  `PrefilterRoughness` .01, `NormalDistortionStrength` 0.
- **Puddle geometry**: the lens sees object O in the puddle where the line from the lens to O's mirror image (O's height
  negated about the water plane) crosses the water. Solve lens height and distance from that before stills (two rounds
  went by before the water was in frame). If the scenario says neon, mirror a sign, not only the car's lamps.
- **Focus on a reflection**: UE's depth of field uses the water surface's depth, not the mirrored object's distance, so
  the focus distance is the distance to the puddle.
- **Rain**: billboard streaks in a box round the lens, rebuilt each tick on game time (they slow in slow motion), dim
  emissive (.1, cool .55/.62/.85), ~1400 streaks, none nearer than 3 m. A long lens turns streaks into bars: keep a FOV
  floor (~14 deg) and let depth of field soften the near ones. The flicker scan reads rain as thin flicker: scan with
  `--thin 5` (ue-visual-quality review-loop.md §3).

## 6c. Water and reflections with Lumen and hardware ray tracing

Tested at golden hour over water on an RTX 4090 (Linux, Vulkan SM6, offscreen). Lumen with hardware RT matched a planar reflection's
sharpness and won overall: bounce light on the bridge deck and quay, no seams, no clip-plane setting, one method for the
whole scene.
- **Project settings:** `r.RayTracing=1`, Lumen GI and reflections on, `r.Lumen.HardwareRayTracing=1`. Turning RT on
  for the whole project didn't change the other scenes' images and cost about 0.4 ms at 540p, so leave it project-wide.
- **Mirror-quality reflections:** `r.Lumen.HardwareRayTracing.LightingMode=2` (hit lighting, also
  `LumenRayLightingMode = HitLightingForReflections` in the grade), `r.Lumen.Reflections.ScreenTraces=1`, and
  `MaxRoughnessToTrace` (.4) above the water's roughness. A soft Lumen reflection was the water's normals, not Lumen:
  check the normal strength before blaming Lumen.
- **Water material:** opaque; a dark, low albedo; specular from Fresnel; roughness .05; two scrolling normal maps made
  by a script; normal strength .3 near the lens and 1.0 far, faded by distance. Opaque water doesn't need the
  front-layer translucency reflections.
- **Sun glitter:** Lumen doesn't reflect the sun disc (missed rays read the sky light capture, which has no disc). The
  glitter path comes only from direct sun specular, so **glitter = the sun's source angle × the far normals**: source
  angle 2.5 → 10 deg, and far normal strength .35 → 1.0. Planar reflection shows the disc as a single hot spot instead.
- **Aiming at the glitter:** its centre lies on the water at a depression angle equal to the sun's elevation, at
  distance H / tan(elevation) from a lens H high. At elevation 9 deg, a kerb-height lens (1.4 m) puts it 9 m away, on the
  road. To see it from the roadside the lens needs H ≥ (distance to the water edge along the sun's azimuth) × tan(elevation):
  here, 14 m up, 10 m off the road, looking 40 deg off the road's line.
- **Golden-hour grade that held under Lumen:** saturation 1.05, highlights (1.03, 1, .94), shadows (.84, .92, 1.22),
  sky light 2.2 at (.42, .56, 1), sun 9 lux at 3300 K. Saturation 1.35 with an amber highlight gain and a sky light of 1.2
  gave a flat orange wash with no cool shade.
- **Cost:** 1080p film at 10.1 ms average and 13.8 ms worst per frame on one 4090 (planar about 20 % cheaper).
- **Filming traps:**
  - Warm up at least 120 frames before frame 0, because Lumen builds up over time.
  - A hard cut resets the new view's history, so the first frame after the cut shows unresolved reflections.
    `exposure_curve.py` flagged one at the bridge cut; it lasts 1-2 frames. Not yet fixed. Options are to pre-roll the
    event lens for a few frames before the cut, or to raise Lumen's temporal update speed for the cut frames.
    Check the first 10 frames after every cut.
  - Small blocky patches can show on far water at a grazing angle.
- **Planar reflection fallback** (no RT GPU): `r.AllowGlobalClipPlane=1` (project setting "Support global clip plane
  for Planar Reflections"), plus the fade distances and `PrefilterRoughness` from §6b.

## 7. Cockpits and first-person views

- **A cockpit takes its light only from its own rig**: cockpit meshes and glass on their own channel with a copy of the
  sun (it casts the cockpit's own strut shadows), the cockpit lamps, an eased wash from the station. Outside, world
  shadows swept the dash in single frames at speed, and a hit's flash tinted the whole canopy beige.
- **First-person hands** on their own channel, with a key whose colour and strength follow the lights round the player,
  pulled half way to plain skin light, with a floor in the dark. A prop leaving the hand returns to the world channel.
- **Anything wrapped round the player's vehicle** (a shield cap) is a faint trace from inside.

## 8. Iso, top-down and diorama sets

- A **long, nearly isometric lens** (about 30 degrees at 33-44 m) matched a tactics board; close in, the frame was empty floor.
- **One grade may not fit a long play lens and low cinematic lenses**: switch between two on the cut that flips the view.
- **A low lens across the last set piece** (5 degrees down, 50 degrees wide) gives a cinematic final frame, with the world
  built for it: a sky dome whose texels favour the low sky, city rings low enough to leave sky above them, far fire-lit
  billows so no flat haze shows.
- **Light a diorama like a miniature**: moving light on the subjects, real shadows, a foreground layer.
- **A tall dressing piece** placed by projecting it through every play focus, never between the lens and the hero.

## 9. Toon and stylised night sets

One toon "night" interior (a starliner) read as a pale daytime room beside the boards' navy scenes; raising saturation or
dropping exposure alone changed little because the practicals were scaled with it.

- **Sky light 0.35, -1.2 EV, practicals x1.7, contrast 1.16, saturation 1.18** (1.28 turned the lavender hero
  electric blue).
- **A warm, close-lit ending** wants gentler saturation and about +0.75 EV, or it goes brown.
- **Backdrops outside a window** on their own channel with a soft key from the lens side, their self-light cut to a quarter.
- **Clay**: subsurface opacity ~0.5 holds the modelling; 0.18 made all clay pale and flat.

## 10. Underground, crypts and tunnels

- **Hang lights from the crown** in narrow passages (a wall lantern in a 1.6 m stair sat 44 cm from the lens).
- **Give a title figure depth behind him**: receding arches, a gate and candlelit niches, never a flat lit wall; light a
  hood from beyond and the side (a grazing key, a warm rim).
- **Light floating set pieces outside a room on their own channel**, or their sides toward the windows go black.
- **Road tunnels without Lumen**: a movable sky light is not occluded by the roof (no Lumen, no DFAO), so the inside reads
  sky-lit grey. Fade the sky light to ~6 % by how far the lens is inside the tunnel box (eased over the mouth), and light
  the inside only from the crown with sodium spots pointing down (a point light 40 cm under the roof burned a white disc
  on it). Exposure in and out: exposure-grade-and-atmosphere.md §2b.

## 11. Set pieces and exteriors only one shot sees

- **Light what the outside shots look at**: a group of lights for that shot alone, off in play (e.g. a `dockflood` group).
  A finish-gantry flood at night EV .3: ~450 cd; 1400 cd burned the road white.
- **Close shots under stage lights get their own exposure**, switched at their cut.
- **A black wax candle close-up** needs its own small key at flame height on the lens's side.
- **A light that rides with the lens** is placed after the camera step, or the cut frame lights the old view.
- **Scale a local effect light by the exposure** so it keeps one on-screen level across scenes, and review an ending
  under the light it really plays in (a night heat blew parked steam out to glowing clouds).
