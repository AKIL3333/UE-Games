---
name: ue-visual-quality
description: >-
  The visual-quality process for premium Unreal Engine 5.8 games: the quality bar, the
  stills-film-scan-fix loop, the gate before anything is shown, and the visual lessons from past games (flicker,
  lighting and look, characters and motion, camera and cinematics, set dressing and contacts, UI polish). Use it
  whenever you build, review, film or fix anything a player sees in one of these games: kit and level work, lighting
  or material tuning, character or animation work, camera and cinematic shots, HUD and menus, reviewing renders,
  stills or takes, and before showing a take or video to the user. Use it as well when the user sends a note or
  screenshot such as "flickering", "looks dull", "too dark", "washed out", "merging", "overlapping", "floating",
  "going into the ground", "camera weird", "jitter", "hands look weird", "stiff", "looks fake" or "low effort",
  even when they do not say "quality". Not for licences, packaging, audio or gameplay balance.
---

# Visual quality for our Unreal games

## Index: read only what the task needs

| Task | Read |
|---|---|
| Review a still, a take or a clip | "The loop" step 5 below, then references/review-loop.md §1 (stills), §3 (scans), §4 (looking, look-first order) |
| Judge a named look (golden hour, neon in rain, night) | ue-lighting-and-cinematics `references/looks.md` (the target), then review-loop.md §4 |
| Before showing anything | "The gate" below |
| Build freshness, filming a take | review-loop.md §2 |
| A fault: flicker, dull, passing through, floating, camera, UI | "Reading a user note" table below, then the one file it names |
| Which check or tool, and whether it gates | review-loop.md §9, §10 |
| Set up a game so the clip checks can run (the logs it must write) | `scripts/checks/README.md`, "Before the first film" |
| Run the clip checks on a take | `bash scripts/checks/run_all.sh <project folder> <clip number>` (the project, not `Saved/clips`); its table: `scripts/checks/README.md` |
| HUD text: out of its box, over other text, off screen | references/ui.md §3 (the per-frame layout audit) |
| A strobe at one moment (z-fighting, a one-frame flash) vs motion | `scripts/altscan.py` (the `strobe` row of `run_all.sh`), then references/flicker.md |

This is what "premium" means, how we make sure every frame meets it, and the rules that came out of each fault
found. Where the project's own CLAUDE.md, brief or build rules disagree, they win, and their other
standing rules (licences, no engine assets, muted and offscreen runs, one Unreal per project) still apply.

Why this matters: a film is watched frame by frame and must look premium on the first showing. Every rule below
exists because a fault reached a viewer once and cost a take or a review.

## The bar

Think as a senior game developer, art director and cinematographer together. The bar has zero tolerance for:

- **Flicker** of any kind: z-fighting, shimmering thin lines, strobing repeats, popping particles, lights switching.
- **One thing passing through another**: hands in bodies or props, feet in the ground, the lens through a wall.
- **Floating or sunken** props, characters and dressing.
- **Frozen poses**, stiff or sliding motion, snaps, teleports, camera jolts.
- **AI-slop shapes**: blobby, primitive or code-made boxes and ellipsoids; plastic, doll-like people.
- **Dull and fake**: flat even light, bare backgrounds, empty scenes, everything one colour.
- **UI faults**: text on text, panels cutting panels, the HUD over the ending, the score shown twice.
- **Dark film overlays**: no veils, vignettes, CRT borders, scanlines or grain over the picture.

What we build with: sun, sky light, SkyAtmosphere, fog, hand-placed lights, tuned materials, a colour grade built in
C++, and Lumen with hardware ray tracing where the GPU allows it (the hand-built rigs are the fallback); no engine
assets; no PostProcessVolume. On a Lumen take, check the first frames after every cut: reflections settle over 1-2 frames.

## How quality is ensured: the loop

