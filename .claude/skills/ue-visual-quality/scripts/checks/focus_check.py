#!/usr/bin/env python3
"""Is the car the sharp thing on screen, and does a rack focus land in its planned frames?

    python focus_check.py <clip prefix|clip.mp4> [--rack START,END ...] [--mask x0,y0,x1,y1 ...] [--json out]
    python focus_check.py --selftest

Per frame (video at half size), inside the car box (track.csv car_x0..car_y1) and in the rest of the frame (box grown by
10 % and --mask rectangles, e.g. the HUD, left out): sharpness = sqrt(sum Laplacian^2 / sum gradient^2), an effective
spatial frequency (~1/blur width) that does not grow with the amount of texture, so a flat-shaded car with hard edges
reads as sharp as a textured facade at the same focus (v1 used the Laplacian variance: flat car vs window grid read
0.4-0.7 with the car in focus). ratio = car / background.
Chase rule: on chase frames (director csv) the median ratio >= 0.8 (car not softer than the background) and at most
10 % of frames have ratio < 0.6.
Rack rule (--rack planned first,last frame; repeatable): the rack compares one region with itself over time, so it keeps
the more sensitive v1 ratio (Laplacian variance car / background; the edge metric moved only 0.16 on a puddle
pull). log(ratio) goes from its level before
the window (median of frames START-30..START-10) to its level after it (END+10..END+30), both clipped to the shot that
holds the window; the landing frame is the first frame from START-30 from which the 5-frame median stays past 80 % of
that change for HOLD (10) frames. v1 used the shot's first and last 5 frames as the levels and took the frame after the
LAST miss, so a hump earlier in the shot or the subject leaving frame later moved the landing (a pull
seen done at 520 read 631; one done at 1479 read 1534). PASS needs START-SLACK <= landing <= END+SLACK (SLACK 3 frames,
the smoothing's reach) and a change of at least 0.3 (x1.35). --v1: the v1 metric (Laplacian variance) for comparisons.
Frames with no car box are skipped. JSON: <prefix>_focus.json (per-frame ratios included).
"""
import argparse, os, sys
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C

SCALE = 0.5
HOLD = 10
SLACK = 3
V1 = False
CHASE_MED, SOFT = 0.8, 0.6


