# Exposure, grade and atmosphere

Contents
1. Measure the board first
2. Manual exposure
2b. Auto exposure for a tunnel
3. The grade
4. Bloom, motion blur and render settings
5. Fog and volumetrics
6. Sky, clouds and backdrops
7. Tuning workflow

## 1. Measure the board first

Every "dull", "too dark" and "too white" note was measurable, and looks set by eye drifted every time.

- Measure the board's own pixels: **mean or median luma, p90 (and p99), saturation, the share of near-white pixels**
  (luma over .85 with saturation under .15), **channel ratios** (blue over red).
- Measure the take's key frames (title, play, a close-up, the ending) the same way, and the stills you tune on.
- Examples: one take had median luma 23-30 and blue twice the red against the board's 74-82 and 1.3x; another's play
  frame had mean luma .68, 20 % near-white, saturation .26 against the board's .51, 2 %, .31.
- Measure regions too: a face's lit side, eye sockets and background per face shot (`scripts/face_light.py`); a void behind
  windows against the board's void pixels.

## 2. Manual exposure

- **Manual exposure with `AutoExposureApplyPhysicalCameraExposure = false`.** Without it Unreal exposes for a daylight
  camera (f/4, 1/60, ISO 100) and a candle-lit room renders black.
- **Ease exposure over time** between areas; never step it inside a shot.
- **Per-shot exposure offsets** for cinematic shots (a supervisor shot at -1.1 EV; close shots under stage lights their
  own value), switched on the cut frame.
- **Don't use exposure to see a dark ground**: a hot exposure clips real cloth albedo to white. Light the subject instead.
- **Effect lights scale with exposure** so they keep one on-screen level across scenes.
- **Stills and films use the same exposure step**; a still at a different step hides the problem.

## 2b. Auto exposure for a tunnel (the one place eye adaptation is the scenario)

