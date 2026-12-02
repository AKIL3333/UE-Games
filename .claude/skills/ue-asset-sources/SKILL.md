---
name: ue-asset-sources
description: >-
  Where to get models, scans, characters, textures, images, sound, music, voice and fonts whose licences allow AI
  training, for Unreal Engine games: every source we know (preferred sources for anything the camera dwells on, and
  fallbacks), what each holds, its licence, how to fetch it by script, and what to refuse.
  Includes tested fetch scripts for Sketchfab (CC0 / CC BY with NoAI checks), BlenderKit CC0, Google Scanned Objects,
  Thingi10K, the Khronos samples, Smithsonian Open Access 3D and the Objaverse index. Use it whenever you plan,
  source or replace an asset, when a game's assets look stock or generic, when the user asks where to find a kind of
  asset or whether a source or licence is allowed, and before downloading anything. For a new game, plan its assets
  with ue-game-asset-plan first.
---

# Asset sources

This skill lists every source we know, with what is in each, where it fits in a game, its licence and how to fetch
it. Each source is marked **Preferred** (distinctive: the first choice for heroes, close-ups and anything that gives
the game its character) or **Fallback** (familiar stock libraries: fine for background and filler, and restyled when
seen close). The full list is [references/catalogue.md](references/catalogue.md).
To make one fetched asset into many different ones, use the `ue-asset-modifier` skill. For a new game, start with
`ue-game-asset-plan`: it reads the game, picks a source per asset from this catalogue and checks the choices.
[references/sources.json](references/sources.json) is the catalogue as data (tier, kinds, which styles each source
fits or clashes with); keep it in step with the catalogue.

The project's own rules win (its CLAUDE.md, the brief, the user's choices). When a project bans a source this skill
lists as usable, follow the project.

## The licence rule

- **Usable:** CC0, public domain, MIT, Apache-2.0, BSD, OFL-1.1, CC BY 4.0 / 3.0 (credited in the ledger).
- **Refused:** NC, ND, share-alike (unless the project allows it), store licences, "free for games", editorial, and
  anything with a do-not-train mark (NoAI tags, TDM reservations, C2PA training assertions).
- **Read the licence on the item's own page.** Sites mix licences, and a licence can change after an index was built.
- **Refuse brands, logos and other people's characters** under any licence: car makes, product packaging, film, TV
  and game characters, replicas of game props.

## Pick a source by need

| Need | Preferred | Fallback |
|---|---|---|
| Props, furniture, everyday objects | Google Scanned Objects (unbranded), Khronos samples, BlenderKit CC0, GitHub asset repos, Objaverse CC0, Poly Pizza, KayKit | Poly Haven, Kenney, Quaternius |
| Statues, relics, museum pieces | Sketchfab CC0 museum scans, Smithsonian 3D, Thingi10K busts and sculptures | — |
| Buildings, ruins, houses | BlenderKit CC0 (scanned houses, temples), Smithsonian (buildings), Thingi10K (castles), PCG skills | Kenney, Quaternius kits |
| Vehicles, aircraft, spacecraft | Smithsonian (Wright Flyer, Bell X-1, Apollo 11), NASA 3D | Kenney, Quaternius |
| Humans | Realistic: MetaHuman (if the project allows), MakeHuman community + Anny bodies. Stylised games: 100Avatars, KayKit | Rocketbox |
| Motion (walks, idles, actions) | 100STYLE styled walks, Mesh2Motion clips | Rocketbox mocap, Quaternius animation library |
| Animals, creatures | Smithsonian and Sketchfab natural history, Thingi10K, Google scans toys | Rocketbox animals, Quaternius |
| Surfaces | Material Maker variants (procedural, any colour) | Poly Haven, ambientCG |
| Skies, space | ESA/Hubble, ESO, Solar System Scope, NASA | Poly Haven HDRIs |
| Paintings, posters, signs | The Met, SMK, Art Institute of Chicago, Smithsonian, Wikimedia | — |
| Sound effects | Wikimedia sounds, BigSoundBank (manual download only), Surge XT synthesis | Freesound, Kenney |
| Music | VSCO 2 CE, VCSL, SFZ Instruments, Iowa MIS samples, Scott Buckley | Kevin MacLeod |
| Voice | Kokoro, Chatterbox, Parler-TTS | — |
| Fonts | SIL OFL foundries beyond Google Fonts | Google Fonts |

