# Human characters: cast, body, clothes, paint, hair, face, rig

Our humans start from realistic people from the preferred sources (MetaHuman where the project allows it, MakeHuman and
Anny bodies) or, as the fallback, real scanned people (Microsoft Rocketbox, MIT), and everything we add (costumes, hair,
textures, rig fixes, animation) is authored by our own scripts. One command should rebuild a character from the raw downloads
(fetch, prep, paint, build, review, validate, ledger). The texture painter decides
every texel from its own 3D position, normal and skin weights (garments, vests, glove edges, painted-out logos).

Contents
1. Sources and casting
2. Preparing the body
3. Clothes
4. Painting the textures
5. Hair
6. Faces that read as alive
7. Skin and cloth materials
8. The rig
9. Review for a human character

## 1. Sources and casting

- **Real people, never stand-ins** (a toy cast reads as cheap beside real sets). AI-generated humans
  are allowed after the preferred sources, but a full-body generated human gives the face fewer pixels for close-ups
  and no face rig (no blinks, saccades or speech): pass its face through the close portrait before casting it close.
- **Preferred sources first.** Cast from MetaHuman where the project allows it (a full face rig; new faces by script:
  `ue-asset-modifier` people.md), otherwise MakeHuman bodies (Anny for age and build) dressed from community assets.
  Rocketbox is the fallback: background people and crowds, or a part no preferred source can cast. Sections 2-8 were
  written on Rocketbox scans; the steps carry over, but scripts that name `Bip01` bones need the other rig's bone
  names mapped first.
- **Cast by age, build and face for the part.** A face from one avatar can go on another's body (professions share one
  skeleton; their neck rings lie within 12 mm), so a head and a costume can come from different scans.
- **Never reuse a hero's face from an earlier game: make every hero face new.** A MetaHuman is a blend of two
  presets or more, never a preset as shipped; a MakeHuman or Anny face comes from its own settings; a Rocketbox face is
  fixed and shared by every game that uses the library, so keep it in crowds, the background, or seen from behind.
  Write each face's recipe in the asset plan's Notes. Child scans may be reused.
- **A face shown large must pass a beauty test** beside the reference: render a lit close portrait in Blender before
  import and look at it (`scripts/blender/render_portrait.py`, with `--probe x,y` to ray-cast any pixel to its mesh, slot and
  UV).
- **Crowds** are posed and baked scanned avatars facing the action, never primitive figures.
- **A non-human enemy can start from a scan** (see creatures-and-stylised.md): keep the rig and clothes, replace the head.

## 2. Preparing the body

- Scale to the plan's height measured at the top of the head without headgear.
- Pair triangles into quads and add one level of Catmull-Clark, so faces, ears, hands and shoulders have round
  silhouettes in close-up; put the eyeballs back on their radius; decimate what no camera gets near (legs, feet).
- Slots: `<tag>_Head` (face, neck, scalp), `_Eyes`, `_Mouth` (teeth, tongue), `_Body` (clothes), `_Skin` (hands, arms).
- Delete props the part does not wear (a cap, a clip) only when the surface under them is complete; strip gear by its
  own connected shells (and colour-matched faces), never by a position box round where it sits (a box took the coat's
  back with the breathing set).
- Clear the FBX's animation data and actions right after import (its one-frame take collapses a glTF export).

## 3. Clothes

- **Never paint skin over a scan's clothes to fake a bare body** ("plastic dolls": a cloth-shaped torso with no anatomy).
  Show bare skin only where the scan has it, with the scan's own skin maps.
- **To change clothes, swap the body** for one already wearing the right garment (join at the neck seam), or author one
  garment: a voxel remesh of the body smoothed until lapels and hems are gone, cut open at the neck and wrists, skinned
  from the body's own weights, cut into sewing panels with their own UVs, and the clothed body under it deleted so
  nothing pokes through. A rigid shell cannot be reshaped into soft clothing.
