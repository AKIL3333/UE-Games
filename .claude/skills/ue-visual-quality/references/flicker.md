# Flicker: every cause we have met, and the fix

Flicker is the fault viewers catch most. Find it with the scans in [review-loop.md](review-loop.md), name the cause
with switches on a short probe, then fix it here. Most cases fall into one of eight families.

Contents
1. Coplanar faces (z-fighting)
2. Sub-pixel detail and thin lines
3. Lights inside, against or through what they light
4. Lights and effects that switch
5. Particles, sprays and rings
6. Repeats and motion (strobing)
7. Things that pop in or out
8. Reflections, depth of field, TSR and render settings

## 1. Coplanar faces (z-fighting)

Two faces in one plane fight for the pixel and shimmer as the camera moves. Three passes of guessing at lights and
shadows changed nothing on one pod-bay floor; the cause was hidden boxes whose tops lay in the deck plane.

- **Run `ue-characters-and-assets/scripts/blender/check_overlap.py` on every kit before filming**: the shell, the props, every building, the dressing.
  It clips real triangles in any orientation, inside one object too. Count only pairs inside one file when kits are
  exported at their own origins. Rerun it after every dressing change.
- Keep backing boxes 5-10 mm behind the faces they back. Push apart faces of different parts that share a plane
  (`EnvMesh.unstack`, 1.5 mm). Growing every part a little instead closed deliberate gaps and made it worse.
- Decals, evidence patches and loose sheets: at least 6 mm over the surface under them. Lettering must not lie in its
  backing plate's plane. Things on a rug sit on the rug's top.
- Doorway and opening floors: an outline swept round a hole lays a floor face in the hall floor's plane; lift it 8 mm
  or drop it. Sills and reveals, lintels and courses, window crosses and mullions: build frames edge to edge (rails
  between stiles), never as overlapping boxes.
- Door and arch casings sit 2 cm into their openings. Walls run a few cm past their corners, behind the wall they meet
  (a corner where two walls meet exactly leaves a crack TSR jitter opens and shuts).
- Cornices and trims: 2 cm under the floor plane they meet. A cart or lift floor: 8 mm proud of the hall floor.
- Poly Haven frames carry a cover glass and a canvas in the backboard's plane: probe each slot's plane and
  depth (`ue-characters-and-assets/scripts/blender/probe_normals.py`) and drop the extra.
- Rings built from boxes (hatches, bolts on a ring) overlap at every corner: build rings from mitred segments.
- A dark prop straddling the edge of a scanned surface shimmers along its base; stand it on the measured top.

## 2. Sub-pixel detail and thin lines

Anything under about 2 px wide lands on different pixels each frame under TSR jitter.

- Size thin things for their viewing distance: neon tubes, rails, wires, lane lines need 2+ px. Make a neon core
  coloured (a face-on white core read as a white bar) and fade neon emission with camera distance.
- Repeated bars, balusters, railings, grills: draw them in a texture on one masked, dithered panel. Opacity =
  filtered coverage / max(|N.V|, 0.15) keeps bars crisp face on and a dense fence edge on (`M_RailBars`). Strobing
  pixels on a balcony grill fell from 3,549 to 477.
- Never build a walkway from hundreds of planks with gaps: one continuous deck mesh with the planks in the texture,
  where mipmaps filter the seams; one continuous edge ribbon, never a dashed row of caps.
- No fine stripes on faces the lens only sees edge-on. Leave far set pieces unbevelled (1 cm bevels at distance are
  moonlit slivers). Build a wall with openings as one closed slab on a shared grid.
- A texture's 1-texel line on a geometry edge slides in and out by parallax: search the tile size and phase at build
  time so edges clear the mortar lines, and make generated textures fill their height (no sliver course).
- A lens a few cm above a table top turns the top and pages into bands under 1.5 px: put it well above or below.
- Point-sampled pixel art shimmers once minified: blend by footprint (nearest while a texel covers about 2.6 px or more,
  the filtered sampler below a pixel). Palette textures stay uncompressed with nearest filtering.
- Gaps between door planks onto a lit space shimmer: butt the planks and put a dark board behind; give door leaves stops
  behind their gaps.
- TSR settings that helped thin lines: `r.TSR.ThinGeometryDetection=1` and `r.TSR.History.ScreenPercentage=200` (about
  30 % fewer flickering pixels). `r.ScreenPercentage=200` made it worse.

## 3. Lights inside, against or through what they light

A light a few cm from a surface lights edge-on slivers at thousands of lux; jitter switches them on and off.

- A bulb inside a shade: put the shade on a lighting channel the bulb does not light, add that channel to every other
  light, and give the fabric its own glow.
- A lantern's point light inside its glass lit its own posts and cap: replace with a spot pointing down from the
  pole's collar, so everything above is outside the cone (7.57 to 1.49).
- A heat-aura light at a character's centre strobed the jacket: never put a light inside or against what it decorates.
- Wall sconces 0.55 m off the wall burned a white disc: lower the intensity, take the fixture off its own light.
- Fill lights a few cm over water or a deck edge burn white discs: keep washes 1.6 m from any deck.
- Shadow leak through a wall: a thin lip touching a wall inside an outside lamp's shadow bias was lit through the wall
  (lower the bias .5 to .25). Prove which light it is with per-light overrides, not by reasoning.
- A mesh casts shadows only for lights on its own channels: moving a frame off a light's channel made the light spill
  past it. A hidden copy on that channel with `bCastHiddenShadow` keeps the shadow.
- First-person cockpits: world shadows sweeping the dash at speed strobe it. Put the cockpit and its glass on their own
  lighting channel with their own copy of the sun and lamps.

## 4. Lights and effects that switch

- A warning lamp switched fully on and off at 4 Hz stepped the deck under it: let it breathe (about 2 Hz, never below
  half) and ease in and out.
