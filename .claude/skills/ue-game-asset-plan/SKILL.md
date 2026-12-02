---
name: ue-game-asset-plan
description: >-
  Start here for every new Unreal Engine game, before any asset is fetched, generated or built. Reads what the game is
  (the brief or pitch and what it says matters most, the reference board, the project's rules and the user's
  notes), writes a game profile (camera, nearest view distance, style, setting, cast, palette, project rules), lists
  every asset the game needs by role (hero, close, mid, background) and picks for each the source that fits this game
  and the modification it needs, from the asset sources catalogue, the asset modifier tools and the upgrade tools. A
  checker fails sources that clash with the game's style, stock pieces in close-ups without a new look, colourless
  prints, wrong casts, unread licences and paid generators without the user's yes. Use it when starting, planning,
  pitching or taking over a game, when its brief, board or style changes, when the user asks which assets, sources or
  tools to use, and when someone says the assets do not fit, clash, or look stock.
---

# Asset plan: from the game to its sources and tools

A game looks like itself when every asset is chosen for it: the right source for its style and era, the right
modification for how close the camera gets, and one consistent world. This skill makes that choice deliberate. It
turns the game's brief into `Docs/asset_plan.md`, a table of every asset with its source, its modification and the
skill that builds it, and checks the table against the source catalogue before anything is downloaded.

The project's own rules win (its CLAUDE.md, the brief, the user's choices). When they ban a source or a tool, the plan
follows them.

## The steps

1. **Know the game.** Read everything that says what the game is: the brief or pitch
   and what it says matters most on screen, the reference board, the project's CLAUDE.md and asset rules, and every note
   from the user. Copy [templates/asset_plan.md](templates/asset_plan.md) to `Docs/asset_plan.md` and fill in the
   profile. Mark anything inferred as "assumed". Ask the user only what the files cannot answer and the plan depends on:
   usually whether MetaHuman is allowed and whether paid generators may be used. With no one to ask (an
   unattended run), don't wait: assume no paid generators, and MetaHuman unless the project bans engine content; mark both
   "assumed" and go on. Draw the game's **look card** now
   (`ue-lighting-and-cinematics`, its "Look card" section and `scripts/look_card.py`) and name the **target look** (the
   board, or a section of its `references/looks.md`): the palette pair and time of day are what every surface and
   colour below is chosen to sit in, and the style key must agree with them. Name the **biome** for any outdoor game
   (climate, plant life, signature species): plants are picked by it, not by what a library calls "jungle".
2. **Load the context.** Read these before choosing:
   - [references/style-guide.md](references/style-guide.md): per style, what fits and what clashes, and which
     modification fixes which situation.
   - `ue-asset-sources` and its `references/catalogue.md` (the sections for the kinds the game needs): every source,
     what it holds, its licence, how to fetch it.
   - `ue-asset-modifier`: the tools that turn a fetched model into the game's own (surface, colour, wear, shape,
     style, size, budget, variants, people).
   - `ue-characters-and-assets`: the quality bar and the build pipeline for characters and props.
   - `ue-game-tools`: the upgrade tools (grips, physics reactions, collision, remeshing, Material Maker, sound).
   - `ue-lighting-and-cinematics` (look card, `references/looks.md`) and `ue-visual-quality` (the review loop and the
     clip checks): how the game will be lit and judged, so assets are chosen for that light.
3. **List every asset by role.** Walk the game loop and the shots: the player and the cast, creatures, the objects the
   player handles, hero props, the set and its dressing, surfaces, sky, images (posters, paintings, signs), UI and
   fonts, motion, sound, music and voice. Give each a role:
   - **hero**: the player character, bosses, the signature objects, anything in a close-up, title or ending, or filling
     more than about a fifth of the screen height;
   - **close**: seen within about 3 m of the play camera, or handled;
   - **mid**: in the play space at about 3-15 m;
   - **background**: further away, or filler seen briefly.