- **Paint garment details per texel**, each texel deciding from its own position, normal and skin weights: a hi-vis vest
  with clean armholes and a V-neck, knee pads, a shirt front, a cape mask. Offset shells fold into faceted flaps and
  rigid pads float off bent joints.
- **Cut the mesh along painted borders** before assigning regions (bisect every edge the border crosses), or a waistcoat
  edge zig-zags like torn paper; cover material seams with real geometry (a collar, a scarf).
- **Costume pieces are closed solids** a few mm proud of the outermost body surface along its own outward direction,
  never coplanar, built in layer order (a strap over a tape is built against the body and the tape; sleeve outside robe;
  beard outside belt). Straps are skinned from the nearest body point and smoothed; rigid hardware rides the weights at
  its own centre. Shade every authored piece smooth (faceted pieces read as origami).
- **Cloth that is not part of a sleeve follows the chest**: jacket panels weighted to the upper arms rose into a pointed
  flap on every forward reach.
- **Place an accessory by a ray from where it is seen**, attached where it really attaches (a tie knot in the collar's
  V, cast level onto the chest) and bound rigidly to the bone it hangs from; the nearest surface to a point in front
  wrapped a tie onto the chin.
- **Capes on a scanned body**: fit to the convex hull of each height's cross-section in the arms-down pose, hang from the
  widest point above, copy the skin's weights over the shoulders, then take it back to rest by inverting each vertex's
  skinning; a capelet stays on the shoulders, and dark side panels read as hair from a low lens.
- **A silhouette coat** is a metaball envelope over the posed body plus a lofted skirt with a crisp hem.
- **A hat's crown is sized from the head's own vertices plus a margin**, tilted forward, sized from the eyes.

## 4. Painting the textures

- Start from the avatar's own colour, normal and specular maps and repaint them; flip Rocketbox normals from DirectX to
  OpenGL (`_nor_gl`). Maps: `_BC` colour (sRGB), `_nor_gl` normal, `_R` roughness (linear).
- Give the character their story: grade the skin, pallor, stubble, cracked lips, a healing cut, tired eyes; repaint hair
  to the part.
- **Paint out every logo, insignia, button and badge in colour, normal and roughness**, or it ghosts back under light.
  Find a print by what it is (brighter than the cloth, or off its hue), dilate past its soft outline, fill coarse to fine
  from the plain cloth around (never from the badge's own median), then add the knit's grain back.
- **A scan that wore a hat carries the hat in its texture**: lift the brim's baked shadow row by row to the colour above
  the brows, mirror clean skin over the smeared island edge, fill the padding just past the island edge.
- **Hands on the body texture can be paler and pinker than the head**: match their mean to the face's.
- **An orange vest reads as skin by hue**: on the torso, skin is cloth.
- Lettering (name tapes, patches) uses the project's own font.
- Bleed every painted texture into its gutters.

## 5. Hair

- **Hair is cards, never tubes** (tubes read as grey worms): a strand texture with fine strands, staggered roots and
  tapered tips; cards layered and fanned, edge hairs along the hairline, a few strays, short coil cards to break a
  cropped outline, stubble cards along the jaw.
- **Bleed hair colour into the empty texels** (`scripts/fix_hair_bleed.py`), or every card gets a white fringe in the
  mipmaps.
- **Paint the scalp under the cards hair-coloured** through a baked scalp mask, and keep skin subsurface off it, or the
  crown reads bald from every lens above.
- **Lay crown cards straight back as well as sideways**, combed away from a point in front of the brow, rooted along a
  real hairline (a receding M where the part needs it).
- **Cards take the scan's UV layer name before the join**, or they export as TEXCOORD_1 and draw nothing in Unreal while
  Blender shows them.
- **Weight hair to the head in bmesh** (unweighted cards stayed at rest beside a turning head).
- **Judge hair from directly above, from behind and from the play lens with the body hidden**, and in the game's light.
- A full dark head of hair seen from behind reads as a black ball: break it up per texel by 3D position, face untouched.

## 6. Faces that read as alive

- **Re-pivot the four eyelid bones on the eyeball's centre**, so a blink is a pure rotation (about 50 degrees shut;
  further opens the eye again) and the lid slides over the eye. Push the lids out a little so the cornea stays behind,
  and check closures (0, 0.5, 0.8, 1) in close stills.