## Fetching

All scripts print what they got and write `CREDITS.txt` (name, author, licence, URL) beside the files. Copy the lines
into the game's ledger.

| Source | Command |
|---|---|
| Sketchfab (one hand-picked model per call) | `python scripts/sketchfab_get.py search bronze vessel --cat cultural-heritage-history --license cc0`, then `python scripts/sketchfab_get.py get <uid> RawAssets/sketchfab` |
| BlenderKit free CC0 | `python scripts/blenderkit_get.py search temple`, then `python scripts/blenderkit_get.py get <assetBaseId> RawAssets/blenderkit` |
| Google Scanned Objects | `python scripts/open_pools.py gso list --grep POT`, then `python scripts/open_pools.py gso get <NAME> RawAssets/gso` |
| Thingi10K (Thingiverse) | `python scripts/open_pools.py thingi list --grep dragon`, then `python scripts/open_pools.py thingi get <thing id> RawAssets/thingi` |
| Khronos samples | `python scripts/open_pools.py khronos list --objects`, then `python scripts/open_pools.py khronos get Lantern RawAssets/khronos` |
| Smithsonian 3D | `python scripts/open_pools.py smithsonian list --grep flyer`, then `python scripts/open_pools.py smithsonian get <row> RawAssets/smithsonian` |
| Objaverse id check | `python scripts/open_pools.py objaverse lookup <uid>`, then fetch it from Sketchfab with `sketchfab_get.py` |

Setup: Python 3.10+; `pip install pyarrow` for the Smithsonian and Objaverse commands; curl for BlenderKit; a free
Sketchfab account's API token in `~/.config/sketchfab/token` (or `$SKETCHFAB_TOKEN`) for Sketchfab. Indexes are cached in
`~/.cache/open_pools` (`$OPEN_POOLS_CACHE`). The scripts never print a token.

## Rules

1. **Search wide, pick by eye, fetch one at a time.** Look at the thumbnail or a render before using anything; never
   bulk-download a search result.
2. **Ledger every file at download time**, with the licence wording from the page, not from memory or an index.
3. **Re-check indexed licences live.** Objaverse and other indexes are snapshots; licences change.
4. **Check scale and orientation on arrival:** print STLs are in millimetres, Google's OBJs are Z-up, some glTFs are
   tens of metres tall. `ue-asset-modifier`'s `restyle_asset.py --height` fixes size.
5. **Use a preferred source for anything the camera dwells on**, and give fallback-library pieces a new look with
   `ue-asset-modifier` so they do not read as stock props.
6. **Expect these fetch problems** (details in the catalogue): the Art Institute of Chicago API sits behind Cloudflare
   and refuses scripts (use The Met or SMK); The Met's search endpoint can fail from servers while
   `objects/<id>` works; Wikimedia's API returns 429 unless queries are about 8 s apart; BigSoundBank blocks scripted
   downloads.
7. **Paid and AI generators** (Tripo, Meshy, Rodin, Gemini) only with the user's yes per asset; plan and report credits.

## Done when

- [ ] Every downloaded file has a ledger row with source URL, author and licence wording from the page.
- [ ] No file is NC/ND/SA (unless allowed), from a banned store, or carries a do-not-train mark.
- [ ] No brand, logo or other people's character is visible on any asset at any distance the camera reaches.
- [ ] At least the hero and close-up assets come from a preferred source or have been restyled.

## Reference files

- [references/catalogue.md](references/catalogue.md): every source by kind (models, humans, animals, motion, surfaces,
  images, sound, music, voice, fonts, generators, banned stores), with licence, size, fetch route, checks, and whether it
  is preferred or a fallback.
- [references/sources.json](references/sources.json): the same sources as data, read by `ue-game-asset-plan`'s
  checker.
