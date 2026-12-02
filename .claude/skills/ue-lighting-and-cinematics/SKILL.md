---
name: ue-lighting-and-cinematics
description: >-
  How we light and shoot Unreal Engine 5.8 games so every frame looks premium and cinematic:
  lighting like a show from visible sources, scene rigs with real numbers (low-sun, dusk, moonlit night, candle and
  lamp interiors, neon, cockpits, iso and toon sets), manual exposure and a code-built grade measured against the
  board, characters on their own lighting channels, practicals, fire, emissive and sky, and the cinematic side: shot
  lists, titles, intros, endings, numerical framing, close-ups, depth of field, camera springs and cuts. Lumen and hardware ray
  tracing are allowed and preferred on RTX-class GPUs. Use it whenever you light a level, tune exposure or a grade, light a face, place lights,
  fire or a sky, stage a title, intro, cutscene or ending, or tune a camera, and whenever the user says a scene looks
  dark, dull, flat, washed out, too white, "no proper lighting", or that the camera or shots look weird.
---

# Lighting and cinematics for our Unreal games

## Index: read only what the task needs

| Task | Read |
|---|---|
| Light a scene or clip with a named look (golden hour, neon in rain, night) | references/looks.md §1 + that look, then light-rigs.md §1 + the rig's section |
| Pick or build any other rig | light-rigs.md §1 + its section (contents list at the top) |
| Exposure, grade, bloom, flare, fog, sky | exposure-grade-and-atmosphere.md §2-§6 (the one in hand) |
| Wet road, rain, reflections, puddles | light-rigs.md §6b |
| An event shot in a game (jump, near miss, drift, checkpoint, tunnel, finish, replay) | camera-motion-and-cuts.md §4c (lens height table) + §1 |
| Chase lens, boom, springs | camera-motion-and-cuts.md §1-§3 |
| Rack focus, DoF, lens choice | shots-and-framing.md §7 |
| Title, intro, ending, close-ups | shots-and-framing.md §1-§6, character-lighting.md |
| Practicals, signs, fire, emissive | practicals-fire-and-emissive.md |
| A note from the user | "Reading a note about light or shots" below |

The rest of this file is the principles; read it once per game.

This is how our games get their look: rich, readable light from things you can see, and shots composed like a film.
Where the project's own CLAUDE.md, brief or build rules disagree with it, they win. Faults found on film
(flicker, jitter, a light that strobes) are diagnosed with `ue-visual-quality`.

Why it matters: the commonest faults are light and shots: dull, flat light; too much white light; washed-out faces;
weird camera moves; a bad sky. Every number below was tuned on a real take and measured against a board.

## What we light with

Directional sun or moon, a real-time sky light, SkyAtmosphere, exponential (and sometimes volumetric) fog, hand-placed
point, spot and rect lights, lighting channels, tuned materials, screen-space effects where they help, and a colour
grade built in C++ on a `UPostProcessComponent`. **Lumen with hardware ray tracing is allowed and preferred** where the
GPU is RTX-class (it runs offscreen on Linux Vulkan SM6): it gives reflections, bounce light and glitter that the
hand-built rigs only approximate. Its settings and its filming traps are in light-rigs §6c. The rigs without Lumen
(§6b and the rest) stay as the fallback for weaker GPUs. Nanite and Virtual Shadow Maps, with Lumen, built an environment film in the Movie Render Queue: heavy scanned trees as
Nanite meshes rendered cleanly. Their cost during play is not measured yet. No
PostProcessVolume (its brush references an engine material), no engine assets, and **no dark overlays**: no veils,
vignettes, CRT borders, scanlines or grain over the picture.

## The lighting principles

1. **Light like a show.** Subjects read at a glance; the mood comes from many visible fixtures, signage and reflections,
   never from darkness. "Low-key" does not mean dark and empty.
2. **Every light has a visible source.** A window gets a shaft, a candle mass gets its warm light, a lamp sits on a
   mount. A global fill is not lighting: one unshadowed sky fill read as flat blue paint in every closed room.
