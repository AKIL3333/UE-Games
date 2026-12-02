#!/usr/bin/env python3
"""Brightness over time: no long blown highlights, no flash frames (tunnel, dusk, any clip).

    python exposure_curve.py <clip prefix|clip.mp4> [--range A,B] [--clip-frac 0.05] [--max-clip-s 0.5]
        [--png out.png] [--json out]
    python exposure_curve.py --selftest

Per frame (grey, 480x270): median and p90 luma (0-255) and the share of pixels >= 250 (clipped).
FAIL when a run of frames with clipped share > --clip-frac lasts longer than --max-clip-s (0.5 s = 30 frames), or on a
flash: a frame (or a pair of frames) whose median differs from BOTH neighbours, in the same direction, by more than
max(12, 25 % of the neighbours' mean). A cut changes the level and keeps it, so it is not a flash. --range limits the
test to frames A..B (the stats are still written for every frame).
Writes <prefix>_exposure.png (white median, yellow p90, red clipped share x255, grey cuts, magenta flashes, red band
clipped runs) and <prefix>_exposure.json.
"""
import argparse, os, sys
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C


def stats(gray):
    v = gray.ravel()
    return float(np.median(v)), float(np.percentile(v, 90)), float(np.mean(v >= 250))


def analyse(med, p90, clip, rng=None, clip_frac=0.05, max_clip_s=0.5, fps=C.FPS):
    med = np.asarray(med, float); n = len(med)
    a, b = rng if rng else (0, n - 1)
    fails, runs, flashes = [], [], []
    hot = np.asarray(clip) > clip_frac
    i = a
    while i <= b:
        if hot[i]:
            j = i
            while j + 1 <= b and hot[j + 1]: j += 1
            runs.append((i, j, round((j - i + 1) / fps, 3))); i = j + 1
        else: i += 1
    long_runs = [r for r in runs if r[2] > max_clip_s]
    if long_runs: fails.append(f"clipped_runs={len(long_runs)} longest={max(r[2] for r in long_runs):.2f}s@{long_runs[0][0]}")
    def lim(x, y): return max(12.0, 0.25 * (x + y) / 2)
    for t in range(max(a, 1), min(b, n - 2) + 1):
        for w in (1, 2):  # one-frame and two-frame flashes
            if t + w >= n: continue
            p, q = med[t - 1], med[t + w]; seg = med[t:t + w]
            d0, d1 = seg - p, seg - q
            L = lim(p, q)
            if (np.all(d0 > L) and np.all(d1 > L)) or (np.all(d0 < -L) and np.all(d1 < -L)):
                if not flashes or flashes[-1][0] < t - 2: flashes.append((t, w, round(float(np.mean(seg) - (p + q) / 2), 1)))
    if flashes: fails.append(f"flashes={len(flashes)} first@{flashes[0][0]}")
    return not fails, fails, {"clipped_runs": runs, "flashes": flashes}


