# Target looks

What a named look must read as, in numbers taken from photographic and cinematography practice (lighting ratios in
stops, Kelvin, how far a print's blacks may go). light-rigs.md says how to build the light; this file says what the
frame must look like when it is right. Judge a still against the look's intent and palette **by eye first**, then run
its checks (ue-visual-quality review-loop.md §4). A pass on the checks never overrides a "no" by eye.

Contents
1. How to read the numbers
2. Golden hour, backlit
3. Neon in rain
4. Night, finish under neon

## 1. How to read the numbers

- **Palette**: hex colours and the share of the frame each should cover (the rest is free). The look card's palette
  pair may replace the accent hexes; keep the shares, the dark base and the hue separation.
- **Saturation**: HSV saturation, mean over pixels with value > .15 (darks have no reliable hue). **Hue spread**: the
  circular spread, in degrees, of the hue of pixels with saturation > .25 and value > .15.
- **Ratios** are in stops of light (1 stop = 2x): key:fill 2:1 is 1 stop (flat, broadcast), 4:1 is 2 stops (drama),
  8:1 is 3 stops (low key). A rim reads as a rim when it is 1-2 stops over the key on the surface it lights. On the
  8-bit output, after the tone curve, 2 stops is roughly 1.8-2x in luma and 3 stops 2.5-3x; the check arguments below
  use output luma, except `rim_ratio.py`, which converts to linear light: its `--rim-fill-min` is a linear ratio (4 = 2 stops, 8 = 3 stops).
- **Darks**: given as 8-bit luma (Rec.709 Y, 0-255) of the 5th percentile and the share of near-black pixels (< 10).
  Film prints and graded night footage keep blacks at ~4-8, not 0; a 0 floor over large areas reads as a dead frame.
- The `look_color.py` / `rim_ratio.py` arguments (`ue-visual-quality/scripts/checks/`) are the numbers below. Both inform, never gate (ue-visual-quality review-loop.md §10): read `look_color.py`'s saturation and hue
  spread as floors and ignore its palette-share FAIL; `rim_ratio.py` lines are kept for when it gets a silhouette mask,
  so judge the rim by eye until then.
  `--palette-tol` is the distance in the units `look_color.py` documents (written for CIE76 delta E); check its
  `--help` once and scale it if it uses something else. Run over the shot's frame window, not the whole clip.

## 2. Golden hour, backlit

**Intent:** a low warm sun ahead of the lens outlines the subject with a hot rim against cool, still-open shadows, and
the air between them glows.

- **Sun:** elevation 3-10 deg, 2800-3500 K; the sky fill on the shadow side 7000-9000 K (the warm/cool split is what
  makes golden hour, a uniform orange is not it). The sun disc or its hot edge in frame, or within 10 deg of the frame
  edge with flare and fog glow reaching in, for at least part of each backlit shot.
- **Palette (share of frame):** `#2B2F55` blue-violet shadow 25 %, `#5E4E63` dusky mauve mids 20 %, `#A8592A` burnt
  orange 15 %, `#E5973F` amber 15 %, `#FFD27F` pale gold (sky near the sun, rims) 8 %, `#FFF4D8` sun core and clipped
  rim 1-3 %.
- **Saturation:** mean .40-.60. **Hue spread:** at least 40 deg (warm highlights against cool shadow; under 25 deg is a
  monochrome wash).
- **Ratios:** rim:fill on the subject 3 stops (8:1); key (the sun behind) to the subject's front fill 2-3 stops; the
  background sky 1-2 stops over the subject's front. A front fill that brings the shadow side within 1 stop of the rim
  flattens the backlight.
- **Must glow:** the rim along the roof line, pillars and wheel arches; glints on glass and chrome; the haze round the
  sun (fog directional inscattering); the flare chain only when the disc or a hot pixel is in frame.
- **Darks:** p5 luma 12-25, near-black share under 5 %; shadows lavender-blue, never neutral black. The shadow side of
  the subject keeps detail (median over the subject box 35+).
- **Common failures:** a warm grade on a front-lit car is not golden hour (no rim, no cool side); the sun hidden behind
  buildings for the whole shot, so the "flare" is a small ghost by the car.
- **Checks:**
  `look_color.py <take> --frames a-b --sat-min 0.40 --hue-spread-min 40 --palette '#2B2F55:0.25,#5E4E63:0.20,#A8592A:0.15,#E5973F:0.15,#FFD27F:0.08' --palette-tol 25`
  `rim_ratio.py <take> --frames a-b --box <car track> --rim-fill-min 6` (linear light: about 2.6 stops)

## 3. Neon in rain

**Intent:** a wet night street lit by many signs of at least two hues, whose colours run down the asphalt as long
reflections and catch in the rain; the darks are deep but coloured.

- **Light:** 3+ signs or tubes of 2+ hues in frame at all times (more far away), sodium or warm-white street pools as a
  third, warm note; each sign throws its colour on the road and the car. Key around 3200 K (sodium) against
  5000-8000 K coloured accents.
- **Palette (share of frame):** `#0A0D1A` night base 30 %, `#1B2A3D` wet blue-grey asphalt 25 %, `#FF2E88` magenta neon
  6 %, `#00C8FF` cyan neon 6 %, `#FF9A2E` sodium amber 6 %, `#7B3CFF` violet spill 4 %. The two neon accents sit
  100-180 deg apart in hue.
- **Saturation:** mean .50-.75 on lit pixels. **Hue spread:** at least 90 deg.
- **Ratios:** key (the nearest sign or pool) to fill 3 stops (8:1); a sign behind the car gives a rim 1-2 stops over the
  car's front (rim:fill 2+ in output luma); the signs themselves 3-5 stops over the street.
- **Must glow:** every sign with a soft bloom halo and a coloured (not white) core; the vertical reflection streaks under
  each sign on the wet road (3-10x the sign's height long); head and tail lamps; rain streaks lit in front of signs.
- **Darks:** p5 luma 3-8, near-black share under 25 % (sky and alley mouths may be black; the road may not, it carries
  the reflections). Darks lean blue or violet.
- **Common failures:** a dark street with one sign is not neon; a pastel or bleach-bypass grade (or a dry, matte road)
  turns the neon into grey light. A neon look draws its grade only from neutral, high-contrast filmic or cool split-tone.
- **Checks:**
  `look_color.py <take> --frames a-b --sat-min 0.50 --hue-spread-min 90 --palette '#0A0D1A:0.30,#1B2A3D:0.25,#FF2E88:0.06,#00C8FF:0.06,#FF9A2E:0.06,#7B3CFF:0.04' --palette-tol 25`
  `rim_ratio.py <take> --frames a-b --box <car track> --rim-fill-min 4` (linear light: 2 stops) (for shots where a sign backs the car)

## 4. Night, finish under neon

**Intent:** a clearly night frame where the finish is the brightest, warmest place on screen: a pool of hard white-warm
flood light on the line, framed by the neon of the street around it.

- **Light:** the gantry floods make the hero pool (3000-4000 K), the neon street around it stays saturated, the sky is
  darker than any lit surface. The car is lit from the front by the floods and rimmed by the neon behind.
- **Palette (share of frame):** `#080B15` night base 30 %, `#18243A` wet road 22 %, `#FFC46B` warm flood pool 10 %,
  `#FF2E88` magenta 5 %, `#00C2FF` cyan 5 %, `#F4F1FF` gantry lamp cores 1-2 %.
- **Saturation:** mean .45-.70. **Hue spread:** at least 70 deg.
- **Ratios:** the pool 2-3 stops over the street around it; key:fill on the car 2-3 stops (4:1-8:1); rim:fill 2+ in
  output luma. Frame median luma 30-50 (the night band); a median over 60 no longer reads as night.
- **Must glow:** the gantry lamp heads (visible sources, small and hot), the finish line paint in the pool, the neon
  signs, the car's lamps; the pool's edge falls off within a few metres.
- **Darks:** p5 luma 4-10, near-black share under 20 %; the sky must be the darkest large area.
- **Common failures:** a lit grey street is not night (floods spread over the whole road, sky lighter than the mids);
  floods so hot the road burns white (near-white share over 3 %).
- **Checks:**
  `look_color.py <take> --frames a-b --sat-min 0.45 --hue-spread-min 70 --palette '#080B15:0.30,#18243A:0.22,#FFC46B:0.10,#FF2E88:0.05,#00C2FF:0.05' --palette-tol 25`
  `rim_ratio.py <take> --frames a-b --box <car track> --rim-fill-min 4` (linear light: 2 stops)