1. **Set the target from the reference board.** A board the user shared is the target, not "realistic" in general.
   Measure its pixels before tuning anything (median and p90 brightness, saturation, share of near-white pixels,
   channel ratios) and measure every take's key frames with the same numbers.
2. **Build to quality from the first kit, and pick each asset for its role.** A hero needs a design made for its part,
   not a pack piece made for something else: an enemy design used as the hero and a mannequin used as a person both
   lost the shots they were in. Real scans and CC0 sources, never code-made primitives, even under a
   deadline. Model the rest in Blender at real sizes with bevels, wear and baked AO. Before anything is imported,
   look at Blender contact sheets yourself and run the geometry checks on every kit: overlap (z-fighting), floating
   parts and face normals. Details: [world-and-contacts.md](references/world-and-contacts.md).
3. **Tune with stills before filming.** Framing, materials and lighting are decided on stills from the lenses that
   really play (title, intro, chase, ending), at the same exposure as play. Build stills keys that override
   lights, grade, materials, lens and hidden meshes, so one run compares a dozen looks.
4. **Give every visual fault a per-frame check.** If a fault can come back, autoplay measures it every frame on the
   drawn result (`<P>_PROBLEM <name>`), prints the worst value in the result line, and is proved to fire on the old
   code (`-<p>old<thing>`) before anyone trusts its zero.
5. **Film, look, then scan.** Film offscreen, muted, with the game's recorder (`scripts/reference/FilmRecorder`, or a frame-exact screen recording). Make contact sheets of every phase
   and **judge them by eye against the target look first**: the board, or for a named look its section in
   ue-lighting-and-cinematics `references/looks.md` (intent, palette, what must glow, how dark the darks go). Write one
   line: does it read as that look, and if not, what is missing. **Then read the checks**: the look's `look_color.py`
   saturation and hue floors, the frame scan and the flicker scan, and full-size crops of faces, hands, props and every
   contact point. A check that passes never overrides a "no" by eye: in testing, takes that passed every check
   still lost by eye on weak neon, a weak rim and nights that did not read as night. **Judge motion in motion**: watch
   each shot window played back (or a 10 fps strip of it), not only three stills; stills hid most of what camera moves
   gained or lost, and a 10 fps strip still misses one-frame faults, which `scan_frames.py` finds. Recipes and tools:
   [review-loop.md](references/review-loop.md).
6. **Fix the target before refilming.** When a take fails by eye, first write down what the target is missing (in the
   look, the shot list or the rig), then change the build. Refilming without a clearer target repeats the same take at
   full cost.
7. **Fix by measurement, not by guessing.** Find the user's crop in the film by template matching. Isolate the cause
   with switches on a short probe of the same frame window, changing one thing at a time. Again and again a
   confident first guess changed nothing (lights for a geometry strobe, a material for a missing usage flag).
8. **Refilm and re-check what the fix touched.** A fix brings new faults: lowering a lens finds new props, moving a
   seat breaks an intro glide, a new rule reshuffles every run. After any change to the set, cast, lighting or
   dressing, refilm every shot that sees it.
9. **Report honestly.** Say what was checked, how, and what still shows. Never call something fixed without a filmed
   check. Never show a build that has not been through this loop.

Standing rule: once a build succeeds, film straight away. Skip the test suite between
fixes unless they ask for it. The film's own result line still reports game and UI problems (0 and 0 is the bar).

## The gate before showing anything

Do not show a take until every line holds:

- [ ] Every frame is in the film: the PNG count matches `frames.csv` (the in-game recorder) or `exact.py` reports
      `skips=0` (a screen recording); the build said `Result: Succeeded` **and** `scripts/checks/build_fresh.py
      <project> --since <build start>` passes (module newer than every source file and than the build start, no
      makefile copied from another project). "Succeeded" alone has been a no-op build.