def plot(path, med, p90, clip, cuts, d):
    n = len(med); W, H = 1200, 400
    img = np.full((H, W, 3), 24, np.uint8)
    x = lambda i: int(i * (W - 1) / max(n - 1, 1)); y = lambda v: int(H - 1 - v * (H - 1) / 255)
    for a, b, _ in d["clipped_runs"]: cv2.rectangle(img, (x(a), H - 12), (max(x(b), x(a) + 1), H - 1), (0, 0, 200), -1)
    for f in cuts: cv2.line(img, (x(f), 0), (x(f), H), (90, 90, 90), 1)
    for f, _, _ in d["flashes"]: cv2.line(img, (x(f), 0), (x(f), H), (255, 0, 255), 2)
    for s in range(0, n, int(C.FPS)): cv2.line(img, (x(s), H - 4), (x(s), H), (160, 160, 160), 1)
    for arr, col in ((np.asarray(clip) * 255, (0, 0, 255)), (p90, (0, 220, 255)), (med, (255, 255, 255))):
        pts = np.array([[x(i), y(min(max(v, 0), 255))] for i, v in enumerate(arr)], np.int32)
        cv2.polylines(img, [pts], False, col, 1)
    cv2.putText(img, "median white  p90 yellow  clipped share red  cuts grey  flash magenta  (ticks 1 s)", (8, 18),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    cv2.imwrite(path, img)


def selftest():
    n = 360
    def level(i):  # into a tunnel at 100-160 (120 -> 30), out at 220-280 (30 -> 120)
        if i < 100: return 120.0
        if i < 160: return 120 - 90 * (i - 100) / 60
        if i < 220: return 30.0
        if i < 280: return 30 + 90 * (i - 220) / 60
        return 120.0
    rng = np.random.default_rng(3)
    def frames(mod):
        out = []
        for i in range(n):
            im = np.clip(level(i) + rng.normal(0, 25, (27, 48)), 0, 255)
            out.append(mod(i, im).astype(np.uint8))
        return out
    def run(fr, cuts=()):
        s = [stats(f) for f in fr]; return analyse([a for a, _, _ in s], [b for _, b, _ in s], [c for _, _, c in s])
    fr = frames(lambda i, im: im); ok, f, d = run(fr); assert ok, (f, d)
    import tempfile; t = os.path.join(tempfile.gettempdir(), "exposure_curve_selftest.png")
    plot(t, [stats(x)[0] for x in fr], [stats(x)[1] for x in fr], [stats(x)[2] for x in fr], [300], d); assert os.path.getsize(t) > 1000
    def cut_mod(i, im): return np.clip(im + 60, 0, 255) if i >= 300 else im  # a cut to a brighter shot is no flash
    ok, f, d = run(frames(cut_mod)); assert ok, (f, d)
    def flash(i, im): return np.clip(im + 70, 0, 255) if i == 190 else im
    ok, f, d = run(frames(flash)); assert not ok and "flashes" in f[0] and d["flashes"][0][0] == 190, (f, d)
    def blown(i, im):
        if 280 <= i < 330: im[:9] = 255  # a third of the frame blown for 50 frames (0.83 s) after the exit
        return im
    ok, f, d = run(frames(blown)); assert not ok and "clipped_runs" in f[0], (f, d)
    def short(i, im):
        if 280 <= i < 300: im[:9] = 255  # 20 frames = 0.33 s: allowed
        return im
    ok, f, d = run(frames(short)); assert ok, (f, d)
    print("exposure_curve PASS selftest (clean tunnel and a cut pass; flash frame and 0.83 s blow-out caught; 0.33 s allowed)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--range"); ap.add_argument("--clip-frac", type=float, default=0.05)
    ap.add_argument("--max-clip-s", type=float, default=0.5); ap.add_argument("--png"); ap.add_argument("--json")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.clip: ap.error("clip prefix needed")
    p = C.prefix(a.clip); _, cuts = C.read_director(p)
    med, p90, clip = [], [], []
    for _, im in C.frames(p, size=(480, 270)):
        m, q, c = stats(im); med.append(m); p90.append(q); clip.append(c)
    if len(med) < 3: return C.result("EXPOSURE", False, "video unreadable or too short", {}, None)
    rng = tuple(int(v) for v in a.range.split(",")) if a.range else None
    if rng: rng = (max(rng[0], 0), min(rng[1], len(med) - 1))
    ok, fails, d = analyse(med, p90, clip, rng, a.clip_frac, a.max_clip_s)
    png = a.png or p + "_exposure.png"; plot(png, med, p90, clip, [f for f, _ in cuts], d)
    d.update(png=png, median=[round(v, 1) for v in med], p90=[round(v, 1) for v in p90], clipped=[round(v, 4) for v in clip])
    s = f"median {min(med):.0f}-{max(med):.0f} runs={len(d['clipped_runs'])} flashes={len(d['flashes'])} " + (" ".join(fails) if fails else "ok")
    return C.result("EXPOSURE", ok, s, d, a.json or p + "_exposure.json")


if __name__ == "__main__":
    sys.exit(main())
