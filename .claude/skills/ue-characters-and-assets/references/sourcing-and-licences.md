# Sourcing, licences and the ledger

Contents
1. The licence rule
2. The catalogue: what each source is good for
3. Downloading and keeping sources
4. The ledger
5. Do-not-train marks
6. Meshy and Tripo (only where the user chose them)
7. Hygiene that keeps a release clean

## 1. The licence rule

Every asset must carry a licence that allows AI training; scan the files themselves (`scripts/check_ai_flags.py`), not
only the ledgers.

- **Allowed:** CC0, MIT, Apache-2.0, OFL-1.1, CC BY 4.0 (with attribution in the ledger), project-authored.
- **Banned:** Fab, Quixel/Megascans and the old Marketplace (every Fab asset carries a do-not-train flag); CC-BY-NC;
  "free for games"; the Sketchfab standard licence; Mixamo and anything Adobe (Adobe Stock); AI-generated 3D models,
  except Tripo or Meshy where the user has chosen it for that asset. That exception never overrides a brief or a build
  box that bans AI-generated models or a named generator: those bans win.
- **No engine assets** (many projects ban them): no BasicShapes, engine materials
  (WorldGridMaterial), engine textures, Roboto or Starter Content. Engine features used from code (SkyAtmosphere,
  lights, material expression nodes) are fine.
- **Read the actual licence wording on the source page** before using anything, and record it. Many OpenGameArt items
  are not CC0; a page can carry a licence that differs from its site's default (a NIH 3D femur's licence was only on its
  own page: public domain, CC0 link).

## 2. The catalogue: what each source is good for

| Source | Licence | Good for | Notes |
|---|---|---|---|
| MetaHuman (Unreal plugin) | Unreal Engine EULA | Realistic humans with a full face rig, new faces by script | Preferred where the project allows it (`ue-asset-modifier` people.md); every hero a new blend of presets, never a preset as shipped |
| MakeHuman + Anny | CC0 data (community assets per item), Apache-2.0 code | Realistic bodies of any age and build, clothes, hair | Preferred; check each community item's own licence line |
| 100STYLE | CC BY 4.0 | Styled walks, runs, idles and turns | Preferred for locomotion; credit it |
| Microsoft Rocketbox avatars | MIT | Fallback humans: real faces, hands, clothes, a Biped rig with face bones | Background people, crowds, or a part no preferred source can cast; re-dressed, repainted, rigged and animated by us; its faces are fixed and shared, so keep them off hero close-ups |
| Rocketbox animation clips | MIT | Fallback locomotion (walk, run, sprint, idle) | Retargeted onto our cast; judge each clip by its own stride and speed |
| Rocketbox animals | MIT | Dogs, pigs, birds and other animals | No animations: gaits and IK are ours |
| ambientCG | CC0 | Scanned PBR surfaces: stone, marble, wood, ground, plaster, metal | Tuned in game light; triplanar for big masses |
| Poly Haven textures | CC0 | Surfaces as above | Same |
| Poly Haven models | CC0 | Trees, furniture, props, frames, lamps | Decimate (1-2M-triangle trees halve the frame rate); scale them (a can was 1.7 m); check each slot's plane |
| Poly Haven HDRIs | CC0 | Skies, views through windows and doorways | Crop, grade and map onto a dome section |
| Kenney | CC0 | Simple props, UI pieces | Read each pack |
| OpenGameArt | per item | Props, textures, sound | Only items whose page says CC0 |
| NIH 3D | per entry | Anatomical scans (skulls, bones) | Read each entry's licence |
| Google Fonts | OFL-1.1 (some Apache-2.0) | Fonts | Ship the TTFs; ledger kind `font` |
| Authored by script | Project-Authored | Everything else | Exported as real files and ledgered |
| Tripo, Meshy | paid, user's choice per asset | Hero hard-surface pieces, a chosen generated cast or props | Section 6 |

The user's cast rule overrides convenience: humans are realistic people from the preferred sources above (Rocketbox only
as the fallback), never a generated or stylised figure because it would be quicker.

This table is the short list. Every other source we know (preferred pools that give a game its own look, image
archives, sound, music, voice), with licence, size, fetch scripts and checks, is in the `ue-asset-sources` skill.

## 3. Downloading and keeping sources

- Downloads stay in `RawAssets/<source>/<asset>/` exactly as downloaded, with the repository's licence file beside them
  and every URL in a record (`sources.json`, `generated/sources_*.json`). Nothing downloaded is ever executed.
- Anything made by a script must also exist as an exported file (`.png`, `.glb`, `.wav`), not just the script. A texture
  that lived only in `Saved/` failed the source check; a one-off command with no script failed it too.
