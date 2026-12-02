# Asset plan

Copy to `Docs/asset_plan.md`, fill in, then run `check_asset_plan.py Docs/asset_plan.md`. Keep it current: later
sessions read it first.

## Game profile

- **Game:** <one line: what the player does, genre, core loop>
- **Read:** <the files this profile comes from: brief or pitch, board, project CLAUDE.md, user notes>
- **Camera:** <first person / third person / isometric / top-down / side>
- **Nearest camera distance:** <e.g. 0.4 m for first-person hands, 2.5 m third person, 15 m isometric>
- **Style:** <one key from `check_asset_plan.py --styles`, plus a few words>
- **Setting:** <place and era>
- **Biome:** <climate and plant life, with the signature species: e.g. temperate beech wood; tropical rainforest with
  buttress-root trees and lianas; desert scrub; none for interiors>
- **Palette and mood:** <colours, light, tone>
- **Look card:** <from ue-lighting-and-cinematics look_card.py: seed, rig, time, palette pair, key, fog, lens, grade>
- **Target look:** <the board, or a section of ue-lighting-and-cinematics references/looks.md>
- **Cast:** <realistic / stylised / none: who appears, ages, how many, crowds>
- **Creatures:** <animals, monsters, none>
- **MetaHuman allowed:** <yes / no: from the project's rules>
- **Paid generators:** <no / ask per asset>
- **Banned by the project:** <sources or tools the project rules out>
- **Budgets:** <triangles per hero and per prop, texture size>
- **Sound and music identity:** <what the game should sound like>
- **What matters most on screen:** <what the brief stresses about looks, characters, sound>
- **Overrides:** <none, or warning keys the project's own rules decide, each with the reason: e.g. rocketbox-face: the
  house cast is Rocketbox; one-source: kits are authored by script>

## Assets

Kinds: prop, plant, building, vehicle, statue, human, creature, motion, surface, sky, image, sound, music, voice, font, ui.
Roles: hero, close, mid, background. Modification: the step that makes it, with its script or tool
(`restyle_asset.py --hue -20 --weather grime`, `mm_batch.sh <graph>`), or "none". Status: planned, fetched, done; a
done row names the file it made (`RawAssets/generated/<name>.glb`).

| # | Asset | Kind | Role | Source | Modification | Skill | Licence | Notes | Status |
|---|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | | planned |
