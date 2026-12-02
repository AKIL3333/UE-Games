# Style guide: what fits which game, and how to make it fit

Contents
1. Reading the game
2. Styles: what fits, what clashes
3. Approach by situation
4. Mismatches that keep coming back

`check_asset_plan.py --style <key>` prints the same advice per kind from `ue-asset-sources/references/sources.json`.
This file adds the reasons and the modification for each case.

## 1. Reading the game

Four facts decide most choices. Take them from the brief and the board before looking at any library.

- **Style key** (one of the ten below). If the board mixes styles, pick the one the player sees most and restyle the rest
  towards it.
- **Nearest camera distance.** First-person hands at 0.4 m need hero quality on everything held; an isometric game at
  15 m forgives detail but not silhouette or colour.
- **Era and setting.** A modern retail product in a medieval hall, or a museum bronze on a starship, breaks the world
  faster than a low triangle count.
- **Cast.** Realistic or stylised people, and whether faces are seen close.

Draw the look card (`ue-lighting-and-cinematics`) with the profile. Its palette pair and time of day are the colours
that surfaces (`--mm` families, `--hue`, `--tint`) and weathering are chosen for, and the target look (the board or a
section of its `references/looks.md`) is what the hero set is judged against in engine light.

What the brief stresses goes first: if it names characters, faces or a reveal, those rows are heroes and get the best
sources and the most work.

## 2. Styles: what fits, what clashes

Each style lists sources by kind (preferred first), what to avoid and why, and the usual modification.

### photoreal: grounded, realistic materials and proportions

- **3D:** Google Scanned Objects (unbranded), Khronos samples, BlenderKit CC0, Smithsonian and Sketchfab CC0 museum
  scans (decimated), NIH 3D, NASA hardware for technical sets, PCG for buildings. Fallback: Poly Haven models.
- **People:** MetaHuman where allowed, MakeHuman with Anny; Rocketbox for crowds.
- **Surfaces and skies:** Material Maker in realistic settings for anything no scan has; fallback Poly Haven and
  ambientCG scans; Poly Haven HDRIs for background skies.
- **Avoid:** KayKit, Kenney, Quaternius, Poly Pizza, 100Avatars (toy and low-poly shapes); bare print models
  (Thingi10K) unless given a full surface with `--mm`.
- **Modify:** size to real measurements, a budget step on scans, weather to the setting (dust indoors, grime in
  industry, moss outdoors), never a style pass.
- **Sound and music:** recordings (Wikimedia Commons, BigSoundBank); sample-library score (VSCO 2 CE, VCSL).

### period: historical settings

- **3D:** Sketchfab CC0 museum scans (armour, vessels, clocks, boats, thrones), Smithsonian (aircraft, bronzes,
  buildings, fossils), Khronos period-neutral objects, BlenderKit CC0 temples and houses, Thingi10K busts, castles and
  sculptures given a stone, bronze or wood surface; PCG for streets.
- **People:** MetaHuman or MakeHuman with Anny, dressed and repainted for the era.
- **Images:** The Met, SMK, Art Institute of Chicago, Smithsonian, Wikimedia: paintings, maps, prints, period photos
  for posters, signs and wall art.
- **Avoid:** Google Scanned Objects (modern products), NASA hardware, space photographs, toy kits.
- **Modify:** weather and wear to the age of the place; tint to the palette of the board; budget the scans.
- **Music:** VSCO 2 CE, VCSL folk and early instruments, Iowa MIS; voice with Kokoro or Chatterbox.

### lowpoly: faceted or simply shaded

- **3D:** Poly Pizza, GitHub asset repos, KayKit, BlenderKit CC0 low-poly models; any scan through `--lowpoly` or
  `--max-tris` with flat colour; fallback Kenney and Quaternius.
- **People:** 100Avatars, KayKit characters; fallback Quaternius.
- **Avoid:** MetaHuman and Rocketbox (realistic people), photographic surfaces (Poly Haven, ambientCG) unless flattened.
- **Modify:** `--lowpoly 0.05-0.2` on scans, `--hue/--sat` to the palette, Material Maker flat or gradient surfaces.
- **Sound:** Surge XT blips and tones beside a few clean recordings.

### toon: cel-shaded or outlined

