# UI and HUD polish

Contents
1. Build the kit first
2. Scale and measurement
3. The layout audit
4. Layers, veils and shadows
5. Motion
6. HUD against cinematics and the result screen
7. Captions, tips and popups
8. Fonts, glyphs and icons
9. Small traps

## 1. Build the kit first

- Build the UI kit as textures plus `Docs/ui_kit.json` (exact layout at 1080p) and paint it in a Slate painter with the
  project's own textures and fonts. No engine textures, brushes or fonts (no Roboto; the engine's white brush is engine
  content).
- Do 9-slices by hand: Slate ignores brush UV regions for these textures. Keep 9-slices for straight-edged plates only.
- Never 9-slice a torn or deckled edge: the middle slice stretches the tears into a dashed line. Make each paper card at its
  own proportions and map its body exactly onto the layout rect.
- Take every inset of a stretched texture (rim, stitching, corner studs) from the generator's own numbers scaled to the
  drawn rect. Lay content inside the stitching, and audit decals against the stitching and each stud.
- A clickable button in the world is a lit object (chamfered body, raised neon rim, glass face, glowing letters), not a
  label printed on a box.
- Give a style its look through light, palette and UI art, never overlays that darken the whole frame.

## 2. Scale and measurement

- UI unit = `min(H/1080, W/1440)`. Measure text at the scale it is drawn at; Slate font sizes are points (~1.33 px each).
- At small sizes drawn glyphs come out about 8 % wider than `FontMeasureService` reports: widen measured text before
  fitting panels and auditing.
- Test at 1280x720, 1440x900 and 1024x768, plus a large-text mode. Run the large-text layout tests whenever UI code or
  layout changed (fixed offsets broke 8,000 times at 4:3 with large text once).
- Give the painter a fit-to-width helper; display type (titles, scores, combo counts) keeps its size.
- A heavier font weight on one label is a layout change: rerun the audit.
- Size each column once from its longest full text, so it never changes size as items are revealed.
- A HUD drawn over 3D anchors works in widget units, not viewport pixels (local size / viewport size); project anchors
  through this frame's camera component, never a cached view.

## 3. The layout audit

The game audits its own layout every frame during autoplay; zero is the bar. Stills miss what this catches.

- Problems logged: `ui_text_on_text`, `ui_text_over_panel_edge`, `ui_panel_cuts_panel`, `ui_image_over_text`,
  `ui_image_cuts_panel`, `ui_hud_over_result`, `ui_hud_over_cine`, `ui_tag_over_subject`, `ui_note_over_cine`,
  `ui_text_out_of_box` (a string wider or taller than its own box: a hint ran out of its card, a step bar's border cut
  through its words) and `ui_offscreen`.
- Measure text with the real font as drawn: the string's width from the font at its size and scale, its height from the
  baseline and cap height (a line box from the font size alone missed two overlaps). Two titles stacked by fixed offsets
  collided once one got longer.
- Register everything that sits over the layout: stamps, corner brackets, ticks and crosses as decals checked against text
  and panel edges; photos as panels; popups too (stacked popups wrote over each other while the audit skipped them).
- Register each panel's writable area (inside rings, stitching and paper edge) as its own panel.
- Compare across painter groups (overlay captions against HUD panels, title captions against buttons): an audit within one
  group missed captions on QUIT for 614 frames.
- Buttons at alpha 0 are not audited (they stay clickable); elements hidden under menus are not drawn.
- Measure stats at their final values, not mid count-up.
- **Prove the audit on the old layout** (it reported 1,337 problems there and 0 after) and make the result line sum the
  audit's real counters: a placeholder `UiP = 0` hid four modes of faults.
- Place an element next to another relative to that element's drawn rect, never by a fixed board rect with a different
  anchor (at 4:3 a right-anchored photo covered a centred note).

## 4. Layers, veils and shadows

- Text drawn on a panel must be on a higher layer than the panel: banner words under their own translucent brush read as
  faint pink letters for every take. Measure a banner's text brightness in film frames.
- Draw each panel body a layer above its soft shadow and its contents above that; a shadow under the whole card faded it.
- No screen-wide veils over cards: a cream card filmed as brown.
- Draw a veil or gradient as one `FSlateDrawElement::MakeGradient`, never as strips (28 overlapping strips drew a line at
  every seam).