4. **Pick a source per row.** Run `python scripts/check_asset_plan.py --style <style>` (add `--kind prop` for one
   kind): it lists, per kind, the sources that fit the style (preferred first), the ones that fit only after a style
   pass, and the ones to avoid with the reason. Take the first source under "use" that holds the thing. Hero and close
   rows come from preferred sources; fallback libraries are for mid and background rows, or get a new look. Say in
   Notes why the source fits this game.
5. **Pick the modification per row** from the style guide's "Approach by situation" table: size, budget, surface,
   weather, style pass, variants, or none. Write it as the step that makes it, with its script or tool
   (`restyle_asset.py --hue -20 --weather grime`, `mm_batch.sh <graph>`, a Material Maker graph): a look described
   only in words does not clear a FAIL. The skill that builds it goes in the Skill column.
6. **Check the plan.** `python scripts/check_asset_plan.py Docs/asset_plan.md` until it prints `PLAN_OK`. Fix every
   FAIL. Fix each WARN or answer it in Notes. When the project's own rules decide a warning (its house cast, kits
   authored by script), name its key (printed in brackets) in the profile's `Overrides` line with the reason; it then
   prints once as OVERRIDDEN. FAILs cannot be overridden.
7. **Build row by row** with the named skills. Preview looks before baking (`ue-asset-modifier`), ledger every file
   at download time, and set Status as rows finish: a done row names the file it made (`RawAssets/generated/...glb`),
   and the check FAILs it while that file is missing. When a row changes, change the plan first and run the check again.
8. **Judge the whole set.** Against the target look, in engine light, from the play camera, put the hero assets side by side: one world, one
   scale, one palette, and nothing that reads as a stock piece. Fix by changing the plan, then the asset.

## Rules

1. **Plan before fetching.** No asset is downloaded, generated or built before its row exists and the check passes.
2. **The game decides, not the library.** Choose by the profile (style, era, camera distance, cast), never by what is
   quickest to download.
3. **Preferred sources for anything the camera dwells on.** A fallback library piece in a hero or close role gets a new
   surface, wear and, for heroes, a shape change; otherwise pick a preferred source.
4. **One world.** Every source must fit the style key, or pass through a style pass that makes it fit. Photoreal scans
   beside a pastel toy kit read as a mismatch; fix one side or choose again.
5. **Mix sources.** One source carrying most of the 3D assets makes the game look like that source.
6. **People follow the cast rule.** Realistic games cast from the preferred people sources (MetaHuman where allowed,
   MakeHuman with Anny); Rocketbox is the fallback for crowds and background people, or a part nothing else can cast,
   with the reason in Notes. Stylised games use stylised people.
7. **Licences are read, not assumed.** The Licence column holds the wording from the item's own page.
8. **Paid generators only with the user's yes**, per asset, with the credits stated; write "user yes" in Notes after
   they agree. Check the account's credits before the plan counts on a generator (motions, rigs, retextures): a plan
   built round clips that cannot be paid for stalls half way.
9. **The plan is the handoff.** A later session reads `Docs/asset_plan.md` first and keeps it current.

## Done when

- [ ] The profile is filled from the brief and board; guesses are marked "assumed".
- [ ] The look card is drawn and the target look named; the style key agrees with them.
- [ ] Every asset the game shows or plays has a row: 3D, surfaces, sky, images, UI and fonts, motion, sound, music,
      voice.
- [ ] `check_asset_plan.py` prints `PLAN_OK`, and every WARN is fixed or answered in Notes.
- [ ] Each row's Status is done, names the file it made, and its files are in the ledger.
- [ ] The hero assets were judged together in engine light from the play camera.

## Files

| File | What it is |
|---|---|
| [templates/asset_plan.md](templates/asset_plan.md) | The plan to copy into `Docs/asset_plan.md`: profile fields and the asset table |
| [templates/example_plan.md](templates/example_plan.md) | A filled example for an invented game, passing the check |
| [references/style-guide.md](references/style-guide.md) | Per style: what fits, what clashes, people, motion, surfaces, sound and music; the approach by situation |
| `scripts/check_asset_plan.py` | `--styles`, `--style X [--kind K]` advice, and the plan check (standard library only) |
| `ue-asset-sources/references/sources.json` | The catalogue as data: tier, kinds, flags, styles each source fits or clashes with |
