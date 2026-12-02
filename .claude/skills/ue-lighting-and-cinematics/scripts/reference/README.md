# Reference: one game's shot solver and camera check

Written for one test game (a drone flying a fixed route past building footprints, with two pads and two ground figures).
They read that game's `layout.json` and shot table, so they do not run as they are: copy the parts you need.

- `cine_solve.py` (modes: `table` checks every shot in the code's shot table with real bounds, `fg` places a foreground prop for a lens, `<shot>` grid-searches one shot, `why` explains a lens): numerical framing (`references/shots-and-framing.md` §6). Evaluates the route (Hermite), projects
  subjects through a lens (16:9, horizontal FOV), aims so a subject lands on a chosen screen point, rejects lenses in a
  footprint or with a footprint between lens and subject, scores against thirds or a box and a facing angle, and
  grid-searches azimuth, distance and height per shot. It found every lens of a 10-shot cut in one pass.
- `cam_framing.py`: a per-frame camera-log check that adds framing to `ue-visual-quality/scripts/cam_smooth.py`'s jerk:
  turn rate, alternating jitter, lens inside a solid, the subject projected through the logged lens (share of frames in the
  central 90 %), the subject hidden behind a footprint, steep looks, and the cut count against the code's shot table.