- [ ] The film's result line: 0 game problems and 0 UI problems, with every visual check's worst value under its bar.
- [ ] A world built by code: its builder's last line reads `problems=0`. It counts every mesh or variant not found,
      every piece it could not seat on the ground, and every camera key closer to the ground than its clearance. Fix
      the world before filming: floating bushes and a lens inside a slope show in every take
      (`ue-game-tools` `references/pcg-notes.md`). A set placed by hand: check the same three things on crops and
      along the camera path.
- [ ] `scripts/scan_frames.py`: no single-frame glitches left unexplained (a real cut is the only allowed jump).
- [ ] `scripts/flicker_scan.py` with only the HUD's own rectangles masked (`--mask`), at 32 px and at 8 px blocks: no block over 3, nothing over 1.5 that
      persists across a window, unless you have looked at it and know what it is. It informs; it doesn't gate on content
      moving past the lens (review-loop.md §10). Rain or window grids under a moving lens: scan with
      `scripts/flicker_scan.py --thin 5` and read `worst_raw` beside `worst` (review-loop.md §3).
- [ ] Contact sheets of every phase looked at beside the board: title, intro, play, every cinematic, ending, result.
- [ ] Contact sheets judged by eye against the board or target look (looks.md) before the checks were read; then the
      look's `look_color.py` saturation and hue floors read (informs, never gates; `rim_ratio.py` is dropped until it
      uses a silhouette mask). Which checks gate and which inform: review-loop.md §10.
- [ ] Any rack focus: DoF is on in the running config and the near subject is sharp on a full-size crop before filming.
- [ ] Full-size crops of every face, hand, held prop and contact (feet on ground, hands on grips, props on surfaces).
- [ ] Every shot in the code plays in the film (count cuts against the shot list in code, not against its length).
- [ ] The HUD is fully gone before the first ending shot; the score shows once; no menu cursor in the film.
- [ ] No dark overlays, no engine grid material (log has no `Default Material will be used in game`).
- [ ] The video starts at the main menu, shows one continuous run to the result, and meets the length and
      size the brief asks for.

## Reading a user note

Notes come short and mid-build ("god flickering", "hands weird"). Check the screenshot is from this game first,
acknowledge, add it to the to-do, find their exact frame by template matching, fix the cause, and confirm it on film.

| They say | Usually it is | Read |
|---|---|---|
| flickers, shimmers, panel or line flickers, crawling | coplanar faces, sub-pixel detail, a light inside what it lights, particles, repeats moving too fast | [flicker.md](references/flicker.md) |
| dull, bland, too dark, too white, washed out, plastic, grey | flat or global fill light, wrong exposure, no visible sources, material faults (metal, subsurface, gloss) | [lighting-and-materials.md](references/lighting-and-materials.md) |
| merging, overlapping, passing through, going into | the check tests a stand-in (circle, bone point, plan box) rather than the drawn mesh | [world-and-contacts.md](references/world-and-contacts.md), [characters-and-motion.md](references/characters-and-motion.md) |
| floating, in the ground, sunk | placement by plan height or a physics trace that never hit; a face-down floor | [world-and-contacts.md](references/world-and-contacts.md) |
| hands weird, stiff, glitching, feet sliding, head shakes | IK and grips, gaits by phase instead of planted feet, re-chosen poses every frame, sub-6 Hz rule broken | [characters-and-motion.md](references/characters-and-motion.md) |
| camera weird, jitter, zoom, jump, blur | raw targets without springs, a boom that snaps, a cut without the cut flag, focus left behind | [camera-and-cinematics.md](references/camera-and-cinematics.md) |
| text overlapping, faded card, low contrast, HUD in ending | painters audited per group, layers, veils, fixed offsets that break at 4:3 or large text | [ui.md](references/ui.md) |
| looks fake, low effort, origami, mannequins | primitives, painted-skin scans, faceted authored pieces, empty scenes | [world-and-contacts.md](references/world-and-contacts.md), [characters-and-motion.md](references/characters-and-motion.md) |