Manual exposure eased by hand works for dusk; a tunnel entry and exit is the eye adapting, so use the engine's (tested
on a tunnel clip that passed the exposure-curve check):
- `AutoExposureMethod` AEM_Histogram with physical camera exposure off; `AutoExposureMinBrightness` -2.5 and
  `MaxBrightness` 1.5 (EV100, with Project Settings' extended default luminance range on); bias +0.5.
- `AutoExposureSpeedDown` (bright to dark, the entry) 1.8: at 1.0 the chase sat at median 13-17 for 0.5 s inside.
  `AutoExposureSpeedUp` (dark to bright, the exit) 2.5: at 1.6 the exit clipped 6.6 %.
- Meter the brighter half: `LowPercent` 60, `HighPercent` 95, so the sky in the exit does not crush the inside.
- **Bars** (`ue-visual-quality/scripts/checks/exposure_curve.py`): clipped share over 5 % for more than 0.5 s fails,
  and any 1-2 frame flash fails. A short exit white-out is the effect (0.27 s, peak 9 % passed); a longer one is a fault.
- Light inside from the crown only and fade the sky light (light-rigs.md §10); the auto exposure cannot fix a sky-lit
  tunnel.

## 3. The grade

- **Built in C++ on a `UPostProcessComponent`**, never a PostProcessVolume.
- **One function holds every look number** (lights, fog, grade, material values) and the stills can override it per line
  (`ApplyLook`; `grade=`, `ev=`, `sat`, `con`, `gain`, `shad`, `sunp`, `mat=`, `vfog=`).
- **Contrast and saturation in small steps** (contrast 1.16 and saturation 1.18 made one toon night; 1.28 turned the
  hero electric blue).
- **Two grades when the views differ** (a long play lens against low lenses under a vault): switch on the cut that
  flips the view.
- **No dark overlays**: no veils, vignettes, CRT barrel borders, scanlines, rounded corners or film grain. They read as a dark film layer
  over the picture (title mean 43 to 63 without them). Give a style its look through light, palette and
  UI art.
- **A monochrome grade** keeps red only on marked evidence (custom stencil), with a brightness floor, and textures are
  designed by luminance.

## 4. Bloom, motion blur and render settings

- **Bloom kept under control**: blown practicals read as cheap. Bloom and lens flare numbers for a golden-hour backlight:
  light-rigs.md §2 (flare needs a hot pixel above its threshold in frame).
- **Motion blur light** in general; **half-turn shutter (0.5, max 5 %)** for fast vehicles where decks strobe;
  **short (0.12, cap 2.5 %)** for chase lenses near wheels and for standing lenses on crossing vehicles.
- **Motion blur off for three frames after every cut**, even with the cut flag set.
- **Taking motion blur out of a fast racer brings back the strobe it hid**; a speed-driven mip bias on the road removes
  moire, but moving shadow bands and lamp rows still step. Tell the user the trade-off with numbers.
- **On slow side lenses**, half-resolution motion blur zig-zags thin bright edges and `r.Tonemapper.Sharpen` amplifies
  shimmer: A/B them off on a frame window.
- **TSR for thin lines**: `r.TSR.ThinGeometryDetection=1`, `r.TSR.History.ScreenPercentage=200`.
- **No screen-space reflections on big glossy dry floors.** Wet streets need SSR: light-rigs.md §6b.
- **Check depth of field is on before tuning a rack**: a project ini with `r.DepthOfFieldQuality=0` turns every DoF
  setting into a no-op (a first rack did nothing). `grep -ri DepthOfField Config/` first; set it to 2 in the clip's code
  (`IConsoleVariable::Set(2, ECVF_SetByCode)`) if the shot needs it.
- **Texture streaming for films**: `r.Streaming.FullyLoadUsedTextures 1` with a big pool, never `r.TextureStreaming 0`.

## 5. Fog and volumetrics

- **Exponential fog for depth and haze**; set `FogCutoffDistance` short of far domes so they keep their structure.
- **Volumetric fog at about a quarter of the default extinction**, darker albedo, the key's scattering raised: depth,
  shafts and halos without a lavender wash. A/B on stills before filming.
- **Practicals scatter at 0.2** (`SetVolumetricScatteringIntensity`), the moon or sun at full.
- **Fog settings reach the renderer a frame after they are set**: cut on the frame the haze is applied.
- **A/B the fog before blaming it**: on one void, volumetric off and fog off changed nothing.
- **Mist at a low sun** (a sunrise test): fog inscattering colour dim and violet away from the sun (.30, .26, .40), warm
  directional inscattering toward it (.95, .55, .22, exponent 5); halve the inscattering first if it reads as a lavender
  wash. Ground mist is the second fog layer: `SecondFogData` density .06, height falloff 1.2, offset 0.

## 6. Sky, clouds and backdrops

- **A captured sky light keeps the dome as it was at capture**: dimming the dome later does not dim the ambient. Scale
  the sky light with it or recapture (dome x .4 needed sky light x 2.5 to hold the medians).
- **A gradient dome must reach below the horizon** (about 10 degrees): past the ground's edge a hemisphere left a void
  strip, with engine warning text in it, once a fog cut-off revealed it.
- **SkyAtmosphere and a real-time sky light**; the sky light takes the dome's colour, so tint it against the dome's
  average hue.
- **Painted skies are judged after the tonemapper against the board's pixels**: desaturate toward the texture's own
  luminance in the material and set the gain so median and p90 match the board's sky; emissive reds past ~0.25 x the
  exposure swing yellow, saturated violets lose their green. Paint suns and glows into textures.
- **Write the sky texture in the dome's UV convention** (a dome packing rows toward the horizon sampled a plain equirect
  and showed a grey band); keep texels square; stars at least 2 x 2 texels; Fourier-resample panoramas across azimuth so
  there is no seam; thin cloud banks raggedly toward the horizon.
- **A cloud deck drawn as a flat plane** curves like a dome (ray / (height + 0.09)) and melts into the horizon haze over
  the last ~8 degrees; clamped at the horizon it smeared into vertical streaks.
- **Cloud seas as hand-shaded meshes**: wrap lighting, lavender shadows, billows at several scales, an edge lining, haze
  with distance, so they don't read as snowy mountains; raised-sine crowns, shaded by billow height and sun facing.
- **A dome that does not cover every pixel** draws the engine's warning text: a full unlit sphere inside the fog cut-off.
- **Backdrops** on their own lighting channel with a soft key from the lens side, emissives dimmed with distance, no shadow
  cast across the play area, seen from the lenses that play.
- **Windows and doorways onto "outside"**: a CC0 HDRI cropped, graded and mapped on a dome section centred on the lens
  that looks through; window glass at 2 % opacity with low specular (5 % with specular 0.7 hazed everything behind it).
- **Close every exterior to the horizon**.

## 7. Tuning workflow

1. Measure the board's numbers.
2. Render the same play, title, close-up and ending views side by side on stills, with grade and light overrides per line.
3. Change one thing at a time: a light group, the exposure, saturation, the sky gain.
4. Measure the stills with the board's numbers; then film a short probe of the real shots and measure again.
5. Judge the look where it was tuned (Mac Metal and server Vulkan differ: darks darker, violet shadows vanish, shafts
   band), and compare the same stills on both before trusting a film from the other.