- A cutter light and heat glow following a bot's short bursts: ease in about 0.12 s, out about 0.3 s.
- A flash that peaks in one frame (lightning, a stun, a hit wash) is a whole-frame strobe: give it a 3-4 frame rise and
  drop one-frame pulses.
- Firelight breathes slowly; a fast-flickering light reads as a fault.
- A light turned on by `ShotT > 0` is off on a shot's first frame: a one-frame dark pop at the cut.
- A HUD indicator fed by a state that toggles every frame flickers: add hysteresis to the rule and cross-fade the two looks.
- Engine exhaust as random puffs blinked on the hull: draw flames as steady tapered ribbons with a slow breath.

## 5. Particles, sprays and rings

- Never draw a particle under about 2 px; pay for size with alpha.
- Draw each as the streak of its motion relative to the camera; length never less than width (a 1 m puff with a 12 cm
  streak drew a thin white line). Cap streaks a fast lens stretches.
- Fade in and out over several frames; fade near the lens (streaks earlier: twice their length plus 1.5 m).
- Spawn with the emitter's velocity and spread spawns along the path since last frame (embers spawned at rest behind a
  30 m/s chariot crossed the frame in three frames; puffs a frame apart clumped).
- Snow under shallow depth of field: fade flakes within 5 m of the lens; keep glints off or under 6 Hz.
- Cockpit tracers: spawn several metres beyond the glass.
- Water spray: a soft mist fan plus a few faint fine drops, shed from behind the tyre with most of the rider's speed.
- Spread one-frame bursts (26 sparks at once pop).
- Reset effect accumulators while an emitter is off and cap them (800 steam puffs left a spout in one frame).
- Sound-cue rings: fade a lens-facing ring by angular size (from 0.16 rad, gone by 0.3); fade a ground ring by its
  distance to the lens (out within 6 m, full by 14 m); throttle per-step rings under 3 Hz.
- Daylight hoof sparks read as flicker; use soft lit dust.

## 6. Repeats and motion (strobing)

A pattern that moves more than half its spacing per frame strobes like a wagon wheel.

- Keep near repeats under half their spacing per frame, a fifth to be safe: a roller shutter at 1.55 m/s strobed, at
  0.4 m/s it did not. Measure the motion on the film (phase correlation), not from the world speed.
- Wheels: cap the shown turn well under half the spoke spacing per frame (3 degrees a frame with 12 spokes), and check
  rims through this and last frame's camera with the live shutter (`wheel_blur`).
- Fences and posts passing at boost speed: space them by the speed (6 m posts at 88 m/s strobed; 15 m did not).
- Sliding doors with neon bars: slow them until bars move under a fifth of their spacing.
- Procedural oscillations under about 6 Hz (an 11 Hz rumble aliased in a 30 fps film). Footstep bobs on a lens become a
  slow sway.
- Fast racers: motion blur at a half-turn shutter (amount 0.5, max 5 %) hides deck patterns that move a period a frame.
  Without blur (if the user asks), a speed-driven mip bias on the road removes moire, but moving shadow bands and lamp
  rows still step: tell the user that trade-off with numbers.
- Chase lenses near wheels: short shutter (0.12, cap 2.5 %); standing lenses on crossing vehicles get their own short
  shutter.
- Slow motion: the rules step on some frames only, so draw between the last two rule steps, or walls stutter.
- A slow side lens: half-resolution motion blur drew zig-zags on thin bright edges, and `r.Tonemapper.Sharpen` amplified
  all shimmer. With both off, flicker energy halved.

## 7. Things that pop in or out

- Never remove an object on screen with `SetVisibility(false)`: animate it away (a ribbon topples) and hide it once the
  camera has passed.
- Draw-distance pops read as assets loading: dithered camera-distance fades (noise that shifts every frame so TSR
  averages it), with the far version on the complementary pattern so swaps cross-dissolve (`M_SurfaceFade`).
- Never dissolve an occluding wall with a per-frame noise dither (read as buildings vaporising): cut a clean window,
  sized on screen, with a hard clipped edge, a thin rim and dark back faces, and only on the lens's side of the subject.
- Reveal a moving part by moving the mesh, never by sliding a material mask down a still mesh (TSR kept the old picture
  in its history).
- Stencil outlines drawn after the upscaler must undo the camera jitter
  (`uv + View.TemporalAAJitter.xy * float2(0.5, -0.5)`) and be soft (tap averages, a closed mask).
- Post-process halos get no temporal smoothing: many rings of taps with falling weights, no breathing.
- Wait for shaders before frame one; never switch texture streaming off for filming (`r.TextureStreaming 0` froze a
  banner at a low mip). Use `r.Streaming.FullyLoadUsedTextures 1` with a big pool.

## 8. Reflections, depth of field, TSR and render settings

- No screen-space reflections on big glossy floors: mirror slabs beside honed ones made a crawling checkerboard. One
  honed roughness (~0.45), `ScreenSpaceReflectionIntensity` 0. A wet street is the exception: SSR on with one roughness
  per surface (ue-lighting-and-cinematics light-rigs.md §6b).
- Far thin details behind a close-up (a beak end-on at 12 m, a lamp stem) shimmer at any sharpness: focus a depth of field
  on the face every frame (f/7 cut it 6.5 to 1.2).
- Signal every camera cut (`SetGameCameraCutThisFrame`) and turn motion blur off for three frames after it: a flagged cut
  still smeared the previous shot's glow across two frames.
- Procedural meshes that ride a vehicle must be built in its space on a component that moves with it, or motion blur
  treats them as still scenery and smears them.
- Additive emissive at distance becomes bloom dots: fade small emitters with distance; use translucent shapes with
  structure, not additive glow blobs.