## Principles that keep coming back

These cut across every topic. When a fault is new, start here.

- **Measure the drawn thing, not the rules' stand-in.** Most "merging" and "floating" faults passed checks that
  tested a circle, a bone point, the plan's height or a 2D footprint while the real mesh was somewhere else. Skin
  the mesh, read the real triangles, trace the visible ground.
- **A check that has never fired proves nothing.** Prove each one on the old behaviour (`-<p>old<x>`) and record
  "N before, 0 after". A check must not share the shortcut it is meant to catch (a row of circles cannot catch box
  corners). A result line must read the audit's real counters, never a placeholder.
- **Review from every lens that plays, at the user's zoom.** A fault no play lens sees will be seen by the ending's
  crane, the title's low lens or the departure. Look at vehicles from behind and below, sets from the ending's lens,
  hair from above, hooded figures as silhouettes.
- **Everything that follows something eases.** Cameras, lenses, look-ats, steering, leans, UI: critically damped
  springs stepped exactly, or acceleration-limited followers. Exponential eases start at full speed and jolt.
- **Nothing appears, disappears or moves in a single frame.** No `SetVisibility(false)` on screen, no teleporting
  correction, no state that flips for one frame, no light that switches without a rise.
- **Keep motion under the film's limits.** Procedural oscillations under about 6 Hz; repeated bars, spokes and
  stripes moving under half their spacing per frame (a fifth to be safe).
- **Solve framings and fits numerically.** Project heads, hands and landmarks through candidate lenses; ray-cast the
  surface under a prop; measure a garment against the posed body. Then confirm on a still.
- **Copied code carries the old game.** Shot lists, path roots, map names and checkers copied from another game check
  the wrong things. Grep for the old names.

## Scripts

`scripts/reference/FilmRecorder.h/.cpp` is the in-game recorder: every frame as a PNG, and the clip logs the checks
read. [scripts/README.md](scripts/README.md) lists the review tools this skill ships (frame and flicker scans, contact
sheets, crop grids, cut, camera and pose checks, probe scoring, the comment-code check, the video encoder), how to run each
and the log lines the game must write for them. The geometry checks (overlap, floating parts, facing, the path and footprint
audits, the ground grid, GLB checks, portraits) live in `ue-characters-and-assets/scripts/`, the face-light and flame tools in
`ue-lighting-and-cinematics/scripts/`.

## Reference files

Read the one that matches the work in hand; each has its own contents list.

- [references/review-loop.md](references/review-loop.md): stills, filming, scanning, probing, proving checks, and
  which shipped script does each job, and which checks gate a take and which only inform.
- [references/flicker.md](references/flicker.md): every flicker and strobe cause we have met, by family, with fixes.
- [references/lighting-and-materials.md](references/lighting-and-materials.md): light, exposure, grade, sky, fire,
  materials, skin, emissive and colour traps.
- [references/characters-and-motion.md](references/characters-and-motion.md): scanned humans, clothes, hair, faces,
  hands and held props, gaits and feet, contact checks, creatures and enemies.
- [references/camera-and-cinematics.md](references/camera-and-cinematics.md): chase lenses and booms, close-ups,
  cuts, staging intros, endings and tableaux.
- [references/world-and-contacts.md](references/world-and-contacts.md): asset realism, solid and facing geometry,
  overlap and floating audits, ground height, set dressing for the lens.
- [references/ui.md](references/ui.md): UI kit, layout audit, layers, HUD against the ending, captions and fonts.

When the default way cannot meet the bar (fingers through a held prop, a character that ignores hits, props balls fall
through, judder from a shared GPU, crackle in the sound), the upgrade tools and their measured checks are in the
`ue-tool-*` skills (indexed by `ue-game-tools` where installed; use the ones you have): Control Rig
grips (after Rigify), Physics Control, CoACD, frame-exact filming, the crackle and click checks, Unreal Insights.