- **3D:** Poly Pizza, KayKit, GitHub repos, BlenderKit CC0 stylised models; Thingi10K prints with `--clay` or a flat
  Material Maker surface and `--outline`; scans only through `--clay` or `--mm` plus `--outline`.
- **People:** 100Avatars, KayKit; fallback Quaternius.
- **Avoid:** photographic surfaces as they come (Poly Haven, ambientCG, museum scans), realistic people.
- **Modify:** `--outline` on everything the player sees close, one saturated palette, toon post-process
  (`ue-asset-modifier` in-engine-variety.md).
- **Sound and music:** Surge XT, punchy recordings, VCSL percussion and pizzicato strings.

### retro: PS1, CRT, early 3D

- **3D:** anything through `--max-tris` (a few hundred to a few thousand triangles) and `--size 128` or `256`
  textures; Poly Pizza and GitHub repos as they come.
- **People:** 100Avatars; realistic people only reduced hard and with small textures.
- **Avoid:** dense scans and realistic people as they come.
- **Modify:** triangle caps, small textures, nearest filtering and vertex snapping in Unreal, posterised colour.
- **Sound and music:** Surge XT, short sample loops, bit-reduced recordings.

### voxel: blocks

- **3D:** any model through `--voxel 16-64`; Poly Pizza voxel models.
- **People:** 100Avatars or voxelised bodies.
- **Avoid:** fine detail that voxels erase (faces, text).
- **Modify:** `--voxel` with a palette from the board; colour from an uncompressed palette in Unreal.
- **Sound:** Surge XT.

### painterly: hand-painted, illustrated

- **3D:** BlenderKit CC0, Thingi10K and Khronos shapes with Material Maker painted surfaces; museum scans repainted
  with `--mm`.
- **People:** MakeHuman with Anny, repainted in 3D; MetaHuman only if the board is painterly-realistic.
- **Images:** museum paintings as wall art, skies and texture sources (The Met, SMK).
- **Avoid:** photographic surfaces as they come.
- **Modify:** `--mm` painted surfaces, soft value range, tint to the board.
- **Music:** VSCO 2 CE, VCSL acoustic instruments.

### handmade: miniature, clay, felt, papercraft, wood toy

- **3D:** Thingi10K prints (made to be physical objects) with `--clay` or a felt, paper or wood Material Maker surface;
  Google Scanned Objects wooden toys and ceramics; KayKit and Poly Pizza shapes with a crafted surface.
- **People:** stylised bodies or toys made from prints; never realistic people.
- **Avoid:** realistic people (MetaHuman, Rocketbox), photographic surfaces as they come.
- **Modify:** `--clay`, fabric and paper surfaces, `--squash` for chunky shapes, AO for contact shadows.
- **Sound and music:** recordings of the real material (paper, felt, wood); VCSL folk instruments.

### scifi: future or space

- **3D:** NASA hardware, Smithsonian aircraft and spacecraft, BlenderKit CC0 robots and vehicles, Khronos technical
  objects; Material Maker panel, metal and emissive surfaces.
- **Skies:** ESA/Hubble, ESO, Solar System Scope, NASA imagery.
- **People:** MetaHuman or MakeHuman with Anny in suits; NIH anatomy for medical sets.
- **Avoid:** museum antiques and household products unless repainted as a deliberate contrast.
- **Modify:** Material Maker panels, hue to the palette, NASA logos painted out.
- **Sound and music:** Surge XT synthesis; synth pads; Kokoro or Parler-TTS voices.

### dark: horror, noir

- **3D:** Sketchfab CC0 and Smithsonian scans (skeletons, fossils, old objects), NIH anatomy, Thingi10K gargoyles and
  creatures, Google Scanned Objects household items made old; BlenderKit CC0 buildings.
- **People:** MetaHuman or MakeHuman with Anny; Rocketbox for crowds.
- **Avoid:** bright toy kits (KayKit, Kenney, Quaternius) unless grimed and darkened on purpose.
- **Modify:** `--weather grime/burnt/dust`, `--val` below 1, `--ao`.
- **Sound and music:** recordings (Wikimedia Commons, BigSoundBank); VSCO 2 CE low strings; drones from Surge XT.

## 3. Approach by situation

