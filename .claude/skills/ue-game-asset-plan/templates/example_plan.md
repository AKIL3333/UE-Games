# Asset plan (example for an invented game)

## Game profile

- **Game:** third-person mystery: a night curator searches a harbour museum for a stolen figurehead, talking to staff
  and reading exhibits
- **Read:** brief (looks, characters, sound), reference board of oil paintings and gaslight
- **Camera:** third person, close in dialogue
- **Nearest camera distance:** 1.2 m in dialogue, 3 m in play
- **Style:** period (19th-century harbour, gaslight, oil-painting palette)
- **Setting:** a port-town maritime museum, 1890s, at night
- **Biome:** none (an interior; the harbour is seen only through windows)
- **Palette and mood:** warm gas yellow against blue-black; varnished wood, brass, tarnish
- **Look card:** `look_card.py <game> 4127 rig="practical interior" time=night key=2700` (fixed by the brief): ochre/ultramarine,
  thick fog, long 85-135, cool split-tone
- **Target look:** the board (oil paintings under gaslight)
- **Cast:** realistic: the curator, a night watchman, a handful of late visitors
- **Creatures:** none
- **MetaHuman allowed:** yes (project rules)
- **Paid generators:** ask per asset
- **Banned by the project:** none beyond the catalogue
- **Budgets:** 60k triangles per hero, 5k per small prop, 2k textures
- **Sound and music identity:** creaking boards, harbour water, a small string ensemble
- **What matters most on screen:** characters' faces in dialogue, the figurehead reveal, the gallery's dressing, sound

## Assets

| # | Asset | Kind | Role | Source | Modification | Skill | Licence | Notes | Status |
|---|---|---|---|---|---|---|---|---|---|
| 1 | The curator | human | hero | MetaHuman | metahuman_variants.py: face blend of two presets, 50s, period coat | ue-asset-modifier, ue-characters-and-assets | Unreal Engine EULA | Realistic lead in dialogue close-ups; the project allows MetaHuman | planned |
| 2 | Night watchman | human | close | MakeHuman + Anny | anny_bodies.py 60s heavy build; MakeHuman CC0 clothes repainted in 3D | ue-asset-modifier, ue-characters-and-assets, ue-tool-rigify | CC0 (MakeHuman system assets), Apache-2.0 (Anny code) | Second speaking face; a different body type from the lead | planned |
| 3 | Late visitors | human | background | Microsoft Rocketbox | re-dress and repaint into period coats and hats | ue-characters-and-assets | MIT | Crowd seen from 15 m and more | planned |
| 4 | Walks | motion | close | 100STYLE | Old style for the watchman, Neutral for the curator; stride warped to speed | ue-characters-and-assets, ue-character-locomotion | CC BY 4.0 (credited) | One walking style per character gives each a personality | planned |
| 5 | Ship figurehead | statue | hero | Sketchfab CC0 museum scans (a maritime museum account) | restyle_asset.py --max-tris 60000 --weather grime --ao | ue-asset-modifier | CC0 (checked on the model page, no noai tag) | The signature object: a real carved figurehead fits the era | planned |
| 6 | Brass diving helmet | prop | close | Smithsonian Open Access | restyle_asset.py --max-tris 30000 --weather dust | ue-asset-modifier | CC0 | A real period object for a close exhibit | planned |
| 7 | Display cases | prop | mid | BlenderKit CC0 | restyle_asset.py --mm walnut variants --height 1.9 | ue-asset-modifier | CC0 (uploader's claim; no brand) | Plain cases; the surface makes them match the hall | planned |
| 8 | Crates and barrels in the store | prop | background | Poly Haven | restyle_asset.py --hue -10 --weather grime --max-tris 4000 | ue-asset-modifier | CC0 | Filler in a dark store room | planned |
| 9 | Ship models in cases | prop | close | Thingi10K (clipper ship) | restyle_asset.py --scale 0.001 --height 0.8 --mm aged_wood --weather dust | ue-asset-modifier | CC BY 4.0 (author credited) | A printed model given a wood surface reads as a museum model | planned |
| 10 | Harbour buildings | building | background | Procedural (PCG skills) | facade grammar with Material Maker brick variants | ue5-pcg-building | project-authored | Seen through windows; varied by rule | planned |
| 11 | Walls, floors, panelling | surface | close | Material Maker | stone, plaster and worn-board variants in the palette | ue-tool-material-maker | project-authored | Surfaces made for this palette | planned |
| 12 | Night sky and moon | sky | background | Project-authored (numpy star field and moon) | none | ue-lighting-and-cinematics | project-authored | A plain period night | planned |
| 13 | Paintings in the gallery | image | close | The Met Open Access | framed; varnish tint | ue-characters-and-assets | CC0 | Real 19th-century marine paintings | planned |
| 14 | Footsteps, creaks, water | sound | mid | Wikimedia Commons | cut and levelled; crackle check | ue-tool-surge-xt | CC0 and CC BY 4.0 (each file's wording in the ledger) | Real recordings of wood and water | planned |
| 15 | Score | music | hero | VSCO 2 CE | string and piano cues composed by script | ue-tool-surge-xt | CC0 | A small string ensemble fits the era | planned |
| 16 | Dialogue voices | voice | close | Kokoro | one stock voice per character | catalogue §11 | Apache-2.0 | Two speaking parts, two voices | planned |
| 17 | Title and UI font | font | close | OFL foundries (Velvetyne) | none | catalogue §12 | OFL-1.1 | A period display face | planned |
| 18 | Watchman's lantern | prop | close | Smithsonian Open Access | restyle_asset.py --max-tris 20000 --weather dust; held by its bail | ue-asset-modifier, ue-tool-control-rig-grips | CC0 | He lifts it to the cases in close-ups: the hand and the bail fill the frame, so the grip is measured on his own body | planned |