3. **Measure against the board, then tune.** Median and p90 brightness, saturation, the share of near-white pixels and
   channel ratios, on the board's own pixels and on the take's key frames. Looks set by eye drifted to a navy wash
   (median 23-30 against the board's 74-82) and to a white glare (20 % near-white against 2 %).
4. **Characters get their own light.** Heroes sit on their own lighting channel with a key and fill set for skin and
   cloth; local coloured lights and broad bounces stay off them.
5. **A light never sits inside or against what it lights.** It lights edge-on slivers that flicker, burns white discs,
   or washes a face to white. Know each light's lux at the subject before tuning.
6. **Shadows are lavender, not black,** and architecture's shadows must not stain dark, saturated floors.
7. **Exposure is manual and eased,** per scene and per shot, switched only at cuts; nothing switches look inside a shot.
8. **Calibrate emissive as final pixels.** An on-screen pixel is about sRGB(ACES(emissive)) at exposure ~1; saturated
   reds swing yellow and violets lose their green unless calibrated.

## The cinematic principles

1. **Every phase is a shot list** (Title, Intro, Countdown, Play, Ending, Result): each shot follows a subject or looks at
   a point, with its own FOV, length, exposure and lights.
2. **Solve framings numerically, then confirm on a still**: project heads, hands, feet and landmarks through the lens
   with the letterbox and the result panel as limits; subjects inside 80 % of the frame, the key figure on a third.
3. **Close-ups from at least ~1.2 m**, eyes on the upper third, aimed through a damped follow that takes only part of the
   head's motion, lit where the face really is, focused on it every frame.
4. **Cameras move on springs and followers**, never raw targets; a lens never jolts, whips or passes through anything.
5. **Cuts are clean**: the cut flag set, motion blur off for three frames, subjects posed for the shot being cut to.
6. **The play HUD never shares the screen with the ending**, captions belong to their shot, and the result sits over a
   live drifting scene, never a black cut.
7. **Refilm every shot after the set, cast or lights change.**
8. **In a game, a shot answers an event**: it leaves from and lands on the live play lens, its motion is caused by the
   event, the event's object is in frame and the world answers it (a flare, a callout), and it ends on the game state,
   not a timer (references/camera-motion-and-cuts.md §4c). Cuts with no reason read as "a movie with cuts".

## Look card (anti-sameness)

Every game draws its look from a seed before any light is placed, so games built from these rules do not all look alike.
Write the card in the game's `Docs/look_card.md` and append one line to the ledger
(`game,seed,rig,time,palette,key,fog,lens,grade,board`); `scripts/look_card.py` does the draw and both rules below.
The ledger is `ue-look-cards.csv` in the home folder (one per machine, every game built there), or the file
`$LOOK_LEDGER` names (a shared one compares across machines).

| Field | Draw one (seeded `random.Random(seed)`) |
|---|---|
| rig | a section of references/light-rigs.md: low-sun, dusk, moonlit night, practical interior, neon/station, cockpit, iso/diorama, toon night, underground |
| time of day | dawn, morning, noon, golden hour, blue hour, night, storm light |
| palette pair | a dominant + accent hue pair, e.g. teal/amber, violet/lime, rust/cyan, rose/slate, ochre/ultramarine |
| key colour | Kelvin of the key: 2700, 3500, 4500, 5600, 6500, 8000 |
| fog density | clear .005, light haze .015, mid .03, thick .06 (ExponentialHeightFog density at height falloff .2) |
| lens set | wide 18-24 mm, normal 35-50 mm, long 85-135 mm, mixed |
| grade | neutral, warm lift, cool split-tone, bleach bypass, high-contrast filmic, pastel |

- The brief may fix a field (e.g. "dusk"); draw the rest **restricted to what the fixed field allows** (dusk: golden or
  blue hour, key 2700-4500 K; moonlit night: night or blue hour, 6500-8000 K; low-sun: dawn, morning or golden hour,
  3500-5600 K). An unrestricted draw gave "dusk at noon" and "dusk at dawn, 5600 K".
- **Restrict the rig by scene type**: an exterior set cannot take practical interior, cockpit or underground.
- **Every field needs a stills override key**, or the card cannot be tried: a per-shot FOV scale for the lens set, and dome,
  fog, window and lamp colours in the look table for the palette (one game had no lens key, so its lens field never applied).
- **Neon and night looks** draw the grade only from neutral, high-contrast filmic or cool split-tone, and a palette
  pair at least 90 deg apart in hue: a pastel or bleach-bypass draw turned a neon street grey (references/looks.md §3).
- **Rule:** the card must differ from each of the last 5 cards of other games in at least 3 fields. If it does not,
  redraw with seed+1 until it does, and record the seed used.
- **A board that decides the look** fixes its fields and passes `--board`: the card is recorded as board-fixed and the
  rule is skipped (the board is the target, not a draw). With fewer than 3 fields left to draw the rule cannot be met
  and the script skips it with a note.
- The rig's numbers still come from light-rigs.md; the card picks, the rig file says how. Board measurements (median,
  p90, saturation) are judged against the card's palette and time, not a house default.
