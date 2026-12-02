# Lighting characters and faces

Contents
1. Heroes on their own channel
2. Fill that tops up, never washes
3. Lights that must stay off characters
4. Face close-ups
5. Hands and first-person rigs
6. Skin and cloth under light
7. Checking a character's light

## 1. Heroes on their own channel

- **Give hero characters their own lighting channel** with a key and fill set for skin and cloth. Lit only by the scene,
  real cloth clipped to white under a hot night exposure, and the same hands filmed blue, orange and red in one run.
- **Every light that should reach the cast gets that channel too** (shadowed bulbs, the sun or moon); lights that must
  not (broad bounces beside lamps, local coloured glows, overhead work lights) stay off it.
- **A mesh casts shadows only for lights on its own channels**: when moving something off a light's channel, keep a hidden
  copy on that channel with `bCastHiddenShadow` so the shadow stays.
- **Forward-shaded translucency honours channels too**: use them for glows near characters.

## 2. Fill that tops up, never washes

- **A soft warm fill per character**: above, about 30 degrees off the lens line, whose strength raises the light on the
  **lens-facing side of the head** to a target and never above it.
- **Measure with a facing weight**: an estimate of the total light at the head stayed high for a lamp behind him and left
  his face black.
- **A warm fill behind characters who face away from the key.**
- **Rim lights from beyond and the side** shape hoods and silhouettes; a rim that only lights the wall behind does nothing.
- **A title-only soft fill** for subjects a low sun leaves black.

## 3. Lights that must stay off characters

- **Broad bounces beside lamps** flat-lit a face to white (red 253-254 over 65-86 % of it); a floor lamp between the lens
  and a face put its median at 221.
- **Local coloured lights near hands**: a purple glow 40 cm away turned one hand lavender and the other cream; give the
  face its glow with a soft cone that stops short of the hands.
- **Lights inside or against the character** (a heat aura at the body's centre) strobe as the pose moves.
- **Pod, case or display lights 30 cm in front of figures** blow them out; light from the back wall over the head instead.
- **Overhead work lights on a tall character** blow the head white.
- **A prop's light that suits the prop** can blow out a character landing beside it: dim it by the character's distance.
- **Washes hidden inside props** next to a character outshine everything else: work out each light's lux at the subject.

## 4. Face close-ups

- **Light the face where it really is**, from the measured eyes every frame. Lights aimed at a fixed point near the dome's
  centre missed a face 40-48 cm away in the filmed pose, so raising them changed nothing; the stills, posed where the
  lights were aimed, showed p90 153 against the film's 61-78.
- **Log each light's angle off its axis against its cone**, and judge the mix on short filmed probes of the real shot.
- **Measure lit side, eye sockets and background** per face shot.
- **Never put a flame, particles or glare between the lens and a face**, and never film a face through a tinted pane.
- **Never switch a look, exposure or lighting channel inside a shot**; hold blinks across a cut.
- **Subsurface opacity is thickness**: too thin (0.07) wraps light round a face until it has no modelling.
- **A whole-texture gain can leave a face near white beside a darker costume**: give the skin its own gain through a mask.

## 5. Hands and first-person rigs

- **First-person arms and held props on their own channel**, with a key whose colour and strength are set each frame from
  the lights round the player (pulled half way to plain skin light, a floor in the dark, a soft ceiling near a candle mass).
- **A prop leaving the hand returns to the world's channel at once**, or it flares white as it flies past the hand key.
- **Cockpits** follow the same idea: their own channel and a copy of the sun.
- **Hide first-person pieces under every cinematic lens.**

## 6. Skin and cloth under light

- **Skin subsurface per character**: tint and thickness in `materials.json`; scale the subsurface colour by the texel's
  own brightness, or it glows peach through dark hair paint and cap pieces sharing the head's slot.
- **Tune subsurface down in warm low sun**, or arms turn orange; a pale or undead character gets its own tint.
- **Per-slot gloss floors and wetness**: matte fabric, skin around 0.6 roughness; one glossy value made a mannequin.
- **Hands painted paler than the face** read as gloves under a key: match their mean.
- **Hoods and robes** must stay dark at the game's exposure; judge them as a flat silhouette and front-lit, beside another
  character under the same light.
- **Signature-coloured props** under a coloured wash change hue (mint on orange read olive): their own channel and a warm
  inner glow.

## 7. Checking a character's light

- Crop the faces in film frames; a colour mask for skin also catches warm wallpaper, so crop by position.
- Check no channel clips over the face (253-255) and the lens-facing side is lit in every shot.
- Measure both hands at the same frame; switch one light off at a time to name a cause.
- A/B the old lighting on stills with a switch, then confirm on a filmed probe.
