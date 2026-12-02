#!/usr/bin/env python3
"""framing_check.py: is the subject in frame on the play camera? Reads the subject's screen box the game logs per frame
(clip<N>_track.csv: subject_x0..y1 or car_x0..y1) and the director log, so it needs no picture analysis.

    python framing_check.py <clip prefix|clip.mp4> [--size 1920x1080] [--margin 0.03] [--off-max 0.05] [--edge-max 0.10]
    python framing_check.py --selftest

Over the chase (play camera) frames:
  off    the subject's box is missing or empty (off screen, or behind the camera)
  edge   the box touches the frame's outer --margin (a share of the width/height): half out of the picture, or pressed
         against the border in a corner or a steep aim
FAIL when off > --off-max or edge > --edge-max of the chase frames; the worst runs are listed (frames, seconds).
N/A when the track has no subject box columns, or every box is empty (the game has not set its subject yet).
Role: inform (review-loop §10). Read it with the clip: a subject leaving on purpose (an exit, a reveal) is fine.
JSON: <prefix>_framing.json.
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C


def runs(mask):
    """[(first, last)] of True runs."""
    out, a = [], None
    for i, m in enumerate(list(mask) + [False]):
        if m and a is None: a = i
        if not m and a is not None: out.append((a, i - 1)); a = None
    return out


def analyse(tr, cuts, n, W, H, margin):
    shots = C.shot_per_frame(cuts, n)
    chase = [i for i in range(n) if shots[i] == "chase"]
    has_cols = all(k in tr for k in ("x0", "y0", "x1", "y1"))
    off = np.zeros(n, bool); edge = np.zeros(n, bool); seen = 0
    mx, my = W * margin, H * margin
    for i in chase:
        b = C.car_box(tr, i) if has_cols else None
        if b is None:
            off[i] = True; continue
        seen += 1
        x0, y0, x1, y1 = b
        if x0 < mx or y0 < my or x1 > W - mx or y1 > H - my: edge[i] = True
    return chase, off, edge, seen, has_cols


def summarise(chase, off, edge, fps):
    nc = max(len(chase), 1)
    worst = sorted(runs(off) + runs(edge), key=lambda r: r[0] - r[1])[:5]
    return (float(off.sum()) / nc, float(edge.sum()) / nc,
            [(a, b, round((b - a + 1) / fps, 2), "off" if off[a] else "edge") for a, b in worst])


def selftest():
    n, W, H = 300, 1920, 1080
    def track(fn):
        tr = {k: np.full(n, np.nan) for k in ("x0", "y0", "x1", "y1")}
        for i in range(n):
            b = fn(i)
            if b: tr["x0"][i], tr["y0"][i], tr["x1"][i], tr["y1"][i] = b
        return tr
    centre = lambda i: (860, 440, 1060, 760)
    ok = lambda tr, cuts=(): analyse(tr, list(cuts), n, W, H, 0.03)
    ch, off, edge, seen, _ = ok(track(centre)); assert off.sum() == 0 and edge.sum() == 0
    ch, off, edge, seen, _ = ok(track(lambda i: None if 100 <= i < 160 else centre(i))); assert off.sum() == 60
    ch, off, edge, seen, _ = ok(track(lambda i: (1800, 440, 2000, 760) if i >= 200 else centre(i))); assert edge.sum() == 100
    # frames on another shot are not judged: a cut away at 100, back to chase at 160
    ch, off, edge, seen, _ = ok(track(lambda i: None if 100 <= i < 160 else centre(i)), [(100, "close"), (160, "chase")])
    assert off.sum() == 0 and len(ch) == 240
    print("framing_check PASS selftest (centred quiet; off-screen run, edge run caught; other shots ignored)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--margin", type=float, default=0.03); ap.add_argument("--off-max", type=float, default=0.05)
    ap.add_argument("--edge-max", type=float, default=0.10); ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.clip: ap.error("clip prefix needed")
    p = C.prefix(a.clip); out = a.json or p + "_framing.json"
    W, H = (int(v) for v in a.size.lower().split("x"))
    tr = C.read_track(p); _, cuts = C.read_director(p)
    n = len(tr["x0"]) if "x0" in tr else (len(tr["frame"]) if "frame" in tr else 0)
    chase, off, edge, seen, has_cols = analyse(tr, cuts, n, W, H, a.margin)
    if not has_cols or seen == 0:
        why = "no subject box columns in the track" if not has_cols else "every subject box is empty (the game has not set its subject)"
        return C.result("FRAMING", True, why, {}, out, na=True)
    fo, fe, worst = summarise(chase, off, edge, C.FPS)
    for a_, b_, s, kind in worst: print("FRAMING_RUN %s frames %d-%d (%.2f s)" % (kind, a_, b_, s))
    ok = fo <= a.off_max and fe <= a.edge_max
    s = "chase=%d off=%.1f%% edge=%.1f%% (max %.0f%% / %.0f%%)" % (len(chase), fo * 100, fe * 100, a.off_max * 100, a.edge_max * 100)
    return C.result("FRAMING", ok, s, {"off_share": fo, "edge_share": fe, "worst": worst}, out)


if __name__ == "__main__":
    sys.exit(main())
