#!/usr/bin/env python3
"""Near-plane clipping and one-frame pops while the camera passes through or under things.

    python passthrough_check.py <clip prefix|clip.mp4> [--range A,B ...] [--json out]
    python passthrough_check.py --selftest

Ranges: --range (repeatable), else every non-chase shot in the director csv. Video at 480x270 grey.
POP at t: the mean abs difference t-1->t and t->t+1 both exceed K = max(4, 1.5 x the range's median step) while t-1->t+1
is under 0.6 of the smaller one (something appears or vanishes for one frame). Cut frames are skipped.
NEAR_CLIP at t: 16x16 blocks with std < 2.5 (flat: the inside or back of a mesh filling the lens) that were not flat at
t-3 cover more than 25 % of the frame (sky stays flat, so it never counts as new). Flags are listed once per 6 frames.
These are signals to look at, not proof: open the flagged frames. JSON: <prefix>_passthrough.json.
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C

BL = 16


def flat(gray):
    h, w = gray.shape; g = gray[:h // BL * BL, :w // BL * BL].astype(np.float32)
    return g.reshape(h // BL, BL, w // BL, BL).std(axis=(1, 3)) < 2.5


def analyse(fr, ranges, cutset=()):
    """fr: dict frame -> grey image (must hold range frames +-3)."""
    pops, clips, out = [], [], []
    md = lambda a, b: float(np.mean(np.abs(fr[a].astype(np.int16) - fr[b].astype(np.int16))))
    for a, b in ranges:
        steps = [md(t - 1, t) for t in range(a + 1, b + 1) if t - 1 in fr and t in fr and t not in cutset]
        K = max(4.0, 1.5 * float(np.median(steps))) if steps else 4.0
        for t in range(a, b + 1):
            if not all(k in fr for k in (t - 1, t, t + 1)) or t in cutset or t + 1 in cutset: continue
            d0, d1, d2 = md(t - 1, t), md(t, t + 1), md(t - 1, t + 1)
            if d0 > K and d1 > K and d2 < 0.6 * min(d0, d1) and (not pops or pops[-1][0] < t - 6):
                pops.append((t, round(d0, 1), round(d1, 1), round(d2, 1)))
        for t in range(a, b + 1):
            if t - 3 not in fr or t not in fr or any(c in cutset for c in range(t - 2, t + 1)): continue
            new = flat(fr[t]) & ~flat(fr[t - 3]); share = float(new.mean())
            if share > 0.25 and (not clips or clips[-1][0] < t - 6): clips.append((t, round(share, 3)))
        out.append({"range": [a, b], "pop_threshold": round(K, 2)})
    fails = []
    if pops: fails.append(f"pops={len(pops)} first@{pops[0][0]}")
    if clips: fails.append(f"near_clip={len(clips)} first@{clips[0][0]}")
    return not fails, fails, {"ranges": out, "pops": pops, "near_clips": clips}


def selftest():
    rng = np.random.default_rng(5)
    tex = (rng.random((270, 900)) * 255).astype(np.float32)
    import cv2
    tex = cv2.GaussianBlur(tex, (0, 0), 6.0); tex = (tex - tex.min()) / (tex.max() - tex.min()) * 255
    tex[:60] = 200  # a flat sky band, present all the time
    def frames(mod):
        return {i: mod(i, tex[:, i * 2: i * 2 + 480].copy()).astype(np.uint8) for i in range(140)}
    ok, f, d = analyse(frames(lambda i, im: im), [(10, 130)]); assert ok, (f, d)
    def pop(i, im):
        if i == 50: im[100:200, 150:330] = 30  # a dark box in one frame only
        return im
    ok, f, d = analyse(frames(pop), [(10, 130)]); assert not ok and d["pops"][0][0] == 50, (f, d)
    def clip(i, im):
        if 80 <= i < 86: im[60:240, :] = 140  # a flat slab fills two thirds of the lens for 6 frames
        return im
    ok, f, d = analyse(frames(clip), [(10, 130)]); assert not ok and d["near_clips"][0][0] == 80, (f, d)
    ok, f, d = analyse(frames(clip), [(10, 70)]); assert ok, (f, d)  # outside the tested range: ignored
    print("passthrough_check PASS selftest (clean pan passes; one-frame pop and flat near-plane slab caught)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--range", action="append", default=[]); ap.add_argument("--json")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.clip: ap.error("clip prefix needed")
    p = C.prefix(a.clip); _, cuts = C.read_director(p)
    n = C.video_len(p)
    if a.range: ranges = [tuple(int(v) for v in s.split(",")) for s in a.range]
    else: ranges = [(x, y) for s, x, y in C.shot_ranges(cuts, n) if s != "chase"]
    if not ranges: return C.result("PASSTHROUGH", True, "no non-chase shots to test", {"ranges": []}, a.json or p + "_passthrough.json")
    need = set()
    for x, y in ranges: need.update(range(max(x - 3, 0), y + 2))
    fr = {i: im for i, im in C.frames(p, size=(480, 270), first=min(need), last=max(need)) if i in need}
    ok, fails, d = analyse(fr, ranges, {f for f, _ in cuts})
    for t in d["pops"]: print(f"POP {t[0]} steps {t[1]} {t[2]} skip {t[3]}")
    for t in d["near_clips"]: print(f"NEAR_CLIP {t[0]} new flat share {t[1]}")
    s = f"ranges={len(ranges)} " + (" ".join(fails) if fails else "no pops, no near-plane clips")
    return C.result("PASSTHROUGH", ok, s, d, a.json or p + "_passthrough.json")


if __name__ == "__main__":
    sys.exit(main())
