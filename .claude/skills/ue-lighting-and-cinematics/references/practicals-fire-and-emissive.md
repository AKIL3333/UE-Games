# Practicals, fire, neon and emissive

Contents
1. Practical fixtures
2. Emissive calibration
3. Fire and flames
4. Neon, signs and screens
5. Flashes, lightning and warning lights
6. Steam, smoke and glows
7. Distant emitters

## 1. Practical fixtures

- **Practical lights are visible fixtures**: braziers, lamps, lanterns, sconces, signage, lit windows. They carry the mood.
- **Every fire, glow or effect the game draws from an anchor needs its mount in the kit** (a bowl with coals on a stepped
  corbel), sized to the effect, and a still from the lens that films it.
- **The light belongs near the fixture, never in it**:
  - a bulb in a shade: the shade on a channel the bulb does not light;
  - a lantern: a spot pointing down from inside the pole's collar, not a point light in the glass;
  - a sconce: modest (about 50 cd), off its own fixture's channel;
  - a paper lantern: its light lifted and softened, the paper given a red-heavy glow.
- **Practicals near surfaces are soft**: 40-150 cd, small radius (a 420 cd sign lamp blew out a gable).
- **Off lamp lenses get a dark glassy tint** (0.2); 0.5 read as white paper at night.
- **Glass on a lit fixture** needs a dark tint and a coloured inner glow; an opaque master with a near-white glow is a blob.
- **Firelight breathes slowly**; a fast-flickering light reads as a fault.

## 2. Emissive calibration

- **Calibrate as final emissive values**: an on-screen pixel is about sRGB(ACES(emissive)) at exposure ~1, and sRGB lifts
  mid values, so anything short of strongly red-heavy reads cream.
- **Vivid orange** (255, 140, 30 on screen) needs about **(2.6, 0.26, 0.012)**; **warm white** only at a flame's root,
  about **(4.5, 1.6, 0.5)**. A saturated orange at bloom strength tonemaps yellow: take green and blue well down
  (1, 0.24, 0.012).
- **Emissive reds pushed past ~0.25 x the exposure swing yellow**; saturated violets lose their green in ACES and the
  grade. Desaturate toward luminance and match the board's pixels.
- **Calibrate emissive at the exposure the scene plays at**: the rule above is for exposure ~1; at +2 EV divide every
  emissive gain by ~4 (windows at (1, .42, .1) x 1.6 clipped to cream at +2 EV; x .3 read ochre).
- **Kit ceiling and wall lights glow on their -Z face**: seated on a column top the face is hidden. Hang them off the
  side, tilt the face toward the lens, or add a small emissive lens under the housing, and check a still from the play lens.
- **Unlit emissive surfaces need a fresnel blend** from core to rim, or they go flat.
- **Dim emissive cubes render black**: soft translucent billboards for smoke and haze.
- **"Zero" emissive in `materials.json` means off**, checked per field.
- **Preview the material maths offline** on the same textures for fast tuning (`scripts/flame_preview.py`).

## 3. Fire and flames

- **Translucent, never additive**: additive flames only lighten a bright sky or robe; translucent cards lay their own colour.
- **Camera-facing cards that also tilt toward a camera above them** (a fixed card is a sliver from the side).
- **Each card its own seed in vertex colour**; drawn back to front; coloured by height (white-gold root, deep red-orange
  tips that thin out); slow churn; tongues carved from rising noise in the upper half only.
- **Keep the card's top quarter empty** and fade the tip before the edge, or the churn slices the tip flat; keep the root
  anchored.
- **Big set-piece fire** (a ring, a burning gate): cards just in front of the structure (beside it, the structure hides
  them), sized to its scale.
- **Keep the fire inside its bowl**: clamp in world space below the rim, along the card's own horizontal axis, measured
  from the card's real origin (local zero transformed), not `ObjectPositionWS` (the bounds centre hid the whole fire).
- **Window fires sit in the window's own plane**, only where a window is.
- **Flames dissolve near a lens** (vertex alpha) and never stand between the lens and a face.
- **Leave flames in the normal translucency pass**: "After Motion Blur" lost the depth test and drew a flame over a head.
- **Engine flames are steady tapered ribbons** with a slow breath, never random puffs (they blinked on the hull).

## 4. Neon, signs and screens

- **Neon thick enough for its distance** (2+ px), a coloured core, emission faded with camera distance; far bands filled.
- **A console button is a lit object**: a raised neon rim as its own slot that blooms in the button's colour, a glass face
  under the rim with an inner glow and a gloss streak, glowing letters.
- **Sun-facing signs**: lower gain, matte, letters with a dark rim; strings of lanterns out of the line to the lettering.
- **A name sign** sized to read from the lens that shows it, with a frame and its own lamp.
- **Doorway glows**: an additive gradient card lets the world beyond show (an opaque glow card blew out to a white wall),
  and it fades as the hero walks through its plane.
- **Additive light shafts** before a bright window are white walls: frame them against a wall or the floor.

## 5. Flashes, lightning and warning lights

- **No light or flash peaks in one frame**: give it a 3-4 frame rise and drop one-frame pulses (a one-frame peak is a
  whole-frame strobe).
- **Lightning**: a smoothed copy of every flash, bolts and halos faded near the lens; bolts placed where the play lens sees
  them drop from above the frame's top edge (26-40 m beyond the course), with a core several pixels wide.
- **Warning lights breathe** at about 2 Hz and never drop below about half; full on-off at 4 Hz stepped the deck under it.
- **Lights tied to an action done in bursts** (a cutter) ease in (~0.12 s) and out (~0.3 s).
- **A light switched on by `ShotT > 0`** is off on the shot's first frame: start it on the cut.
- **A hit's flash light** must not reach a cockpit's glass: channels.

## 6. Steam, smoke and glows

- **Steam**: shed with the emitter's velocity, rate proportional to speed, lit translucency with an authored lobe, an
  ambient lift from `SkyAtmosphereViewLuminance` so the shadow side never goes grey, faded before the lens. **Tune it
  parked and at night too**: a parked emitter piles into one glowing column in the near field of any light at its source.
- **Smoke**: soft translucent billboards, never dim emissive cubes; at a dodge or blink, candle-lit, not near black.
- **Glow blobs**: translucent shapes with structure, never additive blobs.

## 7. Distant emitters

- **Small emitters fade out with distance** (lanterns, embers, signs), or they become bloom dots.
- **Dim a backdrop's emissives with distance**; a glowing mouth on a dark silhouette read as a blob.
- **Neon and lamp rows at speed** are repeats: space them for the speed or they strobe.
