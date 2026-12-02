# The source catalogue

Every source of models, textures, images, sound, music, voice and fonts we know of, what licence each carries, what is
in it, how to get it, and what to check. The project's own rules (its CLAUDE.md, the brief) win over this file; when they
ban a source listed here as usable, follow the project.

Contents
1. How to read this file
2. Preferred and fallback
3. 3D models and scans
4. Humans and characters
5. Animals and creatures
6. Motion and animation
7. Surfaces, textures and skies
8. Images, paintings and photographs
9. Sound effects
10. Music and instrument samples
11. Voice
12. Fonts
13. Generators (paid or AI, the user's choice per asset)
14. Not usable: stores and licences that ban AI training

## 1. How to read this file

- **Licence**: what the source page says. Usable for these games: CC0, public domain, MIT, Apache-2.0, BSD, OFL-1.1,
  CC BY 4.0 (and CC BY 3.0) with attribution in the ledger. Not usable: NC, ND, SA (share-alike) unless the project
  allows it, "free for games", "editorial", store licences, anything with a do-not-train mark (NoAI tags, TDM
  reservations, C2PA training assertions).
- **Per item** means the site mixes licences: read each item's own page, not the site's default.
- **Size** is roughly how many usable items there are. "Checked" items were downloaded, opened and rendered.
- **Fetch** says how to get files by script. Scripts are in this skill's `scripts/` folder.
- `sources.json` beside this file holds the same sources as data (tier, kinds, arrival problems, styles each fits or
  clashes with). Change both together.
- Every file goes into `RawAssets/<source>/<asset>/` untouched, with the page URL, author and licence wording in the
  ledger. Brands, logos and other people's characters are refused even under an open licence.

## 2. Preferred and fallback

Every source below is marked:

- **Preferred**: distinctive material that gives a game its own character. Use it first for heroes, close-ups,
  signature props, set dressing the camera lingers on, and the game's sound and music identity.
- **Fallback**: familiar stock libraries. Fine for background, filler and quick placeholders. When a fallback piece is
  seen close, give it a new look with `ue-asset-modifier` (new surface, colour, wear or shape).

When a preferred source has what the game needs, use it before a fallback. Unmarked rows are neutral: use them on merit.

| Kind | Preferred | Fallback |
|---|---|---|
| Props and objects | Google Scanned Objects (unbranded), Khronos samples, BlenderKit CC0, GitHub asset repos, Objaverse CC0, Poly Pizza | Poly Haven models, Kenney, Quaternius |
| Statues, relics, museum pieces | Sketchfab CC0 museum scans, Smithsonian 3D, Thingi10K sculptures, NIH 3D | — |
| Buildings | BlenderKit CC0, Smithsonian, Thingi10K, procedural (PCG skills) | Kenney and Quaternius kits |
| Vehicles and craft | Smithsonian, NASA 3D | Kenney, Quaternius |
| People | Realistic: MetaHuman (where allowed), MakeHuman community + Anny. Stylised games: 100Avatars, KayKit | Rocketbox |
| Motion | 100STYLE styled walks and idles, Mesh2Motion clips | Rocketbox mocap, Quaternius animation library |
| Animals and creatures | Smithsonian and Sketchfab natural history, Thingi10K, scanned toys | Rocketbox animals, Quaternius |
| Surfaces | Material Maker variants | Poly Haven, ambientCG |
| Skies | ESA/Hubble, ESO, Solar System Scope, NASA | Poly Haven HDRIs |
| Images, posters | The Met, SMK, Art Institute of Chicago, Smithsonian, Wikimedia | — |
| Sound | BigSoundBank, Wikimedia sounds, Surge XT synthesis | Freesound, Kenney, OpenGameArt |
| Music | Instrument samples (VSCO 2 CE, VCSL, SFZ Instruments, Iowa MIS), Scott Buckley, scored by the project | Kevin MacLeod, OpenGameArt |
| Voice | Kokoro, Chatterbox, Parler-TTS | — |
| Fonts | SIL OFL foundries beyond the most common Google Fonts families | Google Fonts defaults |

## 3. 3D models and scans

| Source | Licence | What is there | Size | Fetch | Check |
|---|---|---|---|---|---|
| **Poly Haven** models | CC0 | Photoscanned props, furniture, trees, rocks | a few hundred | polyhaven.com API (`api.polyhaven.com/assets?t=models`) | Fallback. Decimate trees (1-2 M triangles); check scale |
| **Kenney** | CC0 | Modular kits: city, castle, space, furniture, vehicles; simple and clean | thousands of pieces | kenney.nl packs (zip) | Fallback; very recognisable style, restyle it (ue-asset-modifier) |
| **Quaternius** | CC0 | Low-poly packs: nature, buildings, weapons, vehicles, animated characters | thousands | quaternius.com packs | Fallback; recognisable |
| **KayKit** (Kay Lousberg) | CC0 | Stylised dungeon, city, furniture, characters with rigs | hundreds of pieces | kaylousberg.itch.io / GitHub (github.com/KayKit-Game-Assets) | Preferred. Pieces arrive about 2.5x real size: scale each to a real measurement. Pastel toy style: next to photoreal scans it reads as a mismatch, so restyle one side or keep the game stylised |
| **Poly Pizza** | per model: CC0 or CC BY (archived Google Poly models are CC BY) | Low-poly models by many artists | thousands | poly.pizza (per model page) | Read each model's licence; attribution for CC BY |
| **OpenGameArt** | per item: CC0, CC BY, CC BY-SA, GPL, OGA-BY | Game art of every kind, quality varies widely | large | opengameart.org | Only items whose page says CC0 (or CC BY if the project allows) |
| **Sketchfab** | per model | Everything; quality from museum scans to junk | 700,000+ CC BY, a few thousand CC0 | API with a token: `scripts/sketchfab_get.py` | Only CC0 or CC BY; refuse models tagged `noai`/`no-ai`, NC/ND/SA, Standard and Editorial licences, paid models; download one hand-picked model at a time (Sketchfab terms), never loop over search results |
| **Sketchfab CC0 museum scans** (category cultural-heritage-history) | CC0 | Museum objects: armour, vessels, busts, statues, clocks, instruments, boats, thrones | several hundred good ones | `scripts/sketchfab_get.py search ... --license cc0` | Preferred. Many museum CC0 uploads carry a `noai` tag: refuse those. Often 1-15 M faces: search with a high face limit and decimate after. Accounts with many clean CC0 scans: WirtualneMuzeaMalopolski (Virtual Museums of Malopolska), clevelandart, TheHuntMuseum, ScottishMaritimeMuseum, arkeologiskmuseum, rmo_leiden. Flat objects (brooches, books, coins) often arrive standing on edge: lay them flat by their thinnest axis |
| **BlenderKit**, free CC0 models | CC0 (uploader's claim) | Buildings, scanned houses, temples, characters, robots, vehicles, creatures | thousands | Public search API, no account: `scripts/blenderkit_get.py` | Preferred. CC0 is the uploader's claim: refuse brands and IP (car makes, robot makers, film/game characters such as the Beholder, Clone Troopers, Gundam). Downloads need curl (the CDN rejects Python's urllib) |
| **Smithsonian Open Access 3D** (direct) | CC0 | Aircraft and spacecraft (Wright Flyer, Bell X-1, Apollo 11, Shuttle Discovery), fossils and skeletons, buildings, sea life, bronzes | 2,407 (2,125 of them bones; 282 other) | Objaverse-XL `smithsonian.parquet` lists direct GLB links on 3d-api.si.edu: `scripts/open_pools.py smithsonian` | Preferred. Big scans: decimate |
| **NASA 3D Resources** | NASA media, generally not copyrighted | Rovers, landers, telescopes, spacesuits, launch hardware | hundreds | github.com/nasa/NASA-3D-Resources | NASA insignia and logos are restricted: paint them out |
| **NIH 3D** | per entry (often CC0 or public domain) | Anatomy, bones, molecules, lab equipment | thousands | 3d.nih.gov | The licence is on each entry's page only |
| **Objaverse** (Sketchfab mirror on Hugging Face, `allenai/objaverse`, `objaverse-xl`) | per object, from Sketchfab | Same as Sketchfab, as bulk files | 3,456 CC0, 702,400 CC BY | `scripts/open_pools.py objaverse` (licence index + file mirror) | **Re-check each id live on Sketchfab**: licences change after the index was built (a sampled CC0 had become CC BY); brands pass word filters (a police car of a real make); quality very mixed |
| **Thingi10K** (research mirror of 10,000 Thingiverse files) | per thing: CC BY, CC0, public domain, BSD usable | 3D-print models: statues, busts, creatures, buildings, machines, toys | 602 things (~3,100 files) usable of 2,011 | Hugging Face `Thingi10K/Thingi10K`: `scripts/open_pools.py thingi` | Preferred. STL in **millimetres**, no colour (give it a material: ue-asset-modifier); multi-part prints load as one slice: pick single-body things; fan art is common (spaceships, TV characters): refuse. Thingiverse itself blocks scripted downloads; its full pool (2.2 M CC BY files) needs a Thingiverse account and API key |
| **Google Scanned Objects** | CC BY 4.0 (Google LLC) | Photoreal textured scans of household items and toys | 1,033, of which ~250 unbranded | Gazebo Fuel API, owner GoogleResearch: `scripts/open_pools.py gso` | Preferred. Most items are retail products with logos (shoes, ink cartridges, cereal, games): refuse those. Unbranded: wooden toy sets (names in CAPITALS), plain ceramics, cookware, pots, a few animals. OBJ is Z-up; copy `materials/textures/texture.png` next to `meshes/model.obj` |
| **Khronos glTF Sample Assets** | per model: CC0 or CC BY 4.0 | High-quality reference objects: lantern, bottles, boombox, corset, sofas, chairs, lamps, teacup, plant, chess set, mosquito in amber | 153 models, ~35 usable objects | github.com/KhronosGroup/glTF-Sample-Assets (`Models/<name>/metadata.json` holds the licence): `scripts/open_pools.py khronos` | Skip models with a `LicenseRef-LegalMark` (logos), CC BY-NC (Damaged Helmet), Poser EULA (Brain Stem), SCEA (Duck), CRYENGINE (Sponza), and the test grids |
| **GitHub asset-only repos** | the repo's licence, when the repo exists to share assets | samuel-etver/3d-models (CC0, 674 simple textured Blender models: props, furniture, buildings, vehicles); Amazastrophic/Metaverse-CC0-Assets (CC0, furniture); TheNameIsMatt/Pukes-Asset-Pack (CC BY 4.0, props; FBX without textures) | ~750 | raw.githubusercontent.com | Preferred. samuel-etver also holds replicas of game and film props (Fortnite panels, Fall Guys crown, a Family Guy couch, a Captain America shield): refuse those |
| **GitHub at large** (Objaverse-XL `github.parquet`) | repo licence | 5.2 M model files; 1.15 M in MIT/Apache/CC0/BSD/Unlicense repos | huge | Objaverse-XL index | **Unsafe in bulk**: a repo licence covers its code, not art copied into it. The pool holds ripped game assets and copies of commercial characters under MIT or Unlicense. Use only repos made to share their own art |
| **Thingiverse metadata** (Objaverse-XL `thingiverse.parquet`) | per thing | 3.7 M print files, 2.19 M CC BY, 60 k public domain | huge | needs a Thingiverse API key | See Thingi10K |
| **Internet Archive**, **Zenodo** | per item / record | Research scans, datasets, old media | varies | per item | Read each item's licence |
| **Grab3D**, **RG Poly** | read the source page | Assorted models | — | — | Confirm the licence on the item's page before use |
| **Blender** demo and Studio files | per file; Blender Studio content is CC BY 4.0 | Characters, sets, props from open films | hundreds | studio.blender.org | Credit Blender Studio |

### Plants and trees

Pick plants by **biome** first: the species must say where the game is. Libraries lean temperate: a forest made of
broadleaf trees reads as a park or an olive grove, whatever is planted under it. Put the biome's signature plants
where the camera passes, not behind the canopy.

| Source | Licence | What is there | Check |
|---|---|---|---|
| **Poly Haven** plants | CC0 | Mostly temperate trees, shrubs, ferns, moss, roots and trunks; a few tropical understorey plants and "island trees" | Fallback. Trees are 1-2 M triangles: Nanite meshes, or decimate. They read temperate |
| **BlenderKit** free CC0 | CC0 (uploader's claim) | Trees, palms, houseplants, shrubs | Preferred; check the species and the triangle count |
| **Sketchfab** CC0 / CC BY | per model | Scanned plants, trunks, palms, tree ferns | Per model; scans are heavy |
| **Sapling Tree Gen** (Blender extension, GPL add-on; the trees it makes are project-authored) | project-authored | Trees grown from parameters, with species presets | Preferred for a species no library has; give it leaves (a photo or a Material Maker card) |
| **Quaternius**, **Kenney** nature packs | CC0 | Stylised trees, plants and rocks | Fallback; recognisable |
| **Vines, lianas, hanging roots** | project-authored | Spline meshes between canopy points | `ue-game-tools/scripts/reference/environment/` (`BuildLianas`) |

## 4. Humans and characters

| Source | Licence | What is there | Fetch / tool | Check |
|---|---|---|---|---|
| **Microsoft Rocketbox** | MIT | 115 scanned, rigged humans with face bones, plus mocap clips | GitHub microsoft/Microsoft-Rocketbox | Fallback: re-dress, repaint, recombine faces (see ue-characters-and-assets) |
| **MetaHuman Creator** (Unreal plugin `MetaHumanCharacter`) | Unreal Engine EULA; the 2026-10-29 terms removed the bans on AI use of UE output and MetaHumans | 29 presets, face blending (1,397 face coefficients), skin tone and freckles, body constraints (height), hair, beards, brows, garments | Scripted in the editor: ue-asset-modifier `scripts/metahuman_variants.py` | Allowed only where the project's rules allow it (some projects still ban all engine content). Never reuse a face across games. The Epic account must have accepted the current EULA |
| **MakeHuman** | CC0 (core assets); community assets per item (CC0 or CC BY 4.0) | Parametric bodies, clothes, hair, skins; 252 community items | makehumancommunity.org; installs into MPFB (Blender) user data | Preferred; read each community item. Packs labelled "CC BY" also hold AGPL, non-commercial and unversioned items: check every item's own licence line, never the pack's. Some system assets (hair) carry no licence line but are covered by MakeHuman's CC0 release of its system assets: record that wording |
| **Anny** (NAVER LABS) | Apache-2.0 code on CC0 MakeHuman data | One parametric body model from newborn to old age, any build | `pip install` from its GitHub; ue-asset-modifier `scripts/anny_bodies.py` | Use the default `anny` topology only: the `smplx` topology downloads non-commercial data (the script refuses it) |
| **CharMorph** (Blender add-on) | add-on GPL; bases: Antonia CC BY 3.0, Reom CC BY; MB-Lab base AGPL | Morphable bodies in Blender | GitHub Upliner/CharMorph | Use the CC BY bases with credit; avoid the AGPL MB-Lab base. A CC0 "Vitruvian" base exists only on a third-party mirror: skip it |
| **100Avatars** (Polygonal Mind) | CC0 (per its repository) | 100+ stylised low-poly avatars | GitHub / opensource avatars site | Preferred; read the repo's licence file |
| **Quaternius**, **KayKit** characters | CC0 | Stylised rigged characters | packs | Recognisable styles |
| **Mesh2Motion** | open-source web tool | Auto-rig and an animation set for humanoids and animals | mesh2motion.org / GitHub | Code MIT; its animation clips are CC0. Confirm on the repository before shipping |

Banned for characters: Mixamo (Adobe), Reallusion Character Creator and ActorCore, Daz, Paragon and other Fab content.

## 5. Animals and creatures

| Source | Licence | What is there | Check |
|---|---|---|---|
| Rocketbox animals | MIT | Dogs, pigs, birds and more, no animations | Gaits are ours (`ue-character-locomotion` `references/animals.md`); fur and proportions re-made per game |
| Quaternius / KayKit animals | CC0 | Stylised rigged animals | Recognisable |
| Smithsonian, Sketchfab CC0 natural history | CC0 | Fossils, skeletons, mammoth, megalodon, sea life | Static scans: rig them (ue-tool-rigify) |
| Google Scanned Objects toys | CC BY 4.0 | Plush and toy animals, dinosaurs | Refuse branded toy lines |
| Thingi10K | CC BY / CC0 | Sculpted creatures, dragons, gargoyles | No colour; single-body only |
| BlenderKit CC0 | CC0 (claimed) | Creatures, monsters | Refuse film/game creatures |

## 6. Motion and animation

| Source | Licence | What is there | Fetch | Check |
|---|---|---|---|---|
| **100STYLE** (Mason, Starke, Komura 2022; zenodo.org/records/8127870) | CC BY 4.0 | 100 walking styles (old, proud, robot, monk, marching, nervous...), each as forward, backward and sideways walks and runs, idles and turns; BVH, 60 fps, cm, Y-up; `Frame_Cuts.csv` marks each take's clean part | The 1.5 GB zip allows HTTP range requests: read its directory and pull single takes, never the whole archive. Zenodo has refused some server IPs: fetch on a desktop and copy | Preferred for walks: one style per character gives each a readable personality. Some styles have no straight, steady stretch to loop (Old, TogetherStep): pick another or loop a turning section. Styles are acted (Proud is a strut): Neutral for ordinary people. Captured walks are slow (0.75-0.93 m/s): warp the stride rather than playing them fast |
| **Rocketbox mocap** | MIT | Locomotion clips for the Rocketbox rig | GitHub microsoft/Microsoft-Rocketbox | Fallback; retarget per body |
| **Quaternius Universal Animation Library** | CC0 | Gestures and actions (take, give, sit, point, talk) on a generic rig | quaternius.com | Fallback; its locomotion reads stiff on realistic bodies, its actions are fine |
| **Mesh2Motion** | code MIT, clips CC0 | Auto-rig plus clips for humans, four-legged animals, birds, spiders, snakes | mesh2motion.org / GitHub | Confirm the clip licence on the repository |
| **CMU Graphics Lab Motion Capture** | unclear ("free to use", no standard licence) | About 2,500 takes | — | Do not use until the terms are confirmed in writing |

Animal motion: no paid route is proven. Meshy rigs and animates humanoids only; Tripo accepts a quadruped rig but was
not tried in a film; Mesh2Motion's animal clips are untested here. Run a one-animal trial before spending credits, and
plan on our own procedural gait.

Banned for motion: Mixamo, ActorCore, Fab animation packs.

## 7. Surfaces, textures and skies

| Source | Licence | What is there | Check |
|---|---|---|---|
| **Poly Haven** textures and HDRIs | CC0 | Scanned PBR sets; ~800 HDRI skies | Fallback |
| **ambientCG** | CC0 | ~2,000 PBR materials, decals, HDRIs | Fallback |
| **Material Maker** (MIT) examples and our variants | project-authored output | Procedural surfaces: bricks, walls, wood, metal, tiles, earth, rock, marble, mosaic, skin, paper, lava, honeycomb; any colour and scale | Preferred. Make a family of variants by script (ue-tool-material-maker, ue-asset-modifier) |
| **Solar System Scope** | CC BY 4.0 | Planet and moon textures | Credit it |
| **ESA/Hubble**, **ESO** | CC BY 4.0 | Space photographs (nebulae, galaxies) for skies | Credit it |
| **NASA** imagery | generally public domain | Earth, planets, space | No NASA logos |

## 8. Images, paintings and photographs

| Source | Licence | What is there | Fetch |
|---|---|---|---|
| **The Met Open Access** | CC0 | 400,000+ public-domain artworks | collectionapi.metmuseum.org: `objects/<id>` gives `isPublicDomain` and `primaryImage`/`primaryImageSmall`. Its search endpoint is gone (410): find ids on Wikimedia Commons (Met images there carry the object id or accession number), in the Met's open-access CSV (github.com/metmuseum/openaccess), or on the website, then fetch by id |
| **SMK Open** (National Gallery of Denmark) | CC0 for public-domain works | Paintings, prints | API host `api.smk.dk` (`/api/v1/art/search/?keys=...&filters=[public_domain:true]`); image by IIIF: `<image_iiif_id>/full/1024,/0/default.jpg` |
| **Art Institute of Chicago** | CC0 for public-domain works | Paintings, prints, photographs | api.artic.edu (`is_public_domain`). It sits behind Cloudflare and refuses scripted requests from servers: fetch by hand on a desktop, or use The Met / SMK |
| **Smithsonian Open Access** | CC0 | 4 M+ images | api.si.edu (needs a free key) |
| **Wikimedia Commons** | per file | Photographs, scans, sounds | Use public domain, CC0 and CC BY only; read the file page |
| **NASA**, **NOAA**, **NPS** | public domain (US government works) | Photographs, maps | Some NPS/NOAA items are third-party: read each |

Paintings and photographs make posters, book covers, signs, decals, skies and texture sources.

## 9. Sound effects

| Source | Licence | What is there | Check |
|---|---|---|---|
| **Freesound** | per sound: CC0, CC BY 4.0, CC BY-NC (older CC BY 3.0, Sampling+) | 600,000+ recordings | Only CC0 and CC BY; credit per file; filter the API by licence |
| **Kenney** sounds | CC0 | UI, impacts, interface | Fallback |
| **OpenGameArt** sounds | per item | Game sound packs | CC0 only (or CC BY if the project allows) |
| **BigSoundBank** | its own free-of-rights licence | Thousands of field and studio recordings | Read the licence page and record its wording. It blocks scripted downloads: fetch by hand |
| **Wikimedia Commons** sounds | per file | Animal calls, ambiences, historic recordings, doors, clocks, machinery | Public domain / CC0 / CC BY. Read the licence from the API's `extmetadata.LicenseShortName`. The API returns 429 when queried fast: about 8 s between searches |
| **Sonniss GDC bundles** | Sonniss royalty-free licence | Large professional SFX bundles | Read whether its terms allow AI use before using; not used so far |
| **Surge XT** (synth, GPL program; rendered sounds are ours) | project-authored | Synthetic sounds no recording gives | See ue-tool-surge-xt |

## 10. Music and instrument samples

| Source | Licence | What is there | Check |
|---|---|---|---|
| **VSCO 2 Community Edition** | CC0 | Orchestral samples (strings, winds, brass, percussion, upright piano, organ) | github.com/sgossner/VSCO-2-CE (about 5 GB; `git clone --depth 1`). Most files name their note; the upright piano does not: map it with `MappingChart.txt` |
| **VCSL** (Versilian Community Sample Library) | CC0 | Orchestral, folk and percussion samples | — |
| **SFZ Instruments** (sfzinstruments.github.io) | per instrument | Pianos, guitars, drums, strings | Read each instrument's licence |
| **University of Iowa Musical Instrument Samples** | "freely available without restriction" (a permission statement) | Studio recordings of orchestral instruments | Record the statement in the ledger |
| **Kevin MacLeod** (incompetech) | CC BY 4.0 | Finished tracks, many genres | Credit per track; recognisable to players |
| **Scott Buckley** | CC BY 4.0 | Cinematic and orchestral tracks | Credit per track |
| **ACE-Step** (music model) | Apache-2.0 model | Generated music | Check the output for repeats and pings; see ue-tool-surge-xt for mastering |
| **Google Lyria** | Google's terms | Generated music | The user's choice per game |

## 11. Voice

| Source | Licence | What is there | Check |
|---|---|---|---|
| **Kokoro-82M** | Apache-2.0 | ~50 stock voices, several languages | Preferred for plain lines; fast on CPU. `pip install kokoro soundfile`; `KPipeline(lang_code='a')` American, `'b'` British; the first run downloads the spaCy `en_core_web_sm` model. One voice per speaking character. It reads screams, gasps and whispers flat (scared lines sound robotic) |
| **Bark** (Suno) | MIT | Expressive TTS with non-speech cues (`[gasps]`, `...`, CAPS) | For expressive lines. Needs torch on a final Python release. It babbles on after the line (3 of 17 lines ran 12-14 s): cut after the last word's timestamp from a speech recogniser |
| **Chatterbox** (Resemble AI) | MIT | Expressive TTS with emotion control | For expressive lines. Never clone a real person's voice |
| **Parler-TTS** | Apache-2.0 | Voices described in text | — |
| **Google Gemini TTS** | Google's terms | Generated voice | The user's choice per game |

**Expressive voice lines** (fear, pain, whispers): write the emotion into the script (`?!`, CAPS, `...`, `[gasps]`);
generate several takes per line and keep the one a speech recogniser transcribes closest to the script; trim each take
after its last word using word timestamps; listen to every kept take.

## 12. Fonts

| Source | Licence | Check |
|---|---|---|
| **Google Fonts** | OFL-1.1 (some Apache-2.0) | Ship the TTFs; ledger kind `font`, licence exactly `OFL-1.1` |
| Other SIL OFL foundries (The League of Moveable Type, Velvetyne, Collletttivo) | OFL-1.1 | Same |

Never ship an engine font (Roboto from the engine counts as engine content).

## 13. Generators (paid or AI, the user's choice per asset)

| Tool | What it does | Cost | Rules |
|---|---|---|---|
| **Tripo** | Text or image to 3D, segmentation, rigging | Paid credits | Only with the user's yes per asset; see sourcing-and-licences in ue-characters-and-assets |
| **Meshy** | Text or image to 3D; **Retexture** (new textures on an existing model, 10 credits per task); auto-rig and motion for humanoids only | Paid credits | Same; Retexture is the cheapest way to give one CC0 model many looks (ue-asset-modifier) |
| **Rodin** (Hyper3D) | Image or text to 3D | Paid | Same |
| **Google Gemini** (images) | Generated images | Google's terms | Same |

## 14. Not usable: stores and licences that ban AI training

| Source | Why |
|---|---|
| Fab, Quixel Megascans, the old Unreal Marketplace, Paragon, Starter Content | Fab listings carry a NoAI flag; engine content is banned by many projects. **Exception:** MetaHuman (section 4), where the project allows it |
| CGTrader | Its licence bans AI training (since May 2026) |
| Synty, Unity Asset Store | Store EULAs ban AI training |
| Reallusion (Character Creator, ActorCore), Daz 3D | Licences ban or restrict AI use |
| Mixamo, Adobe Stock, anything Adobe | Adobe terms |
| Sketchfab Standard and Editorial licences, any NC/ND licence | Not open licences |
| "Free for games", "personal use", itch.io packs without a stated open licence | Not open licences |
| Anything tagged `noai`, `no-ai`, `notforai`, or with a TDM reservation | Do-not-train mark |