- **No board?** Start from these bands (a tuned dusk exterior): lit play median 60-90, dark or night phases 30-50, p90
  under ~210, near-white under 2 %, saturation .35-.55. A darker phase must measure darker than the lit one.
## How to light a scene

1. **Read the board**: key direction and colour, time of day, how dark the darks are, which fixtures glow, the palette.
   Measure its pixels (references/exposure-grade-and-atmosphere.md). No board, but a named look (golden hour, neon in
   rain, night)? The target is references/looks.md: its intent, palette, ratios and check arguments.
2. **Pick the rig** from the look card, for the scene type (references/light-rigs.md): low-sun exterior, dusk, moonlit night, candle or lamp
   interior, neon, cockpit, iso or toon set.
3. **Place the practicals first** (lamps, braziers, windows, signs) on their mounts, then the key, then soft bounces with
   `specular_scale` 0, then the sky light at a breath.
4. **Put the heroes on their own channel** with a key and fill (references/character-lighting.md).
5. **Set exposure and the grade in one function the stills can override** (`ApplyLook`, `grade=`, `ev=`, `light=`,
   `mat=`), and tune side by side with the board on the play, title and ending views.
6. **Film a short probe of the real shots** and measure again: stills lie when the exposure step or the subject's pose
   differs from play.

## How to shoot a sequence

1. **Write the shot list** from the board and the script: what each shot shows, whose line plays over it, how long.
2. **Stage it in stills** with keys that run to a moment (`intro=`, `end=<s>`, `endshot=<i>,<f>`), and solve each framing
   numerically (references/shots-and-framing.md).
3. **Light each shot** (its own exposure, its own lights for faces and exteriors), then **move the camera** on springs
   and arcs that end exactly where the next shot or the play lens begins (references/camera-motion-and-cuts.md).
4. **Film it**, count the cuts against the code, and check the first frames of every shot.

## Before a lit, shot scene is called done

- [ ] Board numbers matched within reason: median, p90, saturation, near-white share, channel ratios.
- [ ] Judged by eye against the board or the target look (references/looks.md) first; then its `look_color.py` floors
      read (they inform, never gate).
- [ ] Every light has a visible source; no global fill doing the lighting; shadows lavender, no black stains.
- [ ] Faces read in every shot: lens-facing side lit, not clipped (no channel at 253-255 over the face), no coloured
      light on the hands.
- [ ] No light inside or against its own fixture or a character; washes kept clear of decks; outside lamps not leaking
      through walls.
- [ ] Emissive and skies calibrated after the tonemapper; no dark overlays; no white glare discs on glossy beds.
- [ ] Every shot plays, framed on the subject, with the cut flag and three frames without motion blur after it.
- [ ] Close-ups from ~1.2 m+, eyes on the upper third, focused, nothing between lens and face.
- [ ] The intro ends on the play lens's pose; the HUD is gone before the ending; the result is over a live scene.
- [ ] Camera log smooth: no jolts, whips or lens-in-solid frames.
- [ ] Depth of field really renders if a shot racks focus (`r.DepthOfFieldQuality` not 0 in Config).
- [ ] Every event shot starts and lands on the live lens; frames cut-1..cut+1 of every shot end show the right lens.

## Reading a note about light or shots