- **Eyes lead the head** and move in saccades (40-60 ms) between fixations; the upper lids follow the eyes' pitch.
- **Face clips move face bones by small translations** (brows, lips, cheeks) for expressions, talking and listening.
- **Look at whoever is speaking**, through a critically damped follow, adding only the remainder when a clip already
  turns the head.
- **Teeth are one continuous strip** with soft grooves and a smooth biting edge, following the lip that lifts over it;
  separate boxes float with dark gaps and read as buck teeth. A mouth cut takes the skin (the lips' inner faces), with a
  dark-red back wall deep inside, teeth and a tongue.
- **Model accessories, never keep them painted**: sunglasses painted into a texture are ragged blotches. Model lenses,
  rims and a bridge, rigid on the head, in a fixed mirrored frame (forward, a small wrap and tilt), take the depth from
  the face round them, paint the old texels plain, and render true side and three-quarter views before import.
- **Frame the face as part of the shot** once it moves.

## 7. Skin and cloth materials

- **Skin subsurface is per character** (`subsurface`, `ss_opacity` in `materials.json`): warm human subsurface turns a
  pale or undead character's fingers peach and arms orange under a warm low sun. Scale the subsurface colour by the
  texel's own brightness, or it glows through dark texels (hair paint, cap pieces sharing the head's slot).
- **Subsurface opacity is thickness**: too thin wraps light round a face until it has no modelling (0.07 was flat).
- **Each slot gets its own gloss floor and wetness** (matte fabric, skin about 0.6 roughness); one glossy value made a
  mannequin.
- **A face can need its own gain** through a mask when one texture gain leaves it near white beside a darker costume.
- **Real cloth albedo clips to white under a hot exposure**: give heroes their own lighting channel with a key and fill
  set for skin and cloth, and check a material change on one still before blaming the material.
- Skinned-mesh materials are applied in C++ by slot name.

## 8. The rig

- **Keep the Rocketbox Biped whole, face bones included.** Rename bones without spaces (the importer rewrites them).
- **Re-link the thighs to the Pelvis and the clavicles to Spine2** (the bones they really ride on), rebuild every bone's
  tail joint-to-joint so IK reaches the right joints, and add a `root` bone at the origin.
- **Measure every rotation sign on the rig** and name each rotation by what it does. After the glTF import, bones keep no
  Biped axes: curl fingers about an axis measured from the posed joints (the knuckle line, the palm side from the thumb
  root), in component space.
- **Importers change a bone's axes**: find the authored axes in the imported skeleton from joints (wrist to knuckle,
  toward the thumb), and fail if the dot product against the authored frame drops under 0.9.
- **Resolve bone names in every form** (with spaces, with underscores, case-blind: a test for "Arm" misses "Forearm").

## 9. Review for a human character

- [ ] Lit close portrait beside the board: passes the beauty test; no ghost of a removed cap, badge or print.
- [ ] Silhouette and front-lit renders for hooded or robed figures; the cloth stays dark at the game's exposure.
- [ ] Hair from above, behind and the play lens: no bald crown, no white fringe, no floating clump on a head turn.
- [ ] Clothes: no skin painted over clothes, no faceted shells, borders clean, layers in order, panels follow the chest.
- [ ] Face: blinks, saccades and look-at work; teeth and mouth read in close-up; accessories modelled.
- [ ] Rig: no spaces in names, signs measured, root bone, lids pivoted on the eyes.
- [ ] Every clip measured on the skinned mesh (characters-motion-and-fit.md).
- [ ] Every hero face new to this game (a blend or its own settings), its recipe in the asset plan's Notes.
