# Lighting scripts

Python 3.9+ with numpy and pillow. Each script's header has the full usage.

| Script | Does | Run |
|---|---|---|
| `face_light.py` | Per face shot of a film: the lit side (90th percentile luma), median, clipped share, eye sockets and background. A board-matched face sat at a lit side of about 90-150 with nothing clipped and the background darker than the face. | `python3 face_light.py <frames> play.log [--tag FACE]` |
| `look_card.py` | The seeded Look card: draws rig, time, palette, key, fog, lens and grade with fixed fields restricting the rest, redraws until it differs from each of the last 5 ledger rows in 3+ fields. | `python3 look_card.py <game> <seed> [rig=dusk ...] [--ledger look_cards.csv] [--append]` |
| `look_measure.py` | Look numbers per still (median and p90 luma, saturation, near-white share, blue/red), as CSV and a contact sheet with the numbers on each tile. | `python3 look_measure.py <png or dir> ... [--csv out.csv] [--sheet out.jpg]` |
| `flame_preview.py` | A flame card's material maths rendered offline over a pale robe and a dusk sky at three moments, through an ACES fit at exposure ~1, so colours are tuned as final pixels. Uses your mask and noise textures, or procedural ones. | `python3 flame_preview.py out.png [variant ...] [--mask m.png --noise n.png]` |

`face_light.py` reads one log line per frame of a face shot, from the camera that rendered it:
`FACE shot=<id> frame=<n> eyes=<x>,<y> chin=<x>,<y>` (screen fractions, 0-1 from the top left; frame is the saved film frame).

The camera checks (`cam_smooth.py`, `check_cuts.py`) and the frame scans are in `ue-visual-quality/scripts/`; the clip
checks (cut reasons, exposure, camera jumps, focus, look colour, `run_all.sh`) in `ue-visual-quality/scripts/checks/`.