| They say | Usually it is | Read |
|---|---|---|
| dull, bland, flat, no proper lighting | a global fill, no visible sources, one grade for every view | light-rigs.md, exposure-grade-and-atmosphere.md |
| too dark, navy, murky | exposure set by eye, physical camera exposure left on, practicals too weak | exposure-grade-and-atmosphere.md |
| too white, washed out, glare | a hot sun or bounce, lamps near surfaces, a sky light from a bright capture | light-rigs.md, character-lighting.md |
| faces washed out or black | lamps' bounces on the face, lights aimed at where the face is not | character-lighting.md |
| fire or neon looks wrong | additive cards, uncalibrated emissive, no mount | practicals-fire-and-emissive.md |
| weak neon, no rim, night doesn't read as night | no target look: grey grade, one sign, front fill flattening the backlight | looks.md |
| sky looks bad | flat cloud plane, stretched texels, wrong UV convention, uncalibrated emissive | exposure-grade-and-atmosphere.md |
| camera weird, jitter, zoom | raw targets, a boom that snaps, an ease that starts at full speed | camera-motion-and-cuts.md |
| shot looks off, face cut, empty frame | framing by eye, subjects posed a frame late, a centroid aim | shots-and-framing.md |
| a movie with cuts, shots have no reason | shots that do not start and land on the play lens, motion not caused by the event | camera-motion-and-cuts.md §4c |
| rack focus does nothing | `r.DepthOfFieldQuality=0` in Config | shots-and-framing.md §7 |
| night street flat, no wet look | no SSR, no capture, mixed roughness | light-rigs.md §6b |
| tunnel grey inside or white at the exit | sky light not faded, eye adaptation speeds | light-rigs.md §10, exposure-grade-and-atmosphere.md §2b |

## Scripts

- [scripts/face_light.py](scripts/face_light.py): per face shot of a film, the lit side, the median, the clipped share, the eye
  sockets and the background, from a log of where the eyes and chin are on screen.
- [scripts/flame_preview.py](scripts/flame_preview.py): a flame card's material maths rendered offline through an ACES fit, on
  your textures or procedural ones, to tune colours as final pixels.
- [scripts/look_card.py](scripts/look_card.py): draws the Look card under the compatibility and last-5 rules and keeps the ledger.
- [scripts/look_measure.py](scripts/look_measure.py): median, p90, saturation, near-white share and blue/red per still,
  with a numbered contact sheet, to tune against the board or the no-board bands.
- [scripts/reference/](scripts/reference/README.md): one game's shot solver and framing-aware camera-log check, to adapt.
- The camera and cut checks (`cam_smooth.py`, `check_cuts.py`) are in `ue-visual-quality/scripts/`; the clip checks
  (cut reasons, exposure, camera jumps, focus, look colour, `run_all.sh`) and the logs a game writes for them are in
  `ue-visual-quality/scripts/checks/`.

## Reference files

- [references/looks.md](references/looks.md): target looks (golden hour / backlit, neon in rain, night under neon):
  intent, palette and shares, saturation, hue spread, rim:fill and key:fill, what glows, darks, failures, check args.
- [references/light-rigs.md](references/light-rigs.md): scene rigs with numbers: exteriors, low sun and backlight, noon
  shadows, time-of-day changes, streetlights, dusk, night, interiors, neon, wet streets and rain, tunnels, cockpits,
  iso and toon sets.
- [references/exposure-grade-and-atmosphere.md](references/exposure-grade-and-atmosphere.md): measuring the board,
  manual exposure, the grade, bloom, motion blur, fog, sky, clouds and backdrops.
- [references/character-lighting.md](references/character-lighting.md): channels, key and fill, face close-ups, hands,
  first-person rigs, skin under light.
- [references/practicals-fire-and-emissive.md](references/practicals-fire-and-emissive.md): fixtures and mounts, fire,
  neon, signs, flashes, lightning, steam and emissive calibration.
- [references/shots-and-framing.md](references/shots-and-framing.md): shot lists, titles, intros, endings, tableaux,
  close-ups, numerical framing, depth of field.
- [references/camera-motion-and-cuts.md](references/camera-motion-and-cuts.md): springs and followers, chase lenses,
  booms, cuts, glides, slow motion, captions and measuring the camera.