| Situation | Approach | Tool |
|---|---|---|
| Print model (Thingi10K): no colour, millimetres | `--scale 0.001 --height H`, then `--mm` (realistic or painterly) or `--clay` (toon, handmade) | `restyle_asset.py` |
| Dense museum or Smithsonian scan | `--max-tris` to the role's budget (or Instant Meshes first for close deforming parts); weather to the world | `restyle_asset.py`, `ue-tool-instant-meshes` |
| Realistic scan in a stylised game | `--lowpoly` or `--voxel`, `--hue/--sat` to the palette, `--outline` for toon | `restyle_asset.py` |
| Fallback library piece in a hero or close role | new surface (`--mm`), wear (`--weather`), and for heroes a shape change (`--squash/--twist/--taper`) | `restyle_asset.py`, `make_variants.py` |
| Toy-style kit in a realistic game | do not restyle it: choose another source | `check_asset_plan.py --style` |
| Many of one prop (crates, chairs, stalls) | a recipe with a shape step and a look step per variant | `make_variants.py` |
| A surface no library has, or one matched to the board | a Material Maker family in the palette | `ue-tool-material-maker` |
| Wrong size or orientation | `--height`, `--scale`, `--obj-up Z` (Google OBJs) | `restyle_asset.py` |
| Over the triangle budget | `--max-tris`, or Instant Meshes for clean quads | `restyle_asset.py`, `ue-tool-instant-meshes` |
| Containers, seats, thrown props | convex-decomposition collision | `ue-tool-coacd` |
| A prop a hand holds, picks up, pours or eats with on camera (first-person hands too) | Rigify weights on the holder's own skeleton (a MetaHuman keeps its own skinning), then the grip measured on that character after the prop is final; never a starter kit's grip | `ue-tool-rigify`, `ue-tool-control-rig-grips` |
| New faces, ages and builds | MetaHuman variants (where allowed), Anny bodies; Rocketbox re-dressed for crowds | `ue-asset-modifier` people.md |
| A walk with personality per character | one 100STYLE style per character, stride warped to speed | `ue-characters-and-assets` |
| People walking, pushing, climbing or acting on camera | each pace capped at its clip's own speed; foot lock and ground fit; root motion for actions | `ue-character-locomotion` |
| A four-legged animal that moves | our own steering and procedural gait (library animals ship with no clips; paid generators rig humanoids only) | `ue-character-locomotion` animals.md |
| Variety across many placed copies | per-instance tint, triplanar surfaces, decals | `ue-asset-modifier` in-engine-variety.md |
| A look no script gives (jade, porcelain, folk paint) on one model | Meshy Retexture, paid, only with the user's yes | `meshy_retexture.py --dry-run` first |
| A logo or label on a source | paint it out, or replace the surface with `--mm` / `--clay` | `restyle_asset.py` |
| Static animal or creature scan that must move | rig it | `ue-tool-rigify` |
| Heavy scanned trees and plants | Nanite static meshes in instanced components, or `--max-tris`; a slope limit and lowest-ground seating per kind when scattered | `ue-game-tools` pcg-notes.md |
| A species no library has | grow it with Sapling Tree Gen, leaves from a photo or a Material Maker card | catalogue, "Plants and trees" |

## 4. Mismatches that keep coming back

- **Toy kit beside photoreal scans.** Choose one side: restyle the scans towards the kit, or replace the kit pieces.
- **Modern products in a historical set.** Google Scanned Objects are mostly modern retail items; check the era.
- **Stock props in close-ups.** A library piece seen close reads as stock; it needs a new surface and wear.
- **Colourless prints.** Thingi10K arrives as bare plastic; it always needs a surface.
- **Wrong scale.** Prints in millimetres, KayKit at about 2.5x, some glTFs tens of metres tall: size first.
- **One source everywhere.** A game built mostly from one library looks like that library; mix sources.
- **Realistic people in a stylised world, or the reverse.** The cast follows the style key.
- **Plants from the wrong biome.** Libraries lean temperate; a "jungle" of broadleaf trees reads as an olive grove.
  Choose plants by biome (catalogue, "Plants and trees"), and put the signature ones where the camera passes.
- **Space photographs as a period night sky.** Use a plain star field or a painted sky.