- On UE 5.8 `FSlateRoundedBoxBrush` ignores its fill colour: pass the fill as the `MakeBox` tint.
- Light HUD words over a bright set piece need a soft dark corner under them (one texture, not strips).

## 5. Motion

- Everything eases in. Change one thing at a time: fade out, then slide, then fade in.
- Animate every UI timer on the game's clock (`FApp::GetDeltaTime()` or the tickable's delta), never Slate's real-time
  delta: films run on a fixed step.
- A banner must be fully gone before the next element appears (a countdown "3" over a fading heat banner).
- Keep a sliding banner's travel clear of the cards beside it.
- Standings rows snap to their new place and the gainer slides in from the side; rows sliding through each other read blank.
- A figure that pulses grows up from its foot, away from its label.
- Menus ignore hover until the mouse really moves (Slate synthesises moves on layout changes).
- A HUD light fed by a state that toggles every frame flickers: hysteresis in the rule, an eased state, a cross-fade.
- Anything drawn only "while state X" (a warning ring, a flash, a hint) shows for one frame when the state lasts one
  frame: give it a fade in and a fade out of its own. A full-screen overlay needs a fade-out as well as a fade-in (a draft
  screen snapping off read as a glitch).

## 6. HUD against cinematics and the result screen

- The play HUD and the ending never share the screen, and the score is shown once. Fade the play HUD out completely over
  the player's own view before the first ending shot or result element appears.
- A visibility flag gets one writer: a per-frame feed setting `bVisible = Phase == Play` undid every early hide. Gate the
  feed itself.
- A set piece one phase hides starts hidden, and every later phase that wants it switches it back on.
- The UI must be gone before a cut to a cinematic (`ui_hud_over_cine`), and a win on a big score event holds the play view
  until the HUD has faded.
- End screen: title, stats that count up, then Ride Again / Main Menu / Quit, over a live drifting scene, never a black cut.
- A HUD clock and a result card must not disagree: show both numbers on the card, rounded as the HUD rounds.

## 7. Captions, tips and popups

- Captions sit on dark plaques and hide under menus; tips, banners and stamps too.
- Place captions by the other painters' drawn rects (a caption dodging a banner by a fixed offset landed on its edge).
- Keep captions in the space the controls card leaves while the HUD shows or fades.
- Score popups on a dark plaque, below any timer bar, never bare words over a lit wall; stand a popup's bottom edge on its
  anchor so it does not cover the face.
- A screen-anchored tag leaves its subject clear: frame the subject off centre and place the tag by the subject's
  projected bounds (`ui_tag_over_subject`).
- Event banners go in the band between the top HUD panels, scaled to fit, not across the hero.
- Teach controls on screen: short tips the first time each matters, keycap hints, a progress strip.
- Size tips from the stitching with a glyph allowance.

## 8. Fonts, glyphs and icons

- Fonts are the project's own (Google Fonts OFL), staged as UFS (`+DirectoriesToAlwaysStageAsUFS=(Path="Fonts")`).
- Grep every `TEXT()` literal for non-ASCII and check each character against the font's cmap (`fontTools getBestCmap`): a
  real `→` showed tofu boxes for a day of takes. Draw arrows and symbols as shapes.
- Slate cannot draw supplementary-plane characters (hieroglyphs): draw them as textures made from the font.
- Slate centres a letter by its advance, not its ink: bake rank letters into their wreath texture centred by ink.
- Pixel-font numerals centred by their line box sit low: centre the glyph box.
- Filled vector icons without engine content: triangle fans with `FSlateDrawElement::MakeCustomVerts` on a 4x4 white
  transient texture held in a UPROPERTY, plus a faint 1 px halo fan so unantialiased edges never step.
- Rename by identifier, never by pattern across string literals (a rename turned the key label "A" into "Ac" on screen).

## 9. Small traps

- Never draw the software menu cursor during autoplay; it showed on filmed title and end screens.
- No credits screen in the filmed video unless the brief asks for one.
- Centre cards cover a centred player in iso games: anchor cards to a side.
- A full-screen overlay that returns Unhandled may not pass a play click to the controller when the viewport is not
  capturing the mouse: let the overlay hand play clicks to the game.
- Injected test input gives the game viewport focus first (`SetAllUserFocusToGameViewport`).