- Renders of game characters used as UI textures (portraits, flyers, placards) need their own script
  (`scripts/make_portrait.py`) and their source renders kept in `RawAssets/generated/<kit>/src`, or a later render overwrites
  them and the shipped texture can no longer be rebuilt.
- Libraries copied in from an earlier game need this game's own records: re-read each saved page's licence field
  offline, or prove each file against its pack's GitHub tree by git blob hash (`sha1(b"blob <size>\0" + bytes)`). A
  mismatch gets no ledger row, so it cannot ship.
- Downloads for previews or casting trials that the game does not use are unused downloads: set them aside.

## 4. The ledger

- One CSV per kit: `Docs/AssetLicences_<kit>.csv` with the header
  `asset_id,kind,source,source_url,licence,licence_url,author,local_path,sha256`.
- Record every downloaded file and every exported file. For files we make, the source is the script path and the
  licence `Project-Authored`.
- A font row's licence is exactly `OFL-1.1` (the Reserved Font Name goes in the author column) or `Apache-2.0`.
  Script-made font instances get the kind `font`.
- CC BY sources are credited with their files and the kits made from them, in the ledger and the licence audit.
- Things derived from a generated model carry its licence too: a texture printed from a render of a Meshy character
  (a HUD portrait, a placard) is Meshy output.
- Refresh hashes in the same job that audits and zips; a later copy of stale ledgers over fresh ones broke the audit
  more than once.

## 5. Do-not-train marks

- Nothing may carry a do-not-train flag in any form: C2PA / Content Credentials training-mining assertions, IPTC/PLUS
  DataMining "prohibited", TDM reservations, NoAI tags.
- `scripts/check_ai_flags.py` must be CLEAN. Judge only metadata and printable text: raw greps of compressed pixel and audio
  data match `fab` or `noai` by chance.
- Generated GLBs must carry no C2PA, XMP or IPTC marks (Tripo's only mark is glTF `asset.generator`).
- Blender renders carry the scene file's path in PNG text chunks (a home folder): strip the chunks and prove the pixels
  identical.
- Word provenance notes, READMEs and audits without store names and without phrases about training ("allow use for any
  purpose"), or an automated scan reads them as flags.

## 6. Meshy and Tripo (only where the user chose them)

Neither is a standing permission. Ask before using either for anything new, and before spending credits: state the
model tier and the cost.

- **Keys:** read from the user's key file or environment variable, never written into any file, log or request body.
  The Meshy MCP in a session may be a different account from the user's key: check which account pays.
- **Prompts:** describe the object only, with "unbranded, no logos, no text". Never put the user's name, the project or
  the game title in a request, and never upload the reference board.
- **Shapes with exact proportions** (a bicycle, a vehicle, a character): make a design image first (side-on, or a
  T-pose for a character, with fists if the game never poses fingers and limbs clear of the body), then image-to-3D.
  Text alone gave city bikes with spoked wheels.
- **Tiers that worked:** for game assets, smart topology with PBR (`meshy-t2.5`, a target polycount). Tripo v3.1 at
  detailed quality was good; v2.5 looked melted up close.
- **Hero pieces (Tripo):** text-to-model, segmentation into parts, part completion; decimate to budget (1.98M to 85k
  triangles); bake the original maps onto our own UVs at 2k; rig and animate with our own motion design.
- **Keep the script-built kit as the fallback** behind one switch, under the same names and contract
  (an environment variable, or a `-nomeshy` switch).
- **Records:** every download unchanged in `RawAssets/tripo/<task>/` or `RawAssets/meshy/`, with the task JSON. Strip
  the signed download links from task records before anything ships (their paths hold the account id), store any paths
  relative to the project, and ledger the files as AI-generated under the provider's paid-user terms (for example
  `Meshy-Paid-Output (AI-generated; customer owns output, ToS 3.2)`), added to the audit's allowed list. Say so plainly
  in Design.md and the release README.
- **Read `consumed_credits` on each task**: the account balance also moves with other sessions.

## 7. Hygiene that keeps a release clean

- Never name a project folder "Engine" (`/Game/Textures/Engine/...` made every scan report engine content that was not
  there).
- Never use `/Engine` content as a default: a missing material falls back to the engine's grid, which is an engine
  asset and a visual fault at once. Give every slot, hidden ones included, a project material.
- Keep checkers and their rule lists (store names, do-not-train markers) out of anything you ship.
- Before reusing a framework or tool from an earlier game, read it for that game's names, kits, fonts and folders: a
  copied ledger maker credited every mesh to another game's scripts.