def sharp(gray, box, masks=(), both=False):
    """(car, background) sharpness; box and masks in the gray image's pixels. both: (car, bg, car_v1, bg_v1)."""
    g32 = gray.astype(np.float32)
    lap = cv2.Laplacian(g32, cv2.CV_32F, ksize=3)
    gr2 = cv2.Sobel(g32, cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(g32, cv2.CV_32F, 0, 1, ksize=3) ** 2
    def val(sel, v1=False):
        if V1 or v1: return float(lap[sel].var())
        return float(np.sqrt((np.sum(lap[sel] ** 2) + 1.0) / (np.sum(gr2[sel]) + 16.0)))
    h, w = gray.shape
    x0, y0, x1, y1 = max(box[0], 0), max(box[1], 0), min(box[2], w), min(box[3], h)
    if x1 - x0 < 3 or y1 - y0 < 3: return (np.nan,) * (4 if both else 2)
    cs = (slice(y0, y1), slice(x0, x1)); car = val(cs)
    m = np.ones((h, w), bool)
    gx, gy = int((x1 - x0) * 0.1), int((y1 - y0) * 0.1)
    m[max(y0 - gy, 0):y1 + gy, max(x0 - gx, 0):x1 + gx] = False
    for a, b, c, d in masks: m[b:d, a:c] = False
    bg = val(m) if m.sum() > 100 else np.nan
    if both: return car, bg, val(cs, True), (val(m, True) if m.sum() > 100 else np.nan)
    return car, bg


def landing(lr, s, e, lo, hi):
    """Rack window s..e inside the shot lo..hi: first frame from which the smoothed log-ratio stays past 80 % of the
    change (level before the window -> level after it) for HOLD frames; (frame, change)."""
    a, b = max(lo, s - 30), min(hi, e + 30)
    seg = np.array(lr[a:b + 1], float)
    ok = ~np.isnan(seg)
    if ok.sum() < 12: return None, 0.0
    seg = np.interp(np.arange(len(seg)), np.flatnonzero(ok), seg[ok])
    sm = np.array([np.median(seg[max(i - 2, 0):i + 3]) for i in range(len(seg))])
    pre = sm[:max(s - 10 - a, 5)]; post = sm[min(e + 10 - a, len(sm) - 5):]
    i0, i1 = np.median(pre), np.median(post); d = i1 - i0
    if abs(d) < 0.3: return None, d
    past = (sm - i0) / d >= 0.8
    for k in range(len(seg)):
        if past[k:k + HOLD].all(): return a + k, d
    return None, d


def analyse(ratios, shots, racks, cuts_ranges, rack_ratios=None):
    """ratios: per frame car/bg (nan = no box); shots: shot id per frame; racks: [(s,e)]; cuts_ranges: [(shot,a,b)];
    rack_ratios: the v1 ratios the rack rule reads (default: ratios)."""
    r = np.array(ratios, float); rr = r if rack_ratios is None else np.array(rack_ratios, float)
    lr = np.log(np.maximum(rr, 1e-6)); lr[np.isnan(rr)] = np.nan
    ch = np.array([s == "chase" for s in shots]) & ~np.isnan(r)
    fails, data = [], {}
    if ch.sum():
        med = float(np.median(r[ch])); soft = float(np.mean(r[ch] < SOFT))
        data.update(chase_median_ratio=round(med, 3), chase_soft_share=round(soft, 3), chase_frames=int(ch.sum()))
        if med < CHASE_MED: fails.append(f"chase_median_ratio={med:.2f}<{CHASE_MED}")
        if soft > 0.10: fails.append(f"chase_soft={soft:.0%}>10%")
    else:
        data["chase_frames"] = 0
    data["racks"] = []
    for s, e in racks:
        rng = next(((a, b) for _, a, b in cuts_ranges if a <= s <= b), None)
        if rng is None or rng[1] - rng[0] < 12: rng = (max(s - 120, 0), min(e + 120, len(r) - 1))
        land, d = landing(lr, s, e, *rng)
        ok = land is not None and s - SLACK <= land <= e + SLACK
        data["racks"].append({"window": [s, e], "shot_frames": list(rng), "landing": None if land is None else int(land), "log_change": round(float(d), 3), "pass": ok})
        if not ok: fails.append(f"rack[{s},{e}] landed={land} change={d:.2f}")
    return not fails, fails, data


def synth(n, box, car_blur, bg_blur, seed=1):
    """n gray frames 320x180: noise texture background and a textured car box with per-frame blur sigmas."""
    rng = np.random.default_rng(seed)
    base = (rng.random((180, 360)) * 255).astype(np.uint8)
    car = (rng.random((box[3] - box[1], box[2] - box[0])) * 255).astype(np.uint8)
    out = []
    for i in range(n):
        im = base[:, i % 40: i % 40 + 320].copy()
        cb, bb = car_blur(i), bg_blur(i)
        if bb > 0.2: im = cv2.GaussianBlur(im, (0, 0), bb)
        c = cv2.GaussianBlur(car, (0, 0), cb) if cb > 0.2 else car
        im[box[1]:box[3], box[0]:box[2]] = c
        out.append(im)
    return out


def selftest():
    box = (130, 70, 190, 120); n = 300
    shots = ["chase"] * 100 + ["rack"] * 120 + ["chase"] * 80
    rngs = [("chase", 0, 99), ("rack", 100, 219), ("chase", 220, 299)]
    def run(car_blur, bg_blur, racks):
        fr = synth(n, box, car_blur, bg_blur)
        ratios, r1 = [], []
        for im in fr:
            c, b, c1, b1 = sharp(im, box, both=True); ratios.append(c / b); r1.append(c1 / b1)
        return analyse(ratios, shots, racks, rngs, r1)
    ramp = lambda i, a, b, v0, v1: v0 if i < a else v1 if i > b else v0 + (v1 - v0) * (i - a) / (b - a)
    # clean: chase car sharp, bg soft; rack 130-150 (car soft -> sharp), planned window 140-165
    clean_car = lambda i: 0 if shots[i] == "chase" else ramp(i, 130, 150, 3.0, 0.0)
    clean_bg = lambda i: 2.0 if shots[i] == "chase" else ramp(i, 130, 150, 0.0, 3.0)
    ok, f, d = run(clean_car, clean_bg, [(140, 165)]); assert ok, (f, d)
    # fault 1: the rack lands late (180-200)
    late_car = lambda i: 0 if shots[i] == "chase" else ramp(i, 180, 200, 3.0, 0.0)
    late_bg = lambda i: 2.0 if shots[i] == "chase" else ramp(i, 180, 200, 0.0, 3.0)
    ok, f, d = run(late_car, late_bg, [(140, 165)]); assert not ok and "rack" in f[0], (f, d)
    # fault 2: the car is soft on the chase camera
    ok, f, d = run(lambda i: 2.5, lambda i: 0.0, []); assert not ok and "chase" in f[0], (f, d); soft_med = d["chase_median_ratio"]
    # v2 misfit 1: the rack lands in the window, then the car leaves the frame for 12 frames and comes back
    out_car = lambda i: 6.0 if 190 <= i < 202 else clean_car(i)
    ok, f, d = run(out_car, clean_bg, [(140, 165)]); assert ok, (f, d)
    # v2 misfit 2: a flat-shaded car (three flat tones, hard edges) in focus over a sharp rendered texture, no DoF anywhere
    rng = np.random.default_rng(3)
    tex = cv2.GaussianBlur((rng.random((180, 360)) * 255).astype(np.uint8), (0, 0), 1.0)
    tex = cv2.normalize(tex, None, 0, 255, cv2.NORM_MINMAX)
    flat = np.full((box[3] - box[1], box[2] - box[0]), 70, np.uint8); flat[:20] = 150; flat[20:30, 10:50] = 220; flat[-8:] = 20
    flat = cv2.GaussianBlur(flat, (0, 0), 0.6)                                            # anti-aliased edges
    fr = []
    for i in range(100):
        im = tex[:, i % 40: i % 40 + 320].copy(); im[box[1]:box[3], box[0]:box[2]] = flat; fr.append(im)
    rat = [(lambda c, b: c / b)(*sharp(im, box)) for im in fr]
    ok, f, d = analyse(rat, ["chase"] * 100, [], [("chase", 0, 99)]); assert ok, (f, d)
    global V1; V1 = True
    rat1 = [(lambda c, b: c / b)(*sharp(im, box)) for im in fr]; V1 = False
    ok1, f1, _ = analyse(rat1, ["chase"] * 100, [], [("chase", 0, 99)]); assert not ok1, f1
    print(f"focus_check PASS selftest (clean passes; late rack and soft chase caught; landing kept when the car leaves and "
          f"returns; flat-shaded sharp car passes at ratio {d['chase_median_ratio']} (v1 metric {np.median(rat1):.2f} would fail); "
          f"soft car {soft_med})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--rack", action="append", default=[])
    ap.add_argument("--mask", action="append", default=[]); ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--v1", action="store_true", help="v1 metric (Laplacian variance), for comparisons")
    a = ap.parse_args()
    global V1; V1 = a.v1
    if a.selftest: return selftest()
    if not a.clip: ap.error("clip prefix needed")
    p = C.prefix(a.clip); tr = C.read_track(p); _, cuts = C.read_director(p)
    if "x0" not in tr: return C.result("FOCUS", False, "no car box columns in track.csv", {}, None)
    racks = [tuple(int(v) for v in s.split(",")) for s in a.rack]
    masks = [tuple(int(int(v) * SCALE) for v in s.split(",")) for s in a.mask]
    ratios, r1 = [], []
    for i, im in C.frames(p, size=(int(1920 * SCALE), int(1080 * SCALE))):
        b = C.car_box(tr, i)
        if b is None: ratios.append(np.nan); r1.append(np.nan); continue
        c, g, c1, g1 = sharp(im, tuple(int(v * SCALE) for v in b), masks, both=True)
        ratios.append(c / g if g and g > 0 else np.nan); r1.append(c1 / g1 if g1 and g1 > 0 else np.nan)
    n = len(ratios)
    ok, fails, d = analyse(ratios, C.shot_per_frame(cuts, n), racks, C.shot_ranges(cuts, n), r1)
    d["ratio_per_frame"] = [None if np.isnan(v) else round(float(v), 3) for v in ratios]
    for rk in d["racks"]: print(f"RACK window={rk['window']} landing={rk['landing']} change={rk['log_change']}")
    s = f"chase_median_ratio={d.get('chase_median_ratio')} racks={len(racks)} " + (" ".join(fails) if fails else "ok")
    return C.result("FOCUS", ok, s, d, a.json or p + "_focus.json")


if __name__ == "__main__":
    sys.exit(main())
